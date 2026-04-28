from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from autotom_climate_engine.utils.files import replace_file


def write_temperature_plot(block_temperatures: pd.DataFrame, output_path: Path, title: str) -> Path:
    fig = go.Figure()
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

    fig.update_layout(
        title=title,
        xaxis_title="Simulation time (hours)",
        yaxis_title="Air temperature (deg C)",
        template="plotly_white",
        hovermode="x unified",
        legend_title="Glasshouse block",
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    replace_file(output_path)
    fig.write_html(output_path, include_plotlyjs="cdn", full_html=True)
    return output_path
