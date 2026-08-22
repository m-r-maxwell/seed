"""Loading and normalizing Seed's YAML public configuration format."""

from pathlib import Path
from typing import Any

import yaml

from seed.config.schema import DatasetConfig, DomainJobConfig


def normalize_config(raw_config: Any) -> dict[str, Any]:
    """Convert supported YAML forms to the canonical DatasetConfig shape."""
    if not isinstance(raw_config, dict):
        raise ValueError("configuration must be a YAML mapping")

    rows = raw_config.get("rows", raw_config.get("size", raw_config.get("count")))
    if rows is None:
        raise ValueError("missing rows/size/count in config")

    fields_raw = raw_config.get("fields")
    if fields_raw is None:
        raise ValueError("missing fields in config")

    fields: dict[str, dict[str, Any]] = {}
    if isinstance(fields_raw, list):
        for item in fields_raw:
            if not isinstance(item, dict):
                raise ValueError("each field must be a mapping")
            name = item.get("name")
            generator = item.get("generator")
            if not isinstance(name, str) or not name:
                raise ValueError("each field must have a non-empty name")
            if name in fields:
                raise ValueError(f"duplicate field name: {name}")
            fields[name] = _normalize_generator(generator, name)
    elif isinstance(fields_raw, dict):
        for name, generator in fields_raw.items():
            if not isinstance(name, str) or not name:
                raise ValueError("field names must be non-empty strings")
            fields[name] = _normalize_generator(generator, name)
    else:
        raise ValueError("fields must be a list or mapping")

    return {
        "name": raw_config.get("name", raw_config.get("dataset", "dataset")),
        "rows": rows,
        "fields": fields,
        "seed": raw_config.get("seed"),
    }


def _normalize_generator(generator: Any, field_name: str) -> dict[str, Any]:
    if not isinstance(generator, dict):
        raise ValueError(f"field '{field_name}' must define a generator mapping")

    # Mapping fields may wrap their generator in a `generator` key.
    if "generator" in generator:
        generator = generator["generator"]
        if not isinstance(generator, dict):
            raise ValueError(f"field '{field_name}' has an invalid generator")

    generator_type = generator.get("type")
    if not isinstance(generator_type, str) or not generator_type:
        raise ValueError(f"field '{field_name}' generator is missing a type")

    nested_config = generator.get("config", {})
    if not isinstance(nested_config, dict):
        raise ValueError(f"field '{field_name}' generator config must be a mapping")
    inline_config = {key: value for key, value in generator.items() if key not in {"type", "config"}}
    return {"type": generator_type, "config": {**nested_config, **inline_config}}


def load_raw_config(path: str | Path) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as file_handle:
        raw_config = yaml.safe_load(file_handle)
    if not isinstance(raw_config, dict):
        raise ValueError("configuration must be a YAML mapping")
    return raw_config


def is_domain_job_config(path: str | Path) -> bool:
    raw_config = load_raw_config(path)
    return "generator" in raw_config and "fields" not in raw_config


def load_domain_job_config(path: str | Path) -> DomainJobConfig:
    return DomainJobConfig.model_validate(load_raw_config(path))


def load_config(path: str | Path) -> DatasetConfig:
    raw_config = load_raw_config(path)
    return DatasetConfig.model_validate(normalize_config(raw_config))
