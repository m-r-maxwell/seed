import csv
import json
import os
import tempfile
import unittest
from pathlib import Path

from typer.testing import CliRunner

from seed.cli.main import app


CONFIG = """
name: orders
rows: 3
fields:
  order_number:
    type: sequence
    config:
      start: 100
      step: 5
  channel:
    type: categorical
    values:
      web: 0.75
      retail: 0.25
"""


class SeedCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.runner = CliRunner()

    def test_generate_quiet_writes_expected_rows_without_output(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            config_path = directory / "config.yaml"
            output_path = directory / "orders.csv"
            config_path.write_text(CONFIG, encoding="utf-8")
            result = self.runner.invoke(app, ["generate", str(config_path), "--output", str(output_path), "--quiet"])

            self.assertEqual(result.exit_code, 0, result.output)
            self.assertEqual(result.output, "")
            with output_path.open(newline="", encoding="utf-8") as csv_file:
                rows = list(csv.DictReader(csv_file))
            self.assertEqual([row["order_number"] for row in rows], ["100", "105", "110"])
            self.assertEqual(len(rows), 3)

    def test_inspect_json_returns_normalized_schema(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "config.yaml"
            config_path.write_text(CONFIG, encoding="utf-8")
            result = self.runner.invoke(app, ["inspect", str(config_path), "--format", "json"])

            self.assertEqual(result.exit_code, 0, result.output)
            payload = json.loads(result.output)
            self.assertEqual(payload["name"], "orders")
            self.assertEqual(payload["fields"]["order_number"]["config"]["start"], 100)

    def test_invalid_generator_is_rejected_before_writing_output(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            config_path = directory / "config.yaml"
            output_path = directory / "data.csv"
            config_path.write_text("rows: 1\nfields:\n  email:\n    type: faker\n", encoding="utf-8")
            result = self.runner.invoke(app, ["generate", str(config_path), "--output", str(output_path), "--quiet"])

            self.assertEqual(result.exit_code, 2)
            self.assertIn("requires 'provider'", result.output)
            self.assertFalse(output_path.exists())

    def test_generators_json_lists_the_registry_metadata(self) -> None:
        result = self.runner.invoke(app, ["generators", "--format", "json"])

        self.assertEqual(result.exit_code, 0, result.output)
        payload = json.loads(result.output)
        self.assertIn({"name": "uuid", "kind": "field", "description": "Generate a UUID4 value."}, payload)
        self.assertIn({"name": "people", "kind": "domain", "description": "Generate coherent people with identity and contact details."}, payload)

    def test_validate_shipped_domain_job_without_generating_output(self) -> None:
        example = Path(__file__).resolve().parents[1] / "examples" / "people.yaml"
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "people.csv"
            config = Path(temp_dir) / "people.yaml"
            config.write_text(example.read_text(encoding="utf-8").replace("path: people.csv", f"path: {output.as_posix()}"), encoding="utf-8")
            result = self.runner.invoke(app, ["validate", str(config)])
            self.assertEqual(result.exit_code, 0, result.output)
            self.assertIn("people (100 records)", result.output)
            self.assertFalse(output.exists())

    def test_validate_unknown_domain_job_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config = Path(temp_dir) / "config.yaml"
            config.write_text("generator: nonexistent_domain\ncount: 1\n", encoding="utf-8")
            result = self.runner.invoke(app, ["validate", str(config)])
            self.assertEqual(result.exit_code, 2, result.output)
            self.assertIn("unknown generator 'nonexistent_domain'", result.output)

    def test_people_generation_is_reproducible_and_coherent(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            first_path = directory / "people-first.json"
            second_path = directory / "people-second.json"
            arguments = ["generate", "people", "--count", "3", "--format", "json", "--seed", "42", "--quiet"]

            first = self.runner.invoke(app, [*arguments, "--output", str(first_path)])
            second = self.runner.invoke(app, [*arguments, "--output", str(second_path)])

            self.assertEqual(first.exit_code, 0, first.output)
            self.assertEqual(second.exit_code, 0, second.output)
            self.assertEqual(first_path.read_text(encoding="utf-8"), second_path.read_text(encoding="utf-8"))
            person = json.loads(first_path.read_text(encoding="utf-8"))[0]
            self.assertEqual(person["email"], f"{person['first_name'].lower()}.{person['last_name'].lower()}.1@example.test")

    def test_products_generation_is_reproducible_and_category_aware(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            first_path = directory / "products-first.json"
            second_path = directory / "products-second.json"
            arguments = ["generate", "products", "--count", "10", "--format", "json", "--seed", "42", "--quiet"]

            first = self.runner.invoke(app, [*arguments, "--output", str(first_path)])
            second = self.runner.invoke(app, [*arguments, "--output", str(second_path)])

            self.assertEqual(first.exit_code, 0, first.output)
            self.assertEqual(second.exit_code, 0, second.output)
            self.assertEqual(first_path.read_text(encoding="utf-8"), second_path.read_text(encoding="utf-8"))
            products = json.loads(first_path.read_text(encoding="utf-8"))
            price_ranges = {
                "Books": (8.99, 34.99, "BOK"), "Electronics": (24.99, 249.99, "ELC"),
                "Home & Kitchen": (14.99, 129.99, "HMK"), "Office": (6.99, 89.99, "OFF"),
                "Outdoors": (19.99, 179.99, "OUT"),
            }
            for product in products:
                low, high, prefix = price_ranges[product["category"]]
                self.assertTrue(low <= product["price"] <= high)
                self.assertTrue(product["sku"].startswith(f"{prefix}-"))

    def test_orders_generation_has_consistent_totals(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "orders.json"
            result = self.runner.invoke(app, [
                "generate", "orders", "--count", "10", "--format", "json", "--seed", "42", "--output", str(output_path), "--quiet",
            ])

            self.assertEqual(result.exit_code, 0, result.output)
            orders = json.loads(output_path.read_text(encoding="utf-8"))
            for order in orders:
                self.assertEqual(order["subtotal"], round(order["quantity"] * order["unit_price"], 2))
                self.assertEqual(order["tax"], round(order["subtotal"] * order["tax_rate"], 2))
                self.assertEqual(order["total"], round(order["subtotal"] + order["tax"], 2))
                self.assertTrue(order["order_number"].startswith("ORD-"))
                self.assertTrue(order["product_sku"].split("-")[0] in {"BOK", "ELC", "HMK", "OFF", "OUT"})

    def test_people_csv_uses_a_sensible_default_filename(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            original_directory = Path.cwd()
            try:
                # CliRunner in this Typer release cannot isolate a filesystem, so change only within this test.
                os.chdir(directory)
                result = self.runner.invoke(app, ["generate", "people", "--count", "1", "--format", "csv", "--quiet"])
                self.assertEqual(result.exit_code, 0, result.output)
                self.assertTrue(Path("people.csv").exists())
            finally:
                os.chdir(original_directory)

    def test_schema_generation_is_reproducible_with_a_seed(self) -> None:
        config = """
rows: 2
fields:
  id:
    type: uuid
  amount:
    type: normal
    mean: 100
    stddev: 10
"""
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            config_path = directory / "config.yaml"
            first_path = directory / "first.json"
            second_path = directory / "second.json"
            config_path.write_text(config, encoding="utf-8")
            args = ["generate", "--config", str(config_path), "--format", "json", "--seed", "99", "--quiet"]

            first = self.runner.invoke(app, [*args, "--output", str(first_path)])
            second = self.runner.invoke(app, [*args, "--output", str(second_path)])

            self.assertEqual(first.exit_code, 0, first.output)
            self.assertEqual(second.exit_code, 0, second.output)
            self.assertEqual(first_path.read_text(encoding="utf-8"), second_path.read_text(encoding="utf-8"))

    def test_domain_job_config_and_cli_overrides(self) -> None:
        config = """
generator: people
count: 2
locale: en_US
seed: 20
output:
  format: json
  path: configured.json
"""
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            config_path = directory / "people.yaml"
            output_path = directory / "override.json"
            config_path.write_text(config, encoding="utf-8")
            result = self.runner.invoke(app, [
                "generate", "--config", str(config_path), "--count", "3", "--seed", "21", "--output", str(output_path), "--quiet",
            ])

            self.assertEqual(result.exit_code, 0, result.output)
            people = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual(len(people), 3)
            self.assertEqual(people[0]["id"], "person_6b01a1c12a3a2107")

    def test_version_flag(self) -> None:
        result = self.runner.invoke(app, ["--version"])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(result.output, "0.1.0\n")


if __name__ == "__main__":
    unittest.main()
