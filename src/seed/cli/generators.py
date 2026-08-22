import json

import typer
from rich.console import Console
from rich.table import Table

from seed.generators.domains import available_domain_generators
from seed.generators.registry import available_generators


def generators(
    format: str = typer.Option("text", "--format", "-f", help="Output format: text or json."),
) -> None:
    """List built-in generators and their purposes."""
    if format not in {"text", "json"}:
        raise typer.BadParameter("must be 'text' or 'json'", param_hint="--format")

    items = [
        {"name": generator.name, "kind": "domain", "description": generator.description}
        for generator in available_domain_generators()
    ] + [
        {"name": name, "kind": "field", "description": description}
        for name, description in available_generators()
    ]
    if format == "json":
        typer.echo(json.dumps(items, indent=2))
        return

    table = Table(title="Built-in generators")
    table.add_column("Name", style="cyan", no_wrap=True)
    table.add_column("Kind", style="magenta")
    table.add_column("Description")
    for item in items:
        table.add_row(item["name"], item["kind"], item["description"])
    Console().print(table)
