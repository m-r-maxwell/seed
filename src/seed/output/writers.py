"""Output formatters that consume generator records without owning generation."""

import csv
import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any, TextIO

import typer

SUPPORTED_FORMATS = {"console", "csv", "json"}


def write_records(
    records: Iterable[dict[str, Any]], *, format: str, output: str | None, fieldnames: tuple[str, ...] | list[str],
) -> None:
    if format not in SUPPORTED_FORMATS:
        raise ValueError(f"unsupported output format '{format}'; choose console, csv, or json")
    if format == "console":
        if output:
            raise ValueError("--output cannot be used with --format console")
        for record in records:
            typer.echo(json.dumps(record, default=str))
        return
    if not output:
        raise ValueError(f"--output is required for {format} output")

    path = Path(output)
    if format == "csv":
        with path.open("w", newline="", encoding="utf-8") as file_handle:
            writer = csv.DictWriter(file_handle, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            for record in records:
                writer.writerow({key: _csv_value(value) for key, value in record.items()})
        return

    with path.open("w", encoding="utf-8") as file_handle:
        _write_json(records, file_handle)


def _csv_value(value: object) -> str:
    return "" if value is None else str(value).replace("\r", " ").replace("\n", " ")


def _write_json(records: Iterable[dict[str, Any]], file_handle: TextIO) -> None:
    file_handle.write("[\n")
    first = True
    for record in records:
        if not first:
            file_handle.write(",\n")
        json.dump(record, file_handle, default=str)
        first = False
    file_handle.write("\n]\n")
