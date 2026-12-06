from collections.abc import Iterator
from pathlib import Path
from typing import Any

import typer
from rich.console import Console

from seed.config.loader import load_config, load_domain_job_config, load_raw_config
from seed.config.schema import RelatedJobConfig
from seed.engine.related import generate_job, plan_job
from seed.generators.domains import get_domain_generator
from seed.generators.registry import build_registry, validate_fields
from seed.output.writers import write_records


def generate(
    target: str | None = typer.Argument(None, help="Built-in domain name or legacy YAML configuration path."),
    config: str | None = typer.Option(None, "--config", "-c", help="Path to a YAML generation job or field-schema configuration."),
    count: int | None = typer.Option(None, "--count", "-n", min=1, help="Number of domain records to generate (default: 10)."),
    format: str | None = typer.Option(None, "--format", "-f", help="Output format: console, csv, or json."),
    output: str | None = typer.Option(None, "--output", "-o", help="Destination file for csv or json output."),
    seed: int | None = typer.Option(None, "--seed", help="Random seed for reproducible output."),
    locale: str | None = typer.Option(None, "--locale", help="Faker locale for domain generation (default: en_US)."),
    quiet: bool = typer.Option(False, "--quiet", "-q", help="Suppress status messages."),
) -> None:
    """Generate a built-in domain or a YAML-defined dataset."""
    config_path = config or (target if target and Path(target).is_file() else None)
    if config_path:
        try:
            raw_config = load_raw_config(config_path)
        except Exception as error:
            Console().print(f"[red]Invalid config: {error}[/red]")
            raise typer.Exit(code=2) from error
        if "datasets" in raw_config:
            if target and config:
                raise typer.BadParameter("do not combine a target with --config")
            if count is not None:
                raise typer.BadParameter("set counts per dataset in the configuration", param_hint="--count")
            try:
                job = RelatedJobConfig.model_validate(raw_config)
                output_format = format or job.output.format
                output_dir = output or job.output.path or "seed-output"
                job_locale = locale or job.locale
                order = plan_job(job, output_format=output_format, output_dir=output_dir, locale=job_locale, config_path=config_path)
                paths = generate_job(job, order=order, output_format=output_format, output_dir=output_dir, seed=seed if seed is not None else job.seed, locale=job_locale)
            except (ValueError, OSError) as error:
                Console(stderr=True).print(f"[red]Invalid related dataset job: {error}[/red]")
                raise typer.Exit(code=2) from error
            if not quiet:
                for path in paths:
                    Console().print(f"Wrote {path}")
        elif "generator" in raw_config and "fields" not in raw_config:
            _generate_domain_job(config_path, count=count, format=format, output=output, seed=seed, locale=locale, quiet=quiet)
        else:
            _generate_schema(config_path, format=format, output=output, seed=seed, quiet=quiet)
        return
    if not target:
        raise typer.BadParameter("provide a domain name or --config PATH", param_hint="target")

    _generate_domain(target, count=count or 10, format=format or "console", output=output, seed=seed, locale=locale or "en_US", quiet=quiet)


def _generate_domain(
    name: str, *, count: int, format: str, output: str | None, seed: int | None, locale: str, quiet: bool,
) -> None:
    generator = get_domain_generator(name)
    if generator is None:
        raise typer.BadParameter(f"unknown generator '{name}'; run 'seed generators' to discover options", param_hint="target")
    destination = output if output is not None else (None if format == "console" else f"{name}.{format}")
    try:
        write_records(generator.generate(count, locale=locale, seed=seed), format=format, output=destination, fieldnames=generator.fields)
    except ValueError as error:
        raise typer.BadParameter(str(error)) from error

    if not quiet and format != "console":
        Console().print(f"[bold green]Done:[/bold green] wrote {count} {name} records to {destination}")


def _generate_domain_job(
    config_path: str, *, count: int | None, format: str | None, output: str | None, seed: int | None, locale: str | None, quiet: bool,
) -> None:
    console = Console()
    try:
        job = load_domain_job_config(config_path)
    except Exception as error:
        console.print(f"[red]Invalid config: {error}[/red]")
        raise typer.Exit(code=2) from error

    _generate_domain(
        job.generator,
        count=count if count is not None else job.count,
        format=format or job.output.format,
        output=output if output is not None else job.output.path,
        seed=seed if seed is not None else job.seed,
        locale=locale or job.locale,
        quiet=quiet,
    )


def _generate_schema(
    config_path: str, *, format: str | None, output: str | None, seed: int | None, quiet: bool,
) -> None:
    console = Console()
    try:
        dataset = load_config(config_path)
    except Exception as error:
        console.print(f"[red]Invalid config: {error}[/red]")
        raise typer.Exit(code=2) from error

    registry = build_registry(seed if seed is not None else dataset.seed)
    errors = validate_fields(dataset.fields, registry)
    if errors:
        for error in errors:
            console.print(f"[red]{error}[/red]")
        raise typer.Exit(code=2)

    output_format = format or "csv"
    destination = output if output is not None else (None if output_format == "console" else f"{dataset.name}.{output_format}")

    def records() -> Iterator[dict[str, Any]]:
        for index in range(dataset.rows):
            yield {name: registry[field.type](field.config, index) for name, field in dataset.fields.items()}

    try:
        write_records(records(), format=output_format, output=destination, fieldnames=list(dataset.fields))
    except ValueError as error:
        raise typer.BadParameter(str(error)) from error

    if not quiet and output_format != "console":
        console.print(f"[bold green]Done:[/bold green] wrote {dataset.rows} rows to {destination}")
