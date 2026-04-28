# AutoTom Climate Engine Technical Process

This document explains the end-to-end technical process for the Dockerized Riseholme glasshouse climate demo. It is written for someone who wants to understand what happens when the container runs, how GreenLightPlus is used, where assumptions are applied, and where outputs are produced.

## 1. High-Level Flow

The current demo follows this process:

```text
docker compose run --rm climate-demo
        |
        v
Docker starts autotom-climate run --config configs/riseholme_demo.yaml
        |
        v
CLI loads YAML configuration
        |
        v
Synthetic Lincoln/Riseholme weather CSV is generated
        |
        v
GreenLightPlus core GreenLightModel runs whole-glasshouse simulation
        |
        v
Whole-glasshouse tAir is extracted
        |
        v
Six block-level temperatures are estimated using configurable spatial offsets
        |
        v
CSV summaries and Plotly HTML visualisation are written to data/output/
```

The core climate model comes from the GreenLightPlus git submodule:

```text
external/GreenLightPlus
```

The AutoTom code wraps this model in a cleaner project structure and Docker runtime.

## 2. Docker Runtime

The container is intentionally minimal. It uses Python 3.10 and installs only the dependencies needed for the core climate demo:

```dockerfile
FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AUTOTOM_PROJECT_ROOT=/workspace/autotom_climate_engine

WORKDIR /workspace/autotom_climate_engine

COPY requirements.txt pyproject.toml README.md ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY src ./src
RUN pip install --no-cache-dir -e .

ENTRYPOINT ["autotom-climate"]
CMD ["run", "--config", "configs/riseholme_demo.yaml"]
```

The Compose file bind-mounts the repository into the container:

```yaml
services:
  climate-demo:
    build: .
    image: autotom-climate-engine:latest
    working_dir: /workspace/autotom_climate_engine
    user: "${UID:-1001}:${GID:-1001}"
    volumes:
      - .:/workspace/autotom_climate_engine
    command: ["run", "--config", "configs/riseholme_demo.yaml"]
```

This is important because generated files are saved back into the host project folder:

```text
data/input/
data/output/
```

## 3. Configuration

The default scenario is defined in:

```text
configs/riseholme_demo.yaml
```

Example sections:

```yaml
simulation:
  first_day_of_year: 91
  duration_days: 2
  output_timestep_seconds: 900
  lamp_type: "none"
  mature_crop: true

greenhouse:
  floor_area_m2: 720
  cover_area_m2: 870
  air_height_m: 4.2
  average_height_m: 4.8
  roof_vent_area_m2: 84
  roof_slope_deg: 22
  heater_capacity_w_per_m2: 180
  day_temperature_setpoint_c: 20.0
  night_temperature_setpoint_c: 17.0
  max_relative_humidity_pct: 85
```

The block layout is also configurable:

```yaml
blocks:
  rows: 2
  columns: 3
  names:
    - "North-West"
    - "North-Centre"
    - "North-East"
    - "South-West"
    - "South-Centre"
    - "South-East"
  solar_gain_gradient_c: 1.2
  edge_loss_c: 0.5
  ventilation_gradient_c: 0.7
```

At this stage the block values are not independent GreenLightPlus compartments. GreenLightPlus produces one whole-glasshouse air temperature, and the block-level view applies configurable offsets to make a spatial demo.

## 4. CLI Entry Point

The Docker entrypoint runs the installed console command:

```bash
autotom-climate run --config configs/riseholme_demo.yaml
```

That command is implemented in:

```text
src/autotom_climate_engine/cli.py
```

Core flow:

```python
@app.command()
def run(config: Path = typer.Option(Path("configs/riseholme_demo.yaml"), "--config", "-c")) -> None:
    config_path = resolve_project_path(config)
    loaded = load_config(config_path)
    outputs, block_temperatures = run_simulation(loaded)
    title = f"{require_mapping(loaded, 'site')['name']} block temperatures"
    write_temperature_plot(block_temperatures, outputs.html_plot, title)
```

The CLI does three jobs:

- Resolves the config path inside the mounted project.
- Calls the simulation pipeline.
- Writes the HTML temperature plot.

## 5. Weather Generation

The current demo generates synthetic Lincoln/Riseholme-style weather because no measured Riseholme EPW or sensor export is available yet.

The weather builder is in:

```text
src/autotom_climate_engine/weather.py
```

The settings are collected from YAML:

```python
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
```

The generated weather has the format expected by GreenLightPlus:

```python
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
```

The generated file is saved here:

```text
data/input/riseholme_synthetic_weather_5min.csv
```

The model uses 5-minute weather input internally. The output timestep is configurable separately using:

```yaml
simulation:
  output_timestep_seconds: 900
```

## 6. Greenhouse Parameter Mapping

The YAML greenhouse values are translated into the parameter names used by GreenLightPlus.

This happens in:

```text
src/autotom_climate_engine/simulation.py
```

Snippet:

```python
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
```

These overrides are passed into GreenLightPlus as `gl_params={"p": parameter_overrides}`.

## 7. GreenLightPlus Integration

The adapter is in:

```text
src/autotom_climate_engine/adapters/greenlightplus.py
```

GreenLightPlus is not installed as a separate pip package. Instead, the repo is included as a git submodule and registered dynamically as a Python package:

```python
def _register_greenlightplus_package(package_dir: Path) -> None:
    if not package_dir.exists():
        raise FileNotFoundError(f"GreenLightPlus submodule not found at {package_dir}")

    module = sys.modules.get("GreenLightPlus")
    if module is None:
        module = types.ModuleType("GreenLightPlus")
        module.__path__ = [str(package_dir)]
        sys.modules["GreenLightPlus"] = module
```

Then the core model class is imported:

```python
module = importlib.import_module("GreenLightPlus.core.green_light_model")
return module.GreenLightModel
```

The wrapper uses a small subclass to force GreenLightPlus to use the locally generated CSV directly:

```python
class LocalCsvGreenLightModel(model_class):
    def _get_weather_data_path(self) -> str:
        return str(weather_csv)
```

The actual model run is:

```python
return model.run_model(
    gl_params={"p": parameter_overrides},
    season_length=duration_days,
    season_interval=duration_days,
    step=0,
    time_step=output_timestep_seconds,
)
```

The returned `gl` object is the GreenLightPlus nested dictionary containing model states, disturbances, controls, parameters, and auxiliary variables.

## 8. Extracting Air Temperature

GreenLightPlus stores state variables under `gl["x"]`. The whole-glasshouse air temperature is `tAir`.

AutoTom extracts it into a tidy DataFrame:

```python
def _extract_series(gl: dict[str, Any], group: str, key: str) -> pd.DataFrame:
    values = gl[group][key]
    return pd.DataFrame({"time_seconds": values[:, 0], key: values[:, 1]})
```

Called as:

```python
air = _extract_series(gl, "x", "tAir")
```

This file is written to:

```text
data/output/greenlight_air_temperature.csv
```

## 9. Block Temperature Estimation

The current GreenLightPlus run is a single-zone model. To visualise multiple Riseholme blocks, AutoTom creates block-level estimates from the GreenLightPlus `tAir` series.

This happens in `_block_temperature_frame()`:

```python
daylight_weight = np.maximum(0.0, np.sin(np.pi * ((time_hours % 24.0) - 6.0) / 12.0))
base_air = air["tAir"].to_numpy()
```

Each block gets a spatial offset based on:

- East-west solar gain.
- Edge heat loss.
- North-south ventilation gradient.
- Time-of-day daylight weighting.

Snippet:

```python
offset = (
    solar_gradient * east_west * daylight_weight
    - edge_loss * edge_factor
    - ventilation_gradient * north_south * (1.0 - daylight_weight)
)
output[name] = base_air + offset
```

This produces columns such as:

```text
time_seconds,time_hours,North-West,North-Centre,North-East,South-West,South-Centre,South-East
```

The block time series is written to:

```text
data/output/riseholme_block_temperatures.csv
```

A min/mean/max summary is written to:

```text
data/output/riseholme_block_temperature_summary.csv
```

## 10. Visualisation

The HTML plot is generated with Plotly in:

```text
src/autotom_climate_engine/visualization.py
```

Each block column becomes one line:

```python
for column in block_temperatures.columns:
    if column in {"time_seconds", "time_hours"}:
        continue
    fig.add_trace(
        go.Scatter(
            x=block_temperatures["time_hours"],
            y=block_temperatures[column],
            mode="lines",
            name=column,
        )
    )
```

The output file is:

```text
data/output/riseholme_temperature_blocks.html
```

Open this file in a browser to inspect the simulated block temperatures.

## 11. Output File Handling

Output files are replaced on each run. The helper is:

```text
src/autotom_climate_engine/utils/files.py
```

Core helper:

```python
def write_csv(frame: pd.DataFrame, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    replace_file(path)
    frame.to_csv(path, index=False)
    return path
```

This keeps repeated Docker runs predictable.

## 12. What Happens When You Run It

Run:

```bash
docker compose build
docker compose run --rm climate-demo
```

The expected terminal output is similar to:

```text
Start with a mature crop
Simulation complete.
Weather input: /workspace/autotom_climate_engine/data/input/riseholme_synthetic_weather_5min.csv
GreenLight air temperature: /workspace/autotom_climate_engine/data/output/greenlight_air_temperature.csv
Block temperatures: /workspace/autotom_climate_engine/data/output/riseholme_block_temperatures.csv
Block summary: /workspace/autotom_climate_engine/data/output/riseholme_block_temperature_summary.csv
HTML visualisation: /workspace/autotom_climate_engine/data/output/riseholme_temperature_blocks.html
```

Because the host repository is mounted into the container, these files appear in the local project folder too.

## 13. Why EnergyPlus and RL Are Not Installed Yet

GreenLightPlus supports EnergyPlus integration and reinforcement learning workflows, but those require heavier dependencies such as OpenStudio and Ray. This demo intentionally uses the GreenLightPlus core climate model only, keeping Docker build time and image size lower.

The current minimal dependencies are:

```text
numpy
pandas
plotly
pyyaml
scipy
typer
```

EnergyPlus/OpenStudio can be added later if the project needs building-level energy analysis instead of the current core climate simulation.

## 14. Known Assumptions To Replace With Real Riseholme Data

The current version is a working technical demo, not a calibrated digital twin. The main assumptions are:

- Riseholme is represented by six virtual blocks in a 2 x 3 grid.
- Weather is synthetic and Lincoln/Riseholme-like.
- GreenLightPlus is run as a single-zone whole-glasshouse model.
- Per-block temperatures are estimated from configurable offsets.
- Dimensions and equipment values in `configs/riseholme_demo.yaml` are placeholders.

To make it site-specific, replace or calibrate:

- Actual compartment/block layout.
- Exact floor area, cover area, height, vent area, orientation, and heating capacity.
- Real weather input or sensor export.
- Actual temperature sensor locations.
- Historical measured temperatures for calibration and validation.

## 15. Main Files To Read Next

Start with these files in order:

```text
configs/riseholme_demo.yaml
src/autotom_climate_engine/cli.py
src/autotom_climate_engine/simulation.py
src/autotom_climate_engine/weather.py
src/autotom_climate_engine/adapters/greenlightplus.py
src/autotom_climate_engine/visualization.py
Dockerfile
docker-compose.yml
```

That path mirrors the actual runtime path from command line to model output.
