<div style="text-align: center">
  <h1>Seed</h1>
 </div>

 <div style="text-align: center">
<img src="seed.png" height="250" width="250">
 </div>

# Seed

A declarative synthetic dataset generation framework.

## Vision

Seed models realistic datasets using configurable generators, relationships,
and business rules instead of simply producing random fake records.

This repository is a working v0.1 prototype.

## Quickstart

Create and activate a Python virtual environment, then install the package in editable mode:

```bash
python -m venv venv
source venv/bin/activate
pip install -e .
```

The project exposes a CLI entrypoint `seed` (configured in `pyproject.toml`). You can also run the CLI directly from the repository root with `PYTHONPATH=src`:

```bash
# generate people directly (prints JSON records to the terminal)
seed generate people --count 10 --seed 42
seed generate products --count 10 --seed 42
seed generate orders --count 10 --seed 42

# generate a reproducible CSV fixture set
seed generate people --count 100 --locale en_US --seed 42 --format csv --output people.csv

# run a reusable YAML field-schema job (the positional path remains supported)
seed generate examples/customer.yaml --output customers.csv --seed 42

# run a reusable domain job, with flags overriding YAML when supplied
seed generate --config examples/people.yaml
seed generate --config examples/products.yaml
seed generate --config examples/orders.yaml
seed generate --config examples/people.yaml --count 25 --format json --output people.json

# or run directly from the repo (no install required)
PYTHONPATH=src python -m seed.cli.main generate examples/customer.yaml --output customers.csv
```

Other commands:

```bash
seed validate examples/customer.yaml         # validate config and generator params
seed inspect examples/customer.yaml          # print dataset schema summary
seed inspect examples/customer.yaml -f json  # emit normalized JSON for tools/CI
seed stats examples/customer.yaml            # summarize field and generator counts
seed generators                              # list built-in generators
seed --version                               # print the installed Seed version
```

## Notes

- `generate` supports a number of built-in generator types: `uuid`, `faker`, `normal`, `categorical`, `const`, `sequence`, and `sample`.
- Built-in domain generators: `people` creates coherent names/contact details; `products` creates category-aware names, SKUs, prices, and stock status; `orders` calculates consistent quantities, subtotals, tax, totals, and timestamps.
- Use `--seed` to reproduce either domain or field-schema output. Use `--locale` with domain generators for locale-aware Faker data.
- A domain job YAML uses `generator`, `count`, optional `locale`/`seed`, and an `output` block. CLI flags override its values for one-off runs.
- Use `--quiet` or `-q` with file output to suppress status messages (useful for CI):

```bash
seed generate people --count 100 --format json --output people.json --seed 42 --quiet
```

## Domain job YAML

`people`, `products`, and `orders` all support the same reusable job format.
Ready-to-run examples are available in [examples](examples/):

```bash
seed generate --config examples/people.yaml
seed generate --config examples/products.yaml
seed generate --config examples/orders.yaml
```

For example, an orders job can be written as:

```yaml
generator: orders
count: 250
locale: en_US
seed: 42
output:
  format: csv
  path: orders.csv
```

`products` does not require a locale, while `people` and `orders` use it for Faker-based customer information. Any command-line `--count`, `--seed`, `--locale`, `--format`, or `--output` value overrides the YAML setting.

## Related datasets

Generate customers, products, and orders together using the example job:

```bash
seed validate examples/ecommerce.yaml
seed generate --config examples/ecommerce.yaml
seed generate --config examples/ecommerce.yaml --seed 42 --format json --output ./fixtures
```

The example writes `customers.csv`, `products.csv`, and `orders.csv` to `seed-output/`. Each order has `customer_id` and `product_id` values that reference records in the corresponding files; its customer details, product details, and price match those records. The example configuration is:

```yaml
seed: 42
output:
  format: csv
  path: seed-output
datasets:
  customers:
    generator: people
    count: 100
  products:
    generator: products
    count: 50
  orders:
    generator: orders
    count: 500
    references:
      customer_id: customers.id
      product_id: products.id
```

Dataset names can be customized; Seed generates referenced datasets first. For related jobs, `--output` is a directory and `--format` accepts `csv` or `json`. Paths are relative to the current working directory. The seed, locale, format, and output directory can be overridden on the command line; counts are set per dataset in YAML. Existing files with the same dataset names are overwritten. Referenced datasets are held in memory to select parents; order records are streamed. This initial relationship support requires both customer and product references on an orders dataset.

## Machine learning example

[Warehouse late-delivery walkthrough](examples/warehouse-ml/README.md) generates reproducible synthetic shipments with Seed, splits the data, and trains a simple classifier. No new core dependencies.

## Development tasks

This repo includes a `Taskfile.yaml` with common tasks for running and experimenting. See `Taskfile.yaml` for details.

## Development

Run the standard-library test suite without extra test dependencies:

```bash
PYTHONPATH=src python -m unittest discover -s tests
```

## Next steps

Next steps include additional coherent domain generators (companies, reviews, and loans), more relationship types, and business-rule evaluation.
