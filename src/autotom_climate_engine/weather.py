from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from autotom_climate_engine.utils.files import write_csv


SECONDS_PER_DAY = 24 * 60 * 60


@dataclass(frozen=True)
class WeatherSettings:
    base_temperature_c: float
    seasonal_amplitude_c: float
    daily_amplitude_c: float
    peak_solar_w_m2: float
    wind_speed_m_s: float
    relative_humidity_pct: float
    outdoor_co2_ppm: float
    elevation_m: float


def vapor_density_kg_m3(temperature_c: np.ndarray, relative_humidity_pct: float) -> np.ndarray:
    molar_gas_constant = 8.3144598
    celsius_to_kelvin = 273.15
    molar_mass_water = 18.01528e-3
    saturation_pressure = 610.78 * np.exp(17.2694 * temperature_c / (temperature_c + 238.3))
    partial_pressure = (relative_humidity_pct / 100.0) * saturation_pressure
    return partial_pressure * molar_mass_water / (molar_gas_constant * (temperature_c + celsius_to_kelvin))


def co2_density_kg_m3(temperature_c: np.ndarray, ppm: float) -> np.ndarray:
    molar_gas_constant = 8.3144598
    celsius_to_kelvin = 273.15
    molar_mass_co2 = 44.01e-3
    atmospheric_pressure = 101325.0
    return atmospheric_pressure * molar_mass_co2 * ppm * 1e-6 / (
        molar_gas_constant * (temperature_c + celsius_to_kelvin)
    )


def build_synthetic_lincoln_weather(settings: WeatherSettings, days: int = 366, step_seconds: int = 300) -> pd.DataFrame:
    steps = int(days * SECONDS_PER_DAY / step_seconds)
    step_days = step_seconds / SECONDS_PER_DAY
    datenum_start = 737485.5
    datenum = datenum_start + np.arange(steps) * step_days
    hour = (np.arange(steps) * step_seconds / 3600.0) % 24.0
    day_of_year = (np.arange(steps) * step_days) % 365.0

    seasonal = np.sin(2 * np.pi * (day_of_year - 80) / 365.0)
    daylight = np.maximum(0.0, np.sin(np.pi * (hour - 5.5) / 14.5))
    cloud_factor = 0.76 + 0.14 * np.sin(2 * np.pi * day_of_year / 9.0)
    radiation = settings.peak_solar_w_m2 * (0.45 + 0.55 * np.maximum(seasonal, 0.0)) * daylight * cloud_factor

    temperature = (
        settings.base_temperature_c
        + settings.seasonal_amplitude_c * seasonal
        + settings.daily_amplitude_c * np.sin(2 * np.pi * (hour - 7.0) / 24.0)
    )
    vapor = vapor_density_kg_m3(temperature, settings.relative_humidity_pct)
    co2 = co2_density_kg_m3(temperature, settings.outdoor_co2_ppm)
    wind = np.full(steps, settings.wind_speed_m_s)
    sky_temperature = temperature - 8.0
    soil_temperature = settings.base_temperature_c + 0.45 * settings.seasonal_amplitude_c * seasonal

    daily_rad = np.zeros(steps)
    steps_per_day = int(SECONDS_PER_DAY / step_seconds)
    for day in range(days):
        start = day * steps_per_day
        end = start + steps_per_day
        daily_rad[start:end] = radiation[start:end].sum() * step_seconds / 1e6

    return pd.DataFrame(
        {
            "DateTime": datenum,
            "Global Radiation W m-2": radiation,
            "Outdoor Temperature C": temperature,
            "Outdoor Vapor Density kg m-3": vapor,
            "Outdoor CO2 kg m-3": co2,
            "Wind Speed m s-1": wind,
            "Sky Temperature C": sky_temperature,
            "External Soil Temperature C": soil_temperature,
            "Daily Radiation MJ m-2 day-1": daily_rad,
            "Elevation m": np.full(steps, settings.elevation_m),
        }
    )


def write_weather_csv(frame: pd.DataFrame, output_path: Path) -> Path:
    return write_csv(frame, output_path)
