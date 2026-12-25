# Unity Project Doctor

A read-only Unity project diagnostic tool with a desktop interface and command-line interface. It checks project structure, package configuration, asset metadata, assembly definitions, serialized script references, and enabled build scene paths.

> **Status:** early development (v0.6.0). Findings are conservative diagnostics, not a guarantee that a project will compile or build.

## Desktop app (Windows)

### Run from source

1. Install Python 3.9 or newer (Python 3.11 is recommended).
2. Extract this repository ZIP.
3. Double-click `run_gui_windows.bat`.
4. Click **Browse…**, select the Unity project root (the folder containing `Assets`, `Packages`, and `ProjectSettings`), then click **Scan project**.
5. Select a finding to see its description and suggested next step.

### Standalone Windows executable

A Windows x64 executable can be built with `build_windows_exe.bat` or downloaded from the GitHub Releases page when a release asset is published. Users of the standalone executable do not need Python installed.

## Version 0.6.0 desktop features

- Browse for a Unity project and run a scan in the background.
- Filter findings by status and inspect suggested next steps.
- Export machine-readable JSON reports.
- Export self-contained HTML reports that can be opened in a browser or shared with a team.
- Automatically save the most recent 30 scan reports in local user data.
- Open scan history, load a previous report, delete one history entry, or clear all history.
- Compare consecutive scans of the same project directly from the desktop interface, showing newly introduced, resolved, unchanged, and severity-changed findings.
- Preserve the command-line interface and existing scanner checks.

## Local scan history and privacy

Scan history is stored on the computer where the desktop app runs. It includes the scanned project path, scan time, summary, and finding details. The history is not uploaded or sent anywhere by the application.

Typical locations:

- Windows: `%LOCALAPPDATA%\\UnityProjectDoctor\\history.json`
- macOS: `~/Library/Application Support/UnityProjectDoctor/history.json`
- Linux: `$XDG_DATA_HOME/UnityProjectDoctor/history.json` or `~/.local/share/UnityProjectDoctor/history.json`

Use **Scan history… → Clear history…** in the desktop app to remove saved history. If reports include private project paths or configuration details, review them before sharing.

## Command-line interface

```bash
python -m unity_project_doctor "D:/path/to/your/unity-project"
python -m unity_project_doctor "D:/path/to/your/unity-project" --format json
python -m unity_project_doctor.gui
```

The CLI remains available. It returns exit code `1` if errors are found and `0` otherwise.

## Run tests

```bash
python -m unittest discover -s tests -v
```

## Current checks

- Expected Unity folders (`Assets`, `Packages`, `ProjectSettings`).
- `Packages/manifest.json` and `packages-lock.json` validation.
- Unity editor version metadata.
- Enabled build scene references.
- Asset `.meta` files, GUID format, and duplicate GUIDs.
- Basic `.asmdef` and `.asmref` validation.
- Common null `m_Script` markers in text-based Unity assets.

## Safety and limitations

All scanning is read-only. The tool does not modify or delete project files, install packages, run Unity, or compile C# scripts. History is stored locally as described above. HTML reports are generated locally and contain no external scripts or network dependencies. Static diagnostics cannot prove that every script, asset, scene, or build is valid. Always keep backups and use version control before making repairs.

## License

MIT. See [LICENSE](LICENSE).
