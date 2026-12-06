import csv
import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from typer.testing import CliRunner

from seed.cli.main import app


CONFIG = """
seed: 42
output:
  format: csv
datasets:
  orders:
    generator: orders
    count: 20
    references:
      customer_id: customers.id
      product_id: products.id
  products:
    generator: products
    count: 4
  customers:
    generator: people
    count: 5
"""


class RelatedDatasetsTests(unittest.TestCase):
    def test_references_and_details_match_csv_and_json(self):
        runner = CliRunner()
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            config = directory / "job.yaml"
            config.write_text(CONFIG, encoding="utf-8")
            for output_format in ("csv", "json"):
                output_dir = directory / output_format
                args = ["generate", "--config", str(config), "--format", output_format, "--output", str(output_dir), "--quiet"]
                result = runner.invoke(app, args)
                self.assertEqual(result.exit_code, 0, result.output)
                first = {p.name: p.read_bytes() for p in output_dir.iterdir()}
                result = runner.invoke(app, args)
                self.assertEqual(result.exit_code, 0, result.output)
                self.assertEqual(first, {p.name: p.read_bytes() for p in output_dir.iterdir()})

                def read(name):
                    path = output_dir / f"{name}.{output_format}"
                    with path.open(encoding="utf-8", newline="") as fh:
                        return json.load(fh) if output_format == "json" else list(csv.DictReader(fh))

                customers = {r["id"]: r for r in read("customers")}
                products = {r["id"]: r for r in read("products")}
                orders = read("orders")
                self.assertEqual((len(customers), len(products), len(orders)), (5, 4, 20))
                for order in orders:
                    customer, product = customers[order["customer_id"]], products[order["product_id"]]
                    self.assertEqual(order["customer_email"], customer["email"])
                    self.assertEqual(order["customer_name"], f"{customer['first_name']} {customer['last_name']}")
                    self.assertEqual(order["product_sku"], product["sku"])
                    self.assertEqual(order["product_name"], product["name"])
                    self.assertEqual(Decimal(str(order["unit_price"])), Decimal(str(product["price"])))
                    self.assertEqual(Decimal(str(order["total"])), Decimal(str(order["subtotal"])) + Decimal(str(order["tax"])))

                result = runner.invoke(app, [*args, "--seed", "43"])
                self.assertEqual(result.exit_code, 0, result.output)
                self.assertNotEqual(first, {p.name: p.read_bytes() for p in output_dir.iterdir()})

    def test_invalid_reference_is_rejected_before_output(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            config = directory / "job.yaml"
            config.write_text(CONFIG.replace("customers.id", "missing.id"), encoding="utf-8")
            output_dir = directory / "output"
            result = CliRunner().invoke(app, ["generate", "--config", str(config), "--output", str(output_dir), "--quiet"])
            self.assertEqual(result.exit_code, 2)
            self.assertIn("invalid customer_id reference", result.output)
            self.assertFalse(output_dir.exists())

    def test_validate_related_job(self):
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / "job.yaml"
            config.write_text(CONFIG, encoding="utf-8")
            result = CliRunner().invoke(app, ["validate", str(config)])
            self.assertEqual(result.exit_code, 0, result.output)
            self.assertIn("3 datasets", result.output)
