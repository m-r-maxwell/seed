from collections import Counter

import typer
from rich.console import Console

from seed.config.loader import load_config


def stats(config: str = typer.Argument(..., help="Path to a Seed YAML configuration.")) -> None:
    """Summarize the size and generator composition of a dataset configuration."""
    console = Console()
    try:
        dataset = load_config(config)
    except Exception as error:
        console.print(f"[red]Invalid config: {error}[/red]")
        raise typer.Exit(code=2) from error

    counts = Counter(field.type for field in dataset.fields.values())
    console.print(f"Dataset: {dataset.name}")
    console.print(f"Rows: {dataset.rows}")
    console.print(f"Fields: {len(dataset.fields)}")
    console.print("Generators:")
    for generator, count in sorted(counts.items()):
        console.print(f"  {generator}: {count}")
