from __future__ import annotations

import os
from pathlib import Path


def project_root() -> Path:
    configured = os.getenv("AUTOTOM_PROJECT_ROOT")
    if configured:
        return Path(configured).resolve()
    return Path(__file__).resolve().parents[3]


def resolve_project_path(path: str | Path) -> Path:
    candidate = Path(path)
    if candidate.is_absolute():
        return candidate
    return project_root() / candidate
