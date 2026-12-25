"""Command-line interface."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .checks import inspect_project


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="unity-project-doctor",
        description="Read-only diagnostics for Unity project structure and configuration.",
    )
    parser.add_argument("project", type=Path, help="Path to the Unity project folder")
    parser.add_argument(
        "--format", choices=("text", "json"), default="text",
        help="Output format (default: text)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = inspect_project(args.project)

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print("Unity Project Doctor")
        print(f"Project: {report['project']}\n")
        for item in report["findings"]:
            print(f"[{item['status']}] {item['check']}: {item['message']}")
            if item.get("suggestion"):
                print(f"       Suggestion: {item['suggestion']}")
        summary = report["summary"]
        print(
            "\nSummary: "
            f"{summary['passed']} passed, "
            f"{summary['warnings']} warnings, "
            f"{summary['errors']} errors, "
            f"{summary['info']} info"
        )

    return 1 if report["summary"]["errors"] else 0
