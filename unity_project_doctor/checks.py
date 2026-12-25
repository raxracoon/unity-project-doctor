"""Read-only checks for a Unity project directory."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _finding(check: str, status: str, message: str) -> dict[str, str]:
    return {"check": check, "status": status, "message": message}


def inspect_project(project_path: str | Path) -> dict[str, Any]:
    """Inspect a directory and return structured findings.

    This function is read-only. It never creates, edits, or deletes project files.
    """
    root = Path(project_path).expanduser().resolve()
    findings: list[dict[str, str]] = []

    if not root.exists():
        return {
            "project": str(root),
            "is_directory": False,
            "findings": [_finding("project_path", "ERROR", "Path does not exist.")],
            "summary": {"passed": 0, "warnings": 0, "errors": 1},
        }

    if not root.is_dir():
        return {
            "project": str(root),
            "is_directory": False,
            "findings": [_finding("project_path", "ERROR", "Path is not a directory.")],
            "summary": {"passed": 0, "warnings": 0, "errors": 1},
        }

    for folder in ("Assets", "Packages", "ProjectSettings"):
        if (root / folder).is_dir():
            findings.append(_finding(folder, "OK", f"{folder}/ exists."))
        else:
            findings.append(
                _finding(folder, "WARNING", f"{folder}/ folder was not found.")
            )

    manifest = root / "Packages" / "manifest.json"
    if manifest.exists():
        try:
            content = json.loads(manifest.read_text(encoding="utf-8"))
            if not isinstance(content, dict):
                raise ValueError("top-level JSON value must be an object")
            dependencies = content.get("dependencies")
            if dependencies is None:
                findings.append(
                    _finding(
                        "package_manifest",
                        "WARNING",
                        "manifest.json is valid JSON but has no dependencies object.",
                    )
                )
            elif not isinstance(dependencies, dict):
                findings.append(
                    _finding(
                        "package_manifest",
                        "ERROR",
                        "The dependencies value in manifest.json must be an object.",
                    )
                )
            else:
                findings.append(
                    _finding(
                        "package_manifest",
                        "OK",
                        f"manifest.json is valid ({len(dependencies)} dependencies).",
                    )
                )
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
            findings.append(
                _finding("package_manifest", "ERROR", f"Could not read manifest.json: {exc}")
            )
    else:
        findings.append(
            _finding(
                "package_manifest",
                "INFO",
                "Packages/manifest.json was not found; package validation was skipped.",
            )
        )

    version_file = root / "ProjectSettings" / "ProjectVersion.txt"
    if version_file.is_file():
        try:
            version_text = version_file.read_text(encoding="utf-8").strip()
            if version_text:
                first_line = version_text.splitlines()[0]
                findings.append(
                    _finding("unity_version", "INFO", f"Unity editor version: {first_line}")
                )
            else:
                findings.append(
                    _finding("unity_version", "WARNING", "ProjectVersion.txt is empty.")
                )
        except (OSError, UnicodeError) as exc:
            findings.append(
                _finding("unity_version", "WARNING", f"Could not read ProjectVersion.txt: {exc}")
            )
    else:
        findings.append(
            _finding(
                "unity_version",
                "INFO",
                "ProjectSettings/ProjectVersion.txt was not found.",
            )
        )

    summary = {
        "passed": sum(item["status"] == "OK" for item in findings),
        "warnings": sum(item["status"] == "WARNING" for item in findings),
        "errors": sum(item["status"] == "ERROR" for item in findings),
    }
    return {
        "project": str(root),
        "is_directory": True,
        "findings": findings,
        "summary": summary,
    }
