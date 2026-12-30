"""Abstract base interface for timetable exporters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from src.models.timetable import SchoolDataset, Timetable


class TimetableExporter(ABC):
    """Abstract base class for exporting a Timetable to an external file format."""

    @abstractmethod
    def export(
        self,
        tt: Timetable,
        ds: SchoolDataset,
        out_path: Path | str,
        section_id: str = "",
    ) -> Path:
        """Export the timetable (optionally filtered by section_id) to out_path."""
