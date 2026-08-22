from typing import Any

from pydantic import BaseModel, Field


class FieldConfig(BaseModel):
    type: str
    config: dict[str, Any] = Field(default_factory=dict)


class DatasetConfig(BaseModel):
    name: str = "dataset"
    rows: int = Field(gt=0)
    fields: dict[str, FieldConfig] = Field(min_length=1)
    seed: int | None = None


class OutputConfig(BaseModel):
    format: str = "console"
    path: str | None = None


class DomainJobConfig(BaseModel):
    generator: str
    count: int = Field(default=10, gt=0)
    locale: str = "en_US"
    seed: int | None = None
    output: OutputConfig = Field(default_factory=OutputConfig)
