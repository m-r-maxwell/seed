import typer

from . import generate, generators, inspect as inspect_cmd, stats, validate
from seed.version import __version__

app = typer.Typer(help="Synthetic dataset generation framework")


def _show_version(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(False, "--version", callback=_show_version, is_eager=True, help="Show the Seed version and exit."),
) -> None:
    """Synthetic dataset generation framework."""


app.command()(generate.generate)
app.command()(validate.validate)
app.command()(stats.stats)
app.command()(inspect_cmd.inspect)
app.command()(generators.generators)

if __name__ == "__main__":
    app()
