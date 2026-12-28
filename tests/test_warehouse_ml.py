"""Public-entrypoint integration tests for the optional warehouse walkthrough."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "warehouse-ml"


def read_rows(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class WarehouseExampleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.first = Path(cls.temp.name) / "first"
        cls.second = Path(cls.temp.name) / "second"
        for dest in (cls.first, cls.second):
            subprocess.run([sys.executable, str(EXAMPLE / "generate.py"), "--out", str(dest)],
                           cwd=ROOT, check=True, capture_output=True)
        cls.train, cls.test = (read_rows(cls.first / name) for name in ("train.csv", "test.csv"))
        cls.raw = read_rows(cls.first / "features.csv")
        cls.manifest = json.loads((cls.first / "manifest.json").read_text())

    def test_reproducible_manifest_and_exports(self):
        for name in ("features.csv", "train.csv", "test.csv", "manifest.json"):
            self.assertEqual((self.first / name).read_bytes(), (self.second / name).read_bytes())
        for name, expected in self.manifest["sha256"].items():
            self.assertEqual(sha(self.first / name), expected)
        self.assertEqual(sha(EXAMPLE / "shipments.yaml"), self.manifest["config_sha256"])
        self.assertEqual(sha(EXAMPLE / "generate.py"), self.manifest["recipe_sha256"])
        self.assertEqual(self.manifest["rows"], {"features": 4000, "train": 3200, "test": 800})

    def test_split_and_feature_integrity(self):
        a = {r["shipment_id"] for r in self.train}
        b = {r["shipment_id"] for r in self.test}
        self.assertEqual((len(a), len(b)), (3200, 800))
        self.assertFalse(a & b)
        raw = {r["shipment_id"]: r for r in self.raw}
        self.assertEqual(a | b, raw.keys())
        for row in self.train + self.test:
            self.assertIn(row["late_delivery"], ("0", "1"))
            self.assertEqual({k: v for k, v in row.items() if k != "late_delivery"},
                             raw[row["shipment_id"]])
        self.assertNotIn("late_delivery", self.raw[0])
        for rows in (self.train, self.test):
            rate = sum(int(r["late_delivery"]) for r in rows) / len(rows)
            self.assertGreater(rate, 0.1)
            self.assertLess(rate, 0.35)

    def test_model_on_held_out_rows(self):
        result = subprocess.run([sys.executable, str(EXAMPLE / "train.py"),
                                 "--data", str(self.first)], cwd=ROOT,
                                check=True, text=True, capture_output=True)
        metrics = json.loads(result.stdout)
        baseline, learner = (metrics[k] for k in ("majority_baseline", "logistic_regression"))
        self.assertEqual(baseline["recall"], 0)
        self.assertIsNone(baseline["precision"])
        self.assertAlmostEqual(baseline["average_precision"], metrics["test_late_rate"])
        self.assertGreater(learner["average_precision"], baseline["average_precision"] + 0.2)
        self.assertGreater(learner["recall"], 0.3)
        self.assertGreater(learner["accuracy"], baseline["accuracy"])
        self.assertEqual(sum(learner[k] for k in ("tn", "fp", "fn", "tp")), 800)

    def test_training_input_excludes_id_and_label(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("warehouse_train", EXAMPLE / "train.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        x, y = module.load(self.first / "train.csv")
        row = self.train[0]
        self.assertEqual(x.shape, (3200, 4))
        self.assertEqual(x[0].tolist(), [int(row["distance_km"]), int(row["backlog_orders"]),
                                        int(row["service_tier"] == "economy"),
                                        int(row["service_tier"] == "express")])
        self.assertEqual(y[0], int(row["late_delivery"]))


if __name__ == "__main__":
    unittest.main()
