from __future__ import annotations

from pathlib import Path

import pandas as pd


def replace_file(path: Path) -> None:
    if path.exists():
        path.unlink()


def write_csv(frame: pd.DataFrame, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    replace_file(path)
    frame.to_csv(path, index=False)
    return path
