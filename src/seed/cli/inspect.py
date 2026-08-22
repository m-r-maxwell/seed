import json

import typer
from rich.console import Console

from seed.config.loader import load_config


def inspect(
    config: str = typer.Argument(..., help="Path to a Seed YAML configuration."),
    format: str = typer.Option("text", "--format", "-f", help="Output format: text or json."),
) -> None:
    """Print a normalized dataset schema summary."""
    if format not in {"text", "json"}:
        raise typer.BadParameter("must be 'text' or 'json'", param_hint="--format")
    try:
        dataset = load_config(config)
    except Exception as error:
        Console().print(f"[red]Invalid config: {error}[/red]")
        raise typer.Exit(code=2) from error

    if format == "json":
        typer.echo(json.dumps(dataset.model_dump(), indent=2, default=str))
        return

    console = Console()
    console.print(f"Dataset: {dataset.name}\n")
    console.print(f"Rows: {dataset.rows}\n")
    console.print("Fields\n")
    for name, field in dataset.fields.items():
        console.print(name)
        console.print(f"    {field.type}")
        for key, value in field.config.items():
            console.print(f"        {key}: {value}")
