"""Small, tkinter-independent helpers used by the desktop interface."""

from __future__ import annotations

from typing import Any


def _count_label(value: int, singular: str, plural: str) -> str:
    return f"{value} {singular if value == 1 else plural}"


def format_summary(summary: dict[str, int]) -> str:
    """Return a concise, grammatically correct summary string for a scan report."""
    passed = summary.get("passed", 0)
    warnings = summary.get("warnings", 0)
    errors = summary.get("errors", 0)
    info = summary.get("info", 0)
    return "   ".join((
        _count_label(passed, "check passed", "checks passed"),
        _count_label(warnings, "warning", "warnings"),
        _count_label(errors, "error", "errors"),
        _count_label(info, "info item", "info items"),
    ))


def filter_findings(
    findings: list[dict[str, Any]], selected_status: str
) -> list[dict[str, Any]]:
    """Filter findings by status; ALL returns every finding."""
    if selected_status == "ALL":
        return list(findings)
    return [item for item in findings if item.get("status") == selected_status]
