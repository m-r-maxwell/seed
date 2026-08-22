"""Coherent, ready-to-use domain record generators."""

import random
import re
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Protocol

from faker import Faker


class DomainGenerator(Protocol):
    name: str
    description: str
    fields: tuple[str, ...]

    def generate(self, count: int, *, locale: str, seed: int | None) -> Iterator[dict[str, object]]: ...


def _email_part(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", ".", normalized.lower()).strip(".") or "person"


def _region(fake: Faker) -> str:
    """Return the most specific regional value supplied by the chosen locale."""
    for provider in ("state_abbr", "state", "administrative_unit"):
        value = getattr(fake, provider, None)
        if callable(value):
            return value()
    return fake.city()


@dataclass(frozen=True)
class PeopleGenerator:
    name: str = "people"
    description: str = "Generate coherent people with identity and contact details."
    fields: tuple[str, ...] = (
        "id", "first_name", "last_name", "email", "phone", "address", "city", "state", "postal_code",
    )

    def generate(self, count: int, *, locale: str, seed: int | None) -> Iterator[dict[str, object]]:
        try:
            fake = Faker(locale)
        except AttributeError as error:
            raise ValueError(f"unsupported Faker locale: {locale}") from error
        rng = random.Random(seed)
        if seed is not None:
            fake.seed_instance(seed)

        for index in range(count):
            first_name = fake.first_name()
            last_name = fake.last_name()
            # A deterministic suffix makes duplicate names practical while keeping the address plausible.
            email = f"{_email_part(first_name)}.{_email_part(last_name)}.{index + 1}@example.test"
            yield {
                "id": f"person_{rng.getrandbits(64):016x}",
                "first_name": first_name,
                "last_name": last_name,
                "email": email,
                "phone": fake.phone_number(),
                "address": fake.street_address(),
                "city": fake.city(),
                "state": _region(fake),
                "postal_code": fake.postcode(),
            }


PRODUCT_CATALOG: dict[str, dict[str, object]] = {
    "Books": {"prefix": "BOK", "prices": (8.99, 34.99), "names": ("Hardcover Journal", "Modern Cooking Guide", "Field Notes Set", "Design Patterns Handbook")},
    "Electronics": {"prefix": "ELC", "prices": (24.99, 249.99), "names": ("Wireless Ergonomic Keyboard", "Noise-Isolating Headphones", "USB-C Dock", "Portable Power Bank")},
    "Home & Kitchen": {"prefix": "HMK", "prices": (14.99, 129.99), "names": ("Cast Iron Skillet", "Stoneware Mug Set", "Bamboo Cutting Board", "Precision Coffee Scale")},
    "Office": {"prefix": "OFF", "prices": (6.99, 89.99), "names": ("Adjustable Laptop Stand", "Gel Ink Pen Set", "Desktop Cable Organizer", "Weekly Planner")},
    "Outdoors": {"prefix": "OUT", "prices": (19.99, 179.99), "names": ("Insulated Trail Bottle", "Compact Daypack", "Rechargeable Camp Lantern", "Weatherproof Picnic Blanket")},
}


def _product_values(rng: random.Random) -> dict[str, object]:
    category = rng.choice(tuple(PRODUCT_CATALOG))
    details = PRODUCT_CATALOG[category]
    low, high = details["prices"]
    return {
        "id": f"product_{rng.getrandbits(64):016x}",
        "name": rng.choice(details["names"]),
        "category": category,
        "sku": f"{details['prefix']}-{rng.getrandbits(24):06X}",
        "price": round(rng.uniform(low, high), 2),
        "currency": "USD",
        "in_stock": rng.random() < 0.88,
    }


@dataclass(frozen=True)
class ProductsGenerator:
    name: str = "products"
    description: str = "Generate category-aware products with coherent names, SKUs, and prices."
    fields: tuple[str, ...] = ("id", "name", "category", "sku", "price", "currency", "in_stock")

    def generate(self, count: int, *, locale: str, seed: int | None) -> Iterator[dict[str, object]]:
        rng = random.Random(seed)
        for _ in range(count):
            yield _product_values(rng)


@dataclass(frozen=True)
class OrdersGenerator:
    name: str = "orders"
    description: str = "Generate coherent customer orders with product, tax, and total calculations."
    fields: tuple[str, ...] = (
        "id", "order_number", "customer_name", "customer_email", "product_name", "product_category", "product_sku",
        "quantity", "unit_price", "subtotal", "tax_rate", "tax", "total", "currency", "status", "placed_at",
    )

    def generate(self, count: int, *, locale: str, seed: int | None) -> Iterator[dict[str, object]]:
        try:
            fake = Faker(locale)
        except AttributeError as error:
            raise ValueError(f"unsupported Faker locale: {locale}") from error
        rng = random.Random(seed)
        if seed is not None:
            fake.seed_instance(seed)
        start = datetime(2024, 1, 1, tzinfo=timezone.utc)

        for index in range(count):
            first_name = fake.first_name()
            last_name = fake.last_name()
            product = _product_values(rng)
            quantity = rng.randint(1, 5)
            unit_price = product["price"]
            subtotal = round(unit_price * quantity, 2)
            tax_rate = rng.choice((0.0, 0.05, 0.0825, 0.1))
            tax = round(subtotal * tax_rate, 2)
            timestamp = start + timedelta(seconds=rng.randint(0, 31_536_000))
            yield {
                "id": f"order_{rng.getrandbits(64):016x}",
                "order_number": f"ORD-{index + 1:06d}-{rng.getrandbits(16):04X}",
                "customer_name": f"{first_name} {last_name}",
                "customer_email": f"{_email_part(first_name)}.{_email_part(last_name)}.{index + 1}@example.test",
                "product_name": product["name"],
                "product_category": product["category"],
                "product_sku": product["sku"],
                "quantity": quantity,
                "unit_price": unit_price,
                "subtotal": subtotal,
                "tax_rate": tax_rate,
                "tax": tax,
                "total": round(subtotal + tax, 2),
                "currency": "USD",
                "status": rng.choices(("delivered", "shipped", "processing"), weights=(70, 20, 10), k=1)[0],
                "placed_at": timestamp.isoformat().replace("+00:00", "Z"),
            }


DOMAIN_GENERATORS: dict[str, DomainGenerator] = {
    "people": PeopleGenerator(),
    "products": ProductsGenerator(),
    "orders": OrdersGenerator(),
}


def get_domain_generator(name: str) -> DomainGenerator | None:
    """Resolve a domain by its stable CLI name."""
    return DOMAIN_GENERATORS.get(name)


def available_domain_generators() -> list[DomainGenerator]:
    return [DOMAIN_GENERATORS[name] for name in sorted(DOMAIN_GENERATORS)]
