from typing import Any

from pydantic import BaseModel, ConfigDict, Field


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


class RelatedDatasetConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    generator: str
    count: int = Field(gt=0)
    references: dict[str, str] = Field(default_factory=dict)


class RelatedJobConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    datasets: dict[str, RelatedDatasetConfig] = Field(min_length=1)
    seed: int | None = None
    locale: str = "en_US"
    output: OutputConfig = Field(default_factory=lambda: OutputConfig(format="csv", path="seed-output"))
