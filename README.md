# Unity Project Doctor

A read-only Unity project diagnostic tool with both a desktop interface and a command-line interface. It checks project structure, package configuration, asset metadata, assembly definitions, serialized script references, and enabled build scene paths.

> **Status:** early development (v0.4.0). Findings are conservative diagnostics, not a guarantee that a project will compile or build.

## Desktop app (Windows)

### Option A: Double-click launcher

1. Install Python 3.9 or newer. On Windows, choose the python.org installer option that adds Python to PATH.
2. Extract this repository ZIP.
3. Double-click `run_gui_windows.bat`.
4. Click **Browse…**, select the Unity project root (the folder containing `Assets`, `Packages`, and `ProjectSettings`), then click **Scan project**.
5. Select a finding to see its description and suggested next step. Use **Export JSON report…** to save the full report.

The launcher opens the GUI without a console window. This option requires Python to be installed.

### Option B: Build a standalone Windows executable

To create an executable that can be run on a Windows computer without Python installed:

1. On a Windows development computer with Python installed, double-click `build_windows_exe.bat`.
2. The script installs PyInstaller and builds `dist/UnityProjectDoctor.exe`.
3. Distribute the resulting executable from the `dist` folder.

The executable is built for the Windows architecture on which the build script is run. Build and test it on Windows before distributing it. PyInstaller is only needed to build the executable, not to use the source GUI.

### Start GUI from a terminal (optional)

```bash
python -m unity_project_doctor.gui
```

Or, after installing the package:

```bash
unity-project-doctor-gui
```

## Command-line interface

```bash
python -m unity_project_doctor "D:/path/to/your/unity-project"
python -m unity_project_doctor "D:/path/to/your/unity-project" --format json
```

The CLI remains available. It returns exit code `1` if errors are found and `0` otherwise.

## Features

- Checks `Assets`, `Packages`, and `ProjectSettings`.
- Validates `Packages/manifest.json` and `packages-lock.json`.
- Checks direct dependency entries against the package lock file.
- Reads and sanity-checks `ProjectVersion.txt`.
- Checks enabled scene references in `EditorBuildSettings.asset`.
- Checks asset `.meta` files for missing files, malformed GUIDs, and duplicate GUIDs.
- Validates basic JSON structure and field types in `.asmdef` and `.asmref` files.
- Detects common null `m_Script` markers in text-based Unity assets.
- Desktop UI provides folder browsing, one-click scanning, severity filtering, finding details, suggestions, and JSON export.

## Run tests

```bash
python -m unittest discover -s tests -v
```

## Safety and limitations

All scanning is read-only. The tool does not modify or delete project files, install packages, run Unity, or compile C# scripts. Some Unity assets are binary or use serialization formats that cannot be inspected. Static diagnostics can identify common problems but cannot prove that every script, asset, scene, or build is valid. Always keep backups and use version control before making repairs.

## License

MIT. See [LICENSE](LICENSE).
