from __future__ import annotations

import importlib
import sys
import types
from pathlib import Path
from typing import Any


def _register_greenlightplus_package(package_dir: Path) -> None:
    if not package_dir.exists():
        raise FileNotFoundError(f"GreenLightPlus submodule not found at {package_dir}")

    module = sys.modules.get("GreenLightPlus")
    if module is None:
        module = types.ModuleType("GreenLightPlus")
        module.__path__ = [str(package_dir)]  # type: ignore[attr-defined]
        sys.modules["GreenLightPlus"] = module


def load_greenlight_model_class(package_dir: Path) -> type:
    _register_greenlightplus_package(package_dir)
    module = importlib.import_module("GreenLightPlus.core.green_light_model")
    return module.GreenLightModel


def run_greenlight_core(
    package_dir: Path,
    weather_csv: Path,
    first_day: int,
    duration_days: float,
    output_timestep_seconds: int,
    lamp_type: str,
    mature_crop: bool,
    parameter_overrides: dict[str, Any],
) -> dict[str, Any]:
    model_class = load_greenlight_model_class(package_dir)

    class LocalCsvGreenLightModel(model_class):  # type: ignore[misc, valid-type]
        def _get_weather_data_path(self) -> str:
            return str(weather_csv)

    model = LocalCsvGreenLightModel(
        first_day=first_day,
        lampType=lamp_type,
        isMature=mature_crop,
        csv_path=str(weather_csv),
    )
    return model.run_model(
        gl_params={"p": parameter_overrides},
        season_length=duration_days,
        season_interval=duration_days,
        step=0,
        time_step=output_timestep_seconds,
    )
