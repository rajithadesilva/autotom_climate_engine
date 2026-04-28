from __future__ import annotations

from pathlib import Path

import typer

from autotom_climate_engine.config import load_config, require_mapping
from autotom_climate_engine.simulation import run_simulation
from autotom_climate_engine.utils.paths import resolve_project_path
from autotom_climate_engine.visualization import write_temperature_plot


app = typer.Typer(help="Run AutoTom glasshouse climate simulations.")


@app.callback()
def main() -> None:
    """AutoTom climate engine command group."""


@app.command()
def run(config: Path = typer.Option(Path("configs/riseholme_demo.yaml"), "--config", "-c")) -> None:
    config_path = resolve_project_path(config)
    loaded = load_config(config_path)
    outputs, block_temperatures = run_simulation(loaded)
    title = f"{require_mapping(loaded, 'site')['name']} block temperatures"
    write_temperature_plot(block_temperatures, outputs.html_plot, title)

    typer.echo("Simulation complete.")
    typer.echo(f"Weather input: {outputs.weather_csv}")
    typer.echo(f"GreenLight air temperature: {outputs.greenlight_air_csv}")
    typer.echo(f"Block temperatures: {outputs.block_temperature_csv}")
    typer.echo(f"Block summary: {outputs.summary_csv}")
    typer.echo(f"HTML visualisation: {outputs.html_plot}")
