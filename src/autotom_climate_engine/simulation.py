from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from autotom_climate_engine.adapters.greenlightplus import run_greenlight_core
from autotom_climate_engine.config import require_mapping
from autotom_climate_engine.utils.files import replace_file, write_csv
from autotom_climate_engine.utils.paths import project_root
from autotom_climate_engine.weather import WeatherSettings, build_synthetic_lincoln_weather, write_weather_csv


@dataclass(frozen=True)
class SimulationOutputs:
    weather_csv: Path
    block_temperature_csv: Path
    summary_csv: Path
    greenlight_air_csv: Path
    html_plot: Path


def _greenhouse_parameter_overrides(config: dict[str, Any]) -> dict[str, float]:
    greenhouse = require_mapping(config, "greenhouse")
    return {
        "psi": float(greenhouse["roof_slope_deg"]),
        "aFlr": float(greenhouse["floor_area_m2"]),
        "aCov": float(greenhouse["cover_area_m2"]),
        "hAir": float(greenhouse["air_height_m"]),
        "hGh": float(greenhouse["average_height_m"]),
        "aRoof": float(greenhouse["roof_vent_area_m2"]),
        "pBoil": float(greenhouse["heater_capacity_w_per_m2"]) * float(greenhouse["floor_area_m2"]),
        "tSpDay": float(greenhouse["day_temperature_setpoint_c"]),
        "tSpNight": float(greenhouse["night_temperature_setpoint_c"]),
        "rhMax": float(greenhouse["max_relative_humidity_pct"]),
    }


def _extract_series(gl: dict[str, Any], group: str, key: str) -> pd.DataFrame:
    values = gl[group][key]
    return pd.DataFrame({"time_seconds": values[:, 0], key: values[:, 1]})


def _block_temperature_frame(air: pd.DataFrame, config: dict[str, Any]) -> pd.DataFrame:
    blocks = require_mapping(config, "blocks")
    names = list(blocks["names"])
    rows = int(blocks["rows"])
    columns = int(blocks["columns"])
    if rows * columns != len(names):
        raise ValueError("blocks.rows * blocks.columns must match the number of block names.")

    solar_gradient = float(blocks["solar_gain_gradient_c"])
    edge_loss = float(blocks["edge_loss_c"])
    ventilation_gradient = float(blocks["ventilation_gradient_c"])

    time_hours = air["time_seconds"].to_numpy() / 3600.0
    daylight_weight = np.maximum(0.0, np.sin(np.pi * ((time_hours % 24.0) - 6.0) / 12.0))
    base_air = air["tAir"].to_numpy()

    output = pd.DataFrame({"time_seconds": air["time_seconds"], "time_hours": time_hours})
    for idx, name in enumerate(names):
        row = idx // columns
        column = idx % columns
        east_west = (column / max(columns - 1, 1)) - 0.5
        north_south = (row / max(rows - 1, 1)) - 0.5
        edge_factor = abs(east_west) + 0.35 * abs(north_south)
        offset = (
            solar_gradient * east_west * daylight_weight
            - edge_loss * edge_factor
            - ventilation_gradient * north_south * (1.0 - daylight_weight)
        )
        output[name] = base_air + offset
    return output


def run_simulation(config: dict[str, Any]) -> tuple[SimulationOutputs, pd.DataFrame]:
    root = project_root()
    output_dir = root / "data" / "output"
    input_dir = root / "data" / "input"
    output_dir.mkdir(parents=True, exist_ok=True)
    input_dir.mkdir(parents=True, exist_ok=True)

    site = require_mapping(config, "site")
    weather = require_mapping(config, "weather")
    simulation = require_mapping(config, "simulation")

    weather_settings = WeatherSettings(
        base_temperature_c=float(weather["base_temperature_c"]),
        seasonal_amplitude_c=float(weather["seasonal_amplitude_c"]),
        daily_amplitude_c=float(weather["daily_amplitude_c"]),
        peak_solar_w_m2=float(weather["peak_solar_w_m2"]),
        wind_speed_m_s=float(weather["wind_speed_m_s"]),
        relative_humidity_pct=float(weather["relative_humidity_pct"]),
        outdoor_co2_ppm=float(weather["outdoor_co2_ppm"]),
        elevation_m=float(site["elevation_m"]),
    )
    weather_csv = write_weather_csv(
        build_synthetic_lincoln_weather(weather_settings),
        input_dir / "riseholme_synthetic_weather_5min.csv",
    )

    gl = run_greenlight_core(
        package_dir=root / "external" / "GreenLightPlus",
        weather_csv=weather_csv,
        first_day=int(simulation["first_day_of_year"]),
        duration_days=float(simulation["duration_days"]),
        output_timestep_seconds=int(simulation["output_timestep_seconds"]),
        lamp_type=str(simulation["lamp_type"]),
        mature_crop=bool(simulation["mature_crop"]),
        parameter_overrides=_greenhouse_parameter_overrides(config),
    )

    air = _extract_series(gl, "x", "tAir")
    block_temperatures = _block_temperature_frame(air, config)
    block_temperature_csv = output_dir / "riseholme_block_temperatures.csv"
    greenlight_air_csv = output_dir / "greenlight_air_temperature.csv"
    summary_csv = output_dir / "riseholme_block_temperature_summary.csv"
    html_plot = output_dir / "riseholme_temperature_blocks.html"

    write_csv(air, greenlight_air_csv)
    write_csv(block_temperatures, block_temperature_csv)
    replace_file(summary_csv)
    block_temperatures.drop(columns=["time_seconds", "time_hours"]).agg(["min", "mean", "max"]).T.to_csv(summary_csv)

    return (
        SimulationOutputs(
            weather_csv=weather_csv,
            block_temperature_csv=block_temperature_csv,
            summary_csv=summary_csv,
            greenlight_air_csv=greenlight_air_csv,
            html_plot=html_plot,
        ),
        block_temperatures,
    )
