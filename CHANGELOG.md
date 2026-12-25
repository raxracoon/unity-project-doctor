# Changelog

## 0.6.0

- Added scan comparison for consecutive scans of the same Unity project.
- Highlights newly introduced findings, resolved findings, unchanged findings, and severity changes.
- Added comparison support when loading historical scans.
- Kept scan history local and all diagnostics read-only.
- Added unit tests for comparison logic.


## 0.5.0

- Added local scan history with a bounded, per-user history file (last 30 scans).
- Added a scan history window to load previous reports, delete individual entries, or clear history.
- Added standalone HTML report export with severity badges, summary cards, findings, and suggested next steps.
- HTML output escapes report content and uses no external scripts, fonts, or network resources.
- Kept the existing command-line interface, JSON export, scanner checks, and read-only behavior.

## 0.4.0



- Added a Tkinter desktop app with folder browsing and one-click scanning.
- Added a findings table with severity colours and status filtering.
- Added a details panel showing the selected finding and suggested next step.
- Added JSON report export.
- Scans run in a worker thread so the interface remains responsive.
- Added a Windows double-click launcher and optional PyInstaller executable builder.
- Preserved the existing command-line interface and read-only scanner.

## 0.3.0

- Added missing `.meta` file detection under `Assets/`.
- Added `.meta` GUID format and duplicate GUID checks.
- Added basic `.asmdef` and `.asmref` validation.
- Added detection of null `m_Script` references in text-based Unity assets.
- Added regression tests and documented the checks' limitations.

## 0.2.0

- Added package lock, dependency consistency, Unity version, build scene, and suggested-fix checks.
