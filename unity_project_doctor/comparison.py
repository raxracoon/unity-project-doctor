"""Compare two Unity Project Doctor reports."""

from __future__ import annotations

from collections import defaultdict
from typing import Any


def _key(finding: dict[str, Any]) -> tuple[str, str]:
    """Stable identity for a finding, independent of its severity."""
    return (
        str(finding.get("check", "")),
        str(finding.get("message", "")),
    )


def compare_reports(previous: dict[str, Any], current: dict[str, Any]) -> dict[str, Any]:
    """Compare findings in chronological order (previous -> current).

    Findings are paired by check name and message. A severity change is reported
    separately; a finding absent from the new report is resolved, and a finding
    absent from the previous report is new. The function is pure and read-only.
    """
    old_groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    new_groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)

    old_findings = previous.get("findings", [])
    new_findings = current.get("findings", [])
    if not isinstance(old_findings, list) or not isinstance(new_findings, list):
        raise ValueError("Both reports must contain a findings list.")

    for item in old_findings:
        if isinstance(item, dict):
            old_groups[_key(item)].append(item)
    for item in new_findings:
        if isinstance(item, dict):
            new_groups[_key(item)].append(item)

    introduced: list[dict[str, Any]] = []
    resolved: list[dict[str, Any]] = []
    unchanged: list[dict[str, Any]] = []
    status_changed: list[dict[str, Any]] = []

    for key in sorted(set(old_groups) | set(new_groups)):
        old_items = old_groups.get(key, [])
        new_items = new_groups.get(key, [])
        paired = min(len(old_items), len(new_items))
        for index in range(paired):
            old_item, new_item = old_items[index], new_items[index]
            old_status = str(old_item.get("status", "INFO")).upper()
            new_status = str(new_item.get("status", "INFO")).upper()
            if old_status == new_status:
                unchanged.append({"finding": new_item})
            else:
                status_changed.append({
                    "previous": old_item,
                    "current": new_item,
                    "from": old_status,
                    "to": new_status,
                })
        resolved.extend({"finding": item} for item in old_items[paired:])
        introduced.extend({"finding": item} for item in new_items[paired:])

    return {
        "introduced": introduced,
        "resolved": resolved,
        "unchanged": unchanged,
        "status_changed": status_changed,
        "summary": {
            "introduced": len(introduced),
            "resolved": len(resolved),
            "unchanged": len(unchanged),
            "status_changed": len(status_changed),
        },
    }
