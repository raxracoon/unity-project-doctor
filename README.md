# Unity Project Doctor

A small, dependency-free Python command-line tool that checks the basic structure and selected configuration files of a Unity project.

> Status: early development (v0.1.0). Checks are intentionally conservative: a warning is not necessarily a project-breaking problem.

## Features

- Detects common Unity project folders (`Assets`, `Packages`, `ProjectSettings`).
- Validates `Packages/manifest.json` when present.
- Reads `ProjectSettings/ProjectVersion.txt` when present.
- Reports findings as readable text or JSON.
- Uses only the Python standard library.

## Requirements

- Python 3.9 or newer
- Windows, macOS, or Linux

## Run from source

```bash
python -m unity_project_doctor /path/to/your/unity-project
```

JSON output:

```bash
python -m unity_project_doctor /path/to/your/unity-project --format json
```

Run the test suite:

```bash
python -m unittest discover -s tests -v
```

## What it checks

| Check | Meaning |
|---|---|
| `Assets/` | Expected source asset folder exists |
| `Packages/` | Expected package folder exists |
| `ProjectSettings/` | Expected project settings folder exists |
| `Packages/manifest.json` | If present, it must contain valid JSON and a `dependencies` object |
| `ProjectVersion.txt` | If present, reports the Unity editor version |

The tool does not modify your project. It does not install packages, delete files, or guarantee that a project will open successfully in Unity.

## Example output

```text
Unity Project Doctor
Project: /work/MyUnityGame

[OK] Assets/ exists
[OK] Packages/ exists
[OK] ProjectSettings/ exists
[OK] Packages/manifest.json is valid
[INFO] Unity editor version: 2022.3.20f1

Summary: 4 passed, 0 warnings, 0 errors
```

## Contributing

Issues and pull requests are welcome. Please include:
- Your operating system and Python version.
- A minimal example project structure (do not upload private game assets).
- Expected behavior and actual behavior.
- Tests for new checks where practical.

## License

MIT. See [LICENSE](LICENSE).
