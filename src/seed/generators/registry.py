"""Built-in generator registry and validation."""

import random
import uuid
from collections.abc import Callable
from typing import Any

from faker import Faker

from seed.config.schema import FieldConfig

GeneratorFunction = Callable[[dict[str, Any], int], Any]

GENERATOR_DESCRIPTIONS = {
    "categorical": "Choose a value using a list or weighted mapping.",
    "const": "Use the same value in every generated row.",
    "faker": "Call a Faker provider, such as first_name or email.",
    "normal": "Generate a value from a normal distribution.",
    "sample": "Choose a value from a list of choices.",
    "sequence": "Generate incrementing numeric values.",
    "uuid": "Generate a UUID4 value.",
}


def available_generators() -> list[tuple[str, str]]:
    """Return built-in generator metadata in stable CLI display order."""
    return sorted(GENERATOR_DESCRIPTIONS.items())


def build_registry(seed: int | None = None) -> dict[str, GeneratorFunction]:
    fake = Faker()
    rng = random.Random(seed)
    if seed is not None:
        fake.seed_instance(seed)

    def const(config: dict[str, Any], index: int) -> Any:
        return config.get("value")

    def sequence(config: dict[str, Any], index: int) -> Any:
        return config.get("start", 0) + index * config.get("step", 1)

    def sample(config: dict[str, Any], index: int) -> Any:
        return rng.choice(config["choices"])

    def uuid_value(config: dict[str, Any], index: int) -> str:
        return str(uuid.UUID(int=rng.getrandbits(128), version=4))

    def faker_value(config: dict[str, Any], index: int) -> Any:
        return getattr(fake, config["provider"])()

    def normal(config: dict[str, Any], index: int) -> float | int:
        value = rng.gauss(config["mean"], config["stddev"])
        return round(value) if config.get("round", False) else value

    def categorical(config: dict[str, Any], index: int) -> Any:
        values = config["values"]
        if isinstance(values, dict):
            return rng.choices(list(values), weights=list(values.values()), k=1)[0]
        return rng.choice(values)

    return {
        "const": const,
        "sequence": sequence,
        "sample": sample,
        "uuid": uuid_value,
        "faker": faker_value,
        "normal": normal,
        "categorical": categorical,
    }


def validate_fields(fields: dict[str, FieldConfig], registry: dict[str, GeneratorFunction]) -> list[str]:
    """Return user-facing errors for unsupported or unusable generator configs."""
    errors: list[str] = []
    fake = Faker()
    for field_name, field in fields.items():
        config = field.config
        if field.type not in registry:
            errors.append(f"Unknown generator type '{field.type}' for field '{field_name}'")
            continue

        if field.type == "faker":
            provider = config.get("provider")
            if not isinstance(provider, str) or not provider:
                errors.append(f"Field '{field_name}': faker generator requires 'provider'")
            elif not callable(getattr(fake, provider, None)):
                errors.append(f"Field '{field_name}': faker has no provider '{provider}'")
        elif field.type == "normal":
            _require_numbers(field_name, config, ("mean", "stddev"), errors)
            stddev = config.get("stddev")
            if isinstance(stddev, (int, float)) and not isinstance(stddev, bool) and stddev <= 0:
                errors.append(f"Field '{field_name}': normal 'stddev' must be > 0")
        elif field.type == "categorical":
            values = config.get("values")
            if not isinstance(values, (dict, list)) or not values:
                errors.append(f"Field '{field_name}': categorical requires non-empty 'values'")
            elif isinstance(values, dict):
                if not all(isinstance(weight, (int, float)) and not isinstance(weight, bool) and weight >= 0 for weight in values.values()):
                    errors.append(f"Field '{field_name}': categorical weights must be non-negative numbers")
                elif sum(values.values()) <= 0:
                    errors.append(f"Field '{field_name}': categorical weights must total more than zero")
        elif field.type == "sample":
            if not isinstance(config.get("choices"), list) or not config["choices"]:
                errors.append(f"Field '{field_name}': sample requires non-empty 'choices'")
        elif field.type == "sequence":
            _require_numbers(field_name, config, ("start", "step"), errors, defaults={"start", "step"})
    return errors


def _require_numbers(
    field_name: str,
    config: dict[str, Any],
    keys: tuple[str, ...],
    errors: list[str],
    defaults: set[str] | None = None,
) -> None:
    defaults = defaults or set()
    for key in keys:
        if key not in config and key not in defaults:
            errors.append(f"Field '{field_name}': generator requires '{key}'")
        elif key in config and (not isinstance(config[key], (int, float)) or isinstance(config[key], bool)):
            errors.append(f"Field '{field_name}': '{key}' must be numeric")
