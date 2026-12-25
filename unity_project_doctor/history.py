"""Local, bounded scan-history storage for Unity Project Doctor."""

from __future__ import annotations

import json
import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class HistoryStorageError(Exception):
    """Raised when scan history cannot be read or written safely."""


def default_history_path() -> Path:
    """Return the per-user history file path for the current operating system."""
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        root = Path(base) if base else Path.home() / "AppData" / "Local"
    elif sys_platform_is_macos():
        root = Path.home() / "Library" / "Application Support"
    else:
        root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return root / "UnityProjectDoctor" / "history.json"


def sys_platform_is_macos() -> bool:
    # Kept tiny and isolated so path behavior can be tested without platform tools.
    import sys
    return sys.platform == "darwin"


class ScanHistoryStore:
    """Persist the most recent scan reports locally, using atomic file replacement."""

    def __init__(self, path: str | Path | None = None, limit: int = 30) -> None:
        if limit < 1:
            raise ValueError("History limit must be at least 1.")
        self.path = Path(path) if path is not None else default_history_path()
        self.limit = limit

    def list_entries(self) -> list[dict[str, Any]]:
        """Return history entries newest-first. Missing history is an empty list."""
        if not self.path.exists():
            return []
        try:
            content = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise HistoryStorageError(f"Could not read scan history: {exc}") from exc
        if not isinstance(content, list):
            raise HistoryStorageError("Scan history file is invalid: expected a JSON array.")
        valid: list[dict[str, Any]] = []
        for entry in content:
            if isinstance(entry, dict) and isinstance(entry.get("id"), str) and isinstance(entry.get("report"), dict):
                valid.append(entry)
        return valid[: self.limit]

    def add_report(self, report: dict[str, Any]) -> dict[str, Any]:
        """Save a report and return its history entry."""
        entries = self.list_entries()
        now = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
        entry = {
            "id": uuid.uuid4().hex,
            "scanned_at": now,
            "project": str(report.get("project", "")),
            "summary": dict(report.get("summary", {})),
            "report": report,
        }
        entries.insert(0, entry)
        self._write(entries[: self.limit])
        return entry

    def get_entry(self, entry_id: str) -> dict[str, Any] | None:
        for entry in self.list_entries():
            if entry.get("id") == entry_id:
                return entry
        return None

    def delete_entry(self, entry_id: str) -> bool:
        entries = self.list_entries()
        remaining = [entry for entry in entries if entry.get("id") != entry_id]
        if len(remaining) == len(entries):
            return False
        self._write(remaining)
        return True

    def clear(self) -> int:
        entries = self.list_entries()
        self._write([])
        return len(entries)

    def _write(self, entries: list[dict[str, Any]]) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, temporary_name = tempfile.mkstemp(
                prefix=f"{self.path.name}.", suffix=".tmp", dir=str(self.path.parent)
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                    json.dump(entries, stream, ensure_ascii=False, indent=2)
                    stream.write("\n")
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary_name, self.path)
            except Exception:
                try:
                    os.unlink(temporary_name)
                except OSError:
                    pass
                raise
        except (OSError, TypeError, ValueError) as exc:
            raise HistoryStorageError(f"Could not save scan history: {exc}") from exc
