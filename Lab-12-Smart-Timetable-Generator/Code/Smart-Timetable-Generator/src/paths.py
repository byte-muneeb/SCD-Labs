"""Filesystem and PyInstaller-safe path utilities."""

from __future__ import annotations

import sys
from pathlib import Path


def project_root() -> Path:
    """Return the Smart-Timetable-Generator root directory."""
    return Path(__file__).resolve().parent.parent


def resource_path(rel: str | Path) -> Path:
    """Return the absolute path to a bundled read-only resource."""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS"))
    else:
        base = project_root()
    return base / rel


def default_data_dir() -> Path:
    """Return the writable runtime data directory."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent / "data"
    return project_root() / "data"


def seed_file_path() -> Path:
    """Return the path to the UIT University seed dataset JSON file."""
    return resource_path("data/uitu_seed_data.json")
