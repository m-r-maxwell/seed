"""Build a reproducible example using Seed's public YAML/CLI and a local label rule."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import platform
import random
import subprocess
import sys

from seed.config.loader import load_config
from seed.version import __version__

HERE = Path(__file__).resolve().parent
RECIPE_VERSION = "1.0"
FEATURES = ("distance_km", "backlog_orders", "service_tier")
FIELDS = ("shipment_id", *FEATURES, "late_delivery")
SCHEMA = {
    "shipment_id": {"type": "integer", "role": "identifier"},
    "distance_km": {"type": "integer", "role": "feature", "units": "km"},
    "backlog_orders": {"type": "integer", "role": "feature", "units": "orders"},
    "service_tier": {"type": "category", "role": "feature",
                     "values": ["economy", "standard", "express"]},
    "late_delivery": {"type": "binary", "role": "label", "values": [0, 1]},
}
TIER_EFFECT = {"economy": 0.55, "standard": 0.0, "express": -0.65}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def late_probability(row):
    # Deliberately synthetic: higher distance and backlog increase risk,
    # express service reduces it. Random Bernoulli outcomes add noise.
    logit = (-4.2 + 0.0016 * int(row["distance_km"])
             + 0.024 * int(row["backlog_orders"]) + TIER_EFFECT[row["service_tier"]])
    return 1 / (1 + math.exp(-logit))


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def build(config_path, out):
    config = load_config(config_path)
    if config.seed is None or config.rows < 20 or tuple(config.fields) != FIELDS[:-1]:
        raise ValueError("use the example's four fields, a seed, and at least 20 rows")
    out.mkdir(parents=True, exist_ok=True)
    raw = out / "features.csv"
    subprocess.run([sys.executable, "-m", "seed.cli.main", "generate",
                    "--config", str(config_path), "--format", "csv",
                    "--output", str(raw), "--quiet"], check=True)
    with raw.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != config.rows or len({row["shipment_id"] for row in rows}) != len(rows):
        raise ValueError("features must contain the configured number of unique shipments")
    outcomes = random.Random(config.seed + 1)
    for row in rows:
        row["late_delivery"] = int(outcomes.random() < late_probability(row))
    random.Random(config.seed + 2).shuffle(rows)
    boundary = len(rows) * 4 // 5
    train, test = rows[:boundary], rows[boundary:]
    write_csv(out / "train.csv", train)
    write_csv(out / "test.csv", test)
    manifest = {
        "manifest_version": 1,
        "recipe_version": RECIPE_VERSION,
        "seed_version": __version__,
        "python_version": platform.python_version(),
        "recipe_sha256": digest(Path(__file__)),
        "config_sha256": digest(config_path),
        "config": config_path.name,
        "random_seeds": {"features": config.seed, "outcomes": config.seed + 1,
                         "split": config.seed + 2},
        "schema": SCHEMA,
        "rows": {"features": len(rows), "train": len(train), "test": len(test)},
        "split": {"method": "seeded shuffle of unique shipment IDs, first floor(80%) train",
                  "train_fraction": 0.8, "test_fraction": 0.2,
                  "stratified": False},
        "sha256": {name: digest(out / name) for name in
                   ("features.csv", "train.csv", "test.csv")},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=HERE / "shipments.yaml")
    parser.add_argument("--out", type=Path, default=HERE / "output")
    args = parser.parse_args()
    manifest = build(args.config, args.out)
    print(f"Generated {manifest['rows']['train']} training and {manifest['rows']['test']} test shipments.")


if __name__ == "__main__":
    main()
