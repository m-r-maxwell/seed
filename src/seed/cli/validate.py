import typer
from rich.console import Console

from seed.config.loader import load_config, load_domain_job_config, load_raw_config
from seed.config.schema import RelatedJobConfig
from seed.engine.related import plan_job
from seed.generators.domains import get_domain_generator
from seed.generators.registry import build_registry, validate_fields


def validate(config: str = typer.Argument(..., help="Path to a Seed YAML configuration.")) -> None:
    """Validate a Seed YAML configuration and its generators."""
    console = Console()
    try:
        raw = load_raw_config(config)
        if "datasets" in raw:
            job = RelatedJobConfig.model_validate(raw)
            plan_job(job, output_format=job.output.format, output_dir=job.output.path or "seed-output", locale=job.locale, config_path=config)
            console.print(f"[green]✓ Valid related dataset job:[/green] {len(job.datasets)} datasets")
            return
        if "generator" in raw and "fields" not in raw:
            domain_job = load_domain_job_config(config)
            if get_domain_generator(domain_job.generator) is None:
                raise ValueError(f"unknown generator '{domain_job.generator}'; run 'seed generators' to discover options")
            console.print(f"[green]✓ Valid domain job:[/green] {domain_job.generator} ({domain_job.count} records)")
            return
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
