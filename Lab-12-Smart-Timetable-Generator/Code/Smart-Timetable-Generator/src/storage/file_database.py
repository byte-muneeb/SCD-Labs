"""Embedded JSON file-storage database with atomic writes, backups, and approval gate."""

from __future__ import annotations

import json
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from src.models.enums import TimetableStatus
from src.models.timetable import SchoolDataset, Timetable, ValidationConflict
from src.paths import default_data_dir, seed_file_path


class ApprovalGateError(Exception):
    """Raised when attempting to save an APPROVED timetable that has conflicts."""

    def __init__(self, conflicts: list[ValidationConflict]) -> None:
        self.conflicts: list[ValidationConflict] = list(conflicts)
        report = "\n".join(conflict.format_report() for conflict in self.conflicts)
        message = (
            "Cannot approve timetable with validation conflicts:\n" + report
            if report
            else "Cannot approve timetable due to validation conflicts."
        )
        super().__init__(message)


class FileDatabase:
    """Custom JSON file-storage database backed by atomic writes and snapshots."""

    CORE_COLLECTIONS: tuple[str, ...] = (
        "departments",
        "instructors",
        "classrooms",
        "sections",
        "timeslots",
        "courses",
    )
    METADATA_FILE: str = "metadata.json"
    TIMETABLES_FILE: str = "timetables.json"

    def __init__(
        self,
        base_dir: str | Path | None = None,
        seed_path: str | Path | None = None,
    ) -> None:
        resolved_base = (
            Path(base_dir) if base_dir is not None else default_data_dir()
        )
        resolved_seed = (
            Path(seed_path) if seed_path is not None else seed_file_path()
        )
        self.base_dir: Path = resolved_base
        self.seed_path: Path = resolved_seed
        self.db_directory: Path = self.base_dir / "db"
        self.backup_directory: Path = self.base_dir / "backups"
        self.schema_version: str = "1.0"

    def _core_files(self) -> list[Path]:
        files = [self.db_directory / self.METADATA_FILE]
        files.extend(
            self.db_directory / f"{name}.json" for name in self.CORE_COLLECTIONS
        )
        return files

    def dataset_exists(self) -> bool:
        """Return True iff all core dataset JSON files exist in db/."""
        return all(path.is_file() for path in self._core_files())

    @staticmethod
    def _read_json(path: Path) -> Any:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _read_active_term(self) -> str:
        meta_path = self.db_directory / self.METADATA_FILE
        if meta_path.is_file():
            try:
                raw_meta = self._read_json(meta_path)
                if isinstance(raw_meta, dict) and raw_meta.get("active_term"):
                    return str(raw_meta["active_term"])
            except (OSError, ValueError):
                pass
        return "Fall 2026"

    @staticmethod
    def _extract_collection(raw: Any, key: str) -> list[Any]:
        if isinstance(raw, dict):
            items = raw.get(key, [])
            return list(items) if isinstance(items, list) else []
        if isinstance(raw, list):
            return list(raw)
        return []

    def load_dataset(self) -> SchoolDataset:
        """Load all dataset collections from db/, seeding automatically on first run."""
        if not self.dataset_exists():
            return self.seed_from_file()

        meta_raw = self._read_json(self.db_directory / self.METADATA_FILE)
        meta = meta_raw if isinstance(meta_raw, dict) else {}

        payload: dict[str, Any] = {
            "metadata": meta,
            "schema_version": meta.get("schema_version", self.schema_version),
            "updated_at": meta.get("updated_at"),
        }
        for name in self.CORE_COLLECTIONS:
            raw = self._read_json(self.db_directory / f"{name}.json")
            payload[name] = self._extract_collection(raw, name)

        return SchoolDataset.from_dict(payload)

    def seed_from_file(self, path: str | Path | None = None) -> SchoolDataset:
        """Read seed JSON and write all dataset collections and seed timetables."""
        source = Path(path) if path is not None else self.seed_path
        raw_seed = self._read_json(source)
        if not isinstance(raw_seed, dict):
            raise ValueError(f"Seed file must contain a JSON object: {source}")

        ds = SchoolDataset.from_dict(raw_seed)
        meta = raw_seed.get("metadata") or {}
        active_term = str(meta.get("active_term") or "Fall 2026")
        self._write_dataset(ds, active_term=active_term)

        raw_timetables = self._extract_collection(raw_seed, "timetables")
        timetables = [
            tt if isinstance(tt, Timetable) else Timetable.from_dict(tt)
            for tt in raw_timetables
        ]
        self.atomic_write_json(
            self.db_directory / self.TIMETABLES_FILE,
            {"timetables": [tt.to_dict() for tt in timetables]},
        )
        return ds

    def _write_dataset(self, ds: SchoolDataset, active_term: str | None = None) -> None:
        self.db_directory.mkdir(parents=True, exist_ok=True)
        term = active_term if active_term is not None else self._read_active_term()
        serialized = ds.to_dict()

        metadata_payload = {
            "schema_version": serialized.get("schema_version", self.schema_version),
            "updated_at": serialized.get("updated_at"),
            "active_term": term,
        }
        self.atomic_write_json(self.db_directory / self.METADATA_FILE, metadata_payload)

        for name in self.CORE_COLLECTIONS:
            self.atomic_write_json(
                self.db_directory / f"{name}.json",
                {name: serialized[name]},
            )

    def save_dataset(self, ds: SchoolDataset) -> None:
        """Atomically persist all dataset collections and metadata.json."""
        self._write_dataset(ds)

    def load_timetables(self) -> list[Timetable]:
        """Load timetables from db/timetables.json, returning [] if missing."""
        tt_path = self.db_directory / self.TIMETABLES_FILE
        if not tt_path.is_file():
            return []
        raw = self._read_json(tt_path)
        items = self._extract_collection(raw, "timetables")
        return [
            item if isinstance(item, Timetable) else Timetable.from_dict(item)
            for item in items
        ]

    def save_timetable(
        self,
        tt: Timetable,
        ds: SchoolDataset,
        validator: Any = None,
    ) -> None:
        """Upsert a timetable by timetable_id, enforcing the approval gate and backups."""
        if tt.status == TimetableStatus.APPROVED:
            active_validator = validator
            if active_validator is None:
                from src.engine.validator import ConflictValidator

                active_validator = ConflictValidator()
            conflicts = active_validator.validate_timetable(tt, ds)
            if conflicts:
                raise ApprovalGateError(conflicts)

        existing = self.load_timetables()
        replaced = False
        updated_list: list[Timetable] = []

        for stored in existing:
            if stored.timetable_id == tt.timetable_id:
                if stored.status == TimetableStatus.APPROVED:
                    self.create_backup()
                updated_list.append(tt)
                replaced = True
            else:
                updated_list.append(stored)

        if not replaced:
            updated_list.append(tt)

        self.atomic_write_json(
            self.db_directory / self.TIMETABLES_FILE,
            {"timetables": [item.to_dict() for item in updated_list]},
        )

    def delete_timetable(self, timetable_id: str) -> bool:
        """Remove a timetable by id (backing up first if APPROVED). Returns True if deleted."""
        existing = self.load_timetables()
        target_tt: Timetable | None = None
        remaining: list[Timetable] = []

        for item in existing:
            if item.timetable_id == timetable_id and target_tt is None:
                target_tt = item
            else:
                remaining.append(item)

        if target_tt is None:
            return False

        if target_tt.status == TimetableStatus.APPROVED:
            self.create_backup()

        self.atomic_write_json(
            self.db_directory / self.TIMETABLES_FILE,
            {"timetables": [item.to_dict() for item in remaining]},
        )
        return True

    def create_backup(self) -> Path:
        """Copy current db/ JSON files into a unique timestamped directory under backups/."""
        self.backup_directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_name = f"backup_{stamp}"

        backup_path: Path | None = None
        suffix = 0
        while backup_path is None:
            name = base_name if suffix == 0 else f"{base_name}_{suffix}"
            candidate = self.backup_directory / name
            try:
                candidate.mkdir(parents=True, exist_ok=False)
                backup_path = candidate
            except FileExistsError:
                suffix += 1

        if self.db_directory.is_dir():
            for item in self.db_directory.iterdir():
                if item.is_file() and not item.name.endswith(".tmp"):
                    shutil.copy2(item, backup_path / item.name)

        return backup_path

    def reset_to_seed(self) -> SchoolDataset:
        """Create a backup if db/ has files, then restore all collections from seed."""
        if self.db_directory.is_dir() and any(self.db_directory.iterdir()):
            self.create_backup()
        return self.seed_from_file()

    @staticmethod
    def atomic_write_json(target: Path, payload: dict[str, Any] | list[Any]) -> None:
        """Atomically write UTF-8 JSON (indent=2) using temp file, fsync, and os.replace."""
        target_path = Path(target)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = target_path.with_name(f"{target_path.name}.tmp")
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)
                f.write("\n")
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, target_path)
        except Exception:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            raise
