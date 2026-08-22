import typer
from rich.console import Console

from seed.config.loader import load_config
from seed.generators.registry import build_registry, validate_fields


def validate(config: str = typer.Argument(..., help="Path to a Seed YAML configuration.")) -> None:
    """Validate a Seed YAML configuration and its generators."""
    console = Console()
    try:
        dataset = load_config(config)
    except Exception as error:
        console.print(f"[red]Invalid config: {error}[/red]")
        raise typer.Exit(code=2) from error

    errors = validate_fields(dataset.fields, build_registry())
    if errors:
        console.print("[red]Validation failed:[/red]")
        for error in errors:
            console.print(f" - {error}")
        raise typer.Exit(code=2)

    console.print(f"[green]✓ Valid configuration:[/green] {dataset.name} ({dataset.rows} rows, {len(dataset.fields)} fields)")
