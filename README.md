# AutoTom Climate Engine

AutoTom Climate Engine is a Dockerized greenhouse climate simulation demo for the University of Lincoln Riseholme glasshouse. It uses the upstream [GreenLightPlus](https://github.com/greenpeer/GreenLightPlus) codebase as a git submodule and wraps the core GreenLight climate model with a small, configurable Python application.

The current demo runs a two-day Riseholme-style synthetic weather simulation, then visualises estimated air temperature across six glasshouse blocks.

For a full technical walkthrough of the container, code flow, GreenLightPlus adapter, weather generation, and output process, see [TECHNICAL_PROCESS.md](TECHNICAL_PROCESS.md).

## Repository Layout

```text
autotom_climate_engine/
├── configs/                         # Simulation configuration
│   └── riseholme_demo.yaml
├── data/
│   ├── input/                       # Generated or supplied weather inputs
│   └── output/                      # Simulation CSV and HTML outputs
├── external/
│   └── GreenLightPlus/              # Git submodule
├── src/autotom_climate_engine/      # Core demo application
│   ├── adapters/                    # GreenLightPlus integration
│   └── utils/                       # Shared file/path helpers
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
└── requirements.txt
```

## Quick Start

Clone with submodules:

```bash
git clone --recurse-submodules https://github.com/rajithadesilva/autotom_climate_engine.git
cd autotom_climate_engine
```

If you already cloned without submodules:

```bash
git submodule update --init --recursive
```

Build and run the Docker container:

```bash
docker compose build
docker compose run --rm climate-demo
```

If your host user is not UID/GID `1001`, run with explicit IDs so output files stay owned by you:

```bash
UID=$(id -u) GID=$(id -g) docker compose run --rm climate-demo
```

The project folder is bind-mounted into the container at:

```text
/workspace/autotom_climate_engine
```

Outputs are written back to the host under:

```text
data/output/
```

Open the main visualisation:

```text
data/output/riseholme_temperature_blocks.html
```

## Outputs

The default run creates:

```text
data/input/riseholme_synthetic_weather_5min.csv
data/output/greenlight_air_temperature.csv
data/output/riseholme_block_temperatures.csv
data/output/riseholme_block_temperature_summary.csv
data/output/riseholme_temperature_blocks.html
```

Generated input/output files are ignored by git, while the `data/input` and `data/output` folders remain in the repo for volume mounting.

## Configuration

Edit:

```text
configs/riseholme_demo.yaml
```

Important settings:

- `simulation.duration_days`: number of simulated days.
- `simulation.first_day_of_year`: start day for the annual weather profile.
- `greenhouse.*`: floor area, cover area, height, vents, heating capacity, and setpoints.
- `blocks.*`: block names and the 2 x 3 spatial layout used for temperature visualisation.
- `weather.*`: synthetic Lincoln/Riseholme weather profile.

## Current Modelling Assumptions

Because exact Riseholme glasshouse dimensions and sensor layout were not provided, the demo currently assumes:

- Six virtual blocks in a 2 x 3 layout.
- Synthetic Lincoln/Riseholme-style weather rather than a measured EPW/weather station file.
- GreenLightPlus provides the whole-glasshouse core air temperature.
- Block temperatures are derived from the GreenLightPlus air temperature using configurable spatial offsets for solar gain, edge loss, and ventilation gradient.
- EnergyPlus/OpenStudio and RL dependencies are intentionally excluded to keep the container minimal.

Useful details to refine next:

- Actual block/compartment names and layout.
- Floor area, height, cover material, vents, heating equipment, and orientation.
- Real Riseholme weather file or sensor export.
- Temperature sensor positions and historical readings for calibration.

## Tested Docker Command

This has been tested successfully:

```bash
docker compose build
docker compose run --rm climate-demo
```

The Compose service runs as UID/GID `1001` by default in this workspace. Override `UID` and `GID` as shown above on other machines.
