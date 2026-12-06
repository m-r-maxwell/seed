"""Plan and generate related domain datasets."""

import hashlib
import random
import re
from collections.abc import Iterator
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from faker import Faker

from seed.config.schema import RelatedJobConfig
from seed.generators.domains import get_domain_generator
from seed.output.writers import write_records

Record = dict[str, object]


def plan_job(job: RelatedJobConfig, *, output_format: str, output_dir: str, locale: str, config_path: str) -> list[str]:
    """Validate all relationships and destinations before opening output files."""
    if output_format not in {"csv", "json"}:
        raise ValueError("related datasets require output format csv or json")
    try:
        Faker(locale)
    except (AttributeError, ValueError) as error:
        raise ValueError(f"unsupported Faker locale: {locale}") from error
    directory = Path(output_dir)
    if directory.exists() and not directory.is_dir():
        raise ValueError(f"output directory is not a directory: {directory}")

    dependencies: dict[str, set[str]] = {}
    for name, dataset in job.datasets.items():
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            raise ValueError(f"invalid dataset name '{name}'; use letters, numbers, underscores, or hyphens")
        if get_domain_generator(dataset.generator) is None:
            raise ValueError(f"dataset '{name}': unknown generator '{dataset.generator}'")
        target_path = directory / f"{name}.{output_format}"
        if target_path.resolve() == Path(config_path).resolve():
            raise ValueError("an output file would overwrite the configuration")
        dependencies[name] = set()
        if dataset.references:
            if dataset.generator != "orders":
                raise ValueError(f"dataset '{name}': references are currently supported only for orders")
            if set(dataset.references) != {"customer_id", "product_id"}:
                raise ValueError(f"dataset '{name}': orders require customer_id and product_id references")
            for key, expected in (("customer_id", "people"), ("product_id", "products")):
                ref = dataset.references[key]
                source, separator, field = ref.rpartition(".")
                if not separator or field != "id" or source not in job.datasets:
                    raise ValueError(f"dataset '{name}': invalid {key} reference '{ref}'; expected a dataset's .id")
                if job.datasets[source].generator != expected:
                    raise ValueError(f"dataset '{name}': {key} must reference a {expected} dataset")
                dependencies[name].add(source)

    pending = {name: set(deps) for name, deps in dependencies.items()}
    ordered: list[str] = []
    while pending:
        ready = [name for name, deps in pending.items() if not deps]
        if not ready:
            raise ValueError("dataset references contain a dependency cycle")
        for name in ready:
            ordered.append(name)
            del pending[name]
        for deps in pending.values():
            deps.difference_update(ready)
    return ordered


def _derived_seed(seed: int | None, name: str) -> int | None:
    if seed is None:
        return None
    digest = hashlib.sha256(f"seed:{seed}:{name}".encode()).digest()
    return int.from_bytes(digest[:16], "big")


def _money(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _related_orders(records: Iterator[Record], customers: list[Record], products: list[Record], rng: random.Random) -> Iterator[Record]:
    for order in records:
        customer = rng.choice(customers)
        product = rng.choice(products)
        order.update({
            "customer_id": customer["id"],
            "customer_name": f"{customer['first_name']} {customer['last_name']}",
            "customer_email": customer["email"],
            "product_id": product["id"],
            "product_name": product["name"],
            "product_category": product["category"],
            "product_sku": product["sku"],
            "unit_price": product["price"],
            "currency": product["currency"],
        })
        subtotal = Decimal(str(product["price"])) * int(order["quantity"])
        tax = Decimal(str(_money(subtotal * Decimal(str(order["tax_rate"])))))
        order.update(subtotal=_money(subtotal), tax=float(tax), total=_money(subtotal + tax))
        yield order


def generate_job(job: RelatedJobConfig, *, order: list[str], output_format: str, output_dir: str, seed: int | None, locale: str) -> list[Path]:
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    needed = {ref.rpartition(".")[0] for dataset in job.datasets.values() for ref in dataset.references.values()}
    parents: dict[str, list[Record]] = {}
    paths: list[Path] = []
    for name in order:
        dataset = job.datasets[name]
        generator = get_domain_generator(dataset.generator)
        dataset_seed = _derived_seed(seed, name)
        records = generator.generate(dataset.count, locale=locale, seed=dataset_seed)
        fields = list(generator.fields)
        if dataset.references:
            customers = parents[dataset.references["customer_id"].rpartition(".")[0]]
            products = parents[dataset.references["product_id"].rpartition(".")[0]]
            records = _related_orders(records, customers, products, random.Random(_derived_seed(seed, name + ":references")))
            fields.extend(("customer_id", "product_id"))
        if name in needed:
            parents[name] = list(records)
            records = iter(parents[name])
        path = directory / f"{name}.{output_format}"
        write_records(records, format=output_format, output=str(path), fieldnames=fields)
        paths.append(path)
    return paths
