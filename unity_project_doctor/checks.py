"""Read-only checks for a Unity project directory."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


def _finding(
    check: str, status: str, message: str, suggestion: str = ""
) -> dict[str, str]:
    return {
        "check": check,
        "status": status,
        "message": message,
        "suggestion": suggestion,
    }


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def _check_manifest(root: Path, findings: list[dict[str, str]]) -> dict[str, Any] | None:
    manifest = root / "Packages" / "manifest.json"
    if not manifest.is_file():
        findings.append(_finding(
            "package_manifest", "INFO",
            "Packages/manifest.json was not found; package validation was skipped.",
            "If this is a Unity project, open it in Unity and let the Package Manager generate the manifest.",
        ))
        return None

    try:
        content = json.loads(_read_text(manifest))
        if not isinstance(content, dict):
            raise ValueError("top-level JSON value must be an object")
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        findings.append(_finding(
            "package_manifest", "ERROR", f"Could not read manifest.json: {exc}",
            "Open Packages/manifest.json, fix the JSON syntax, and ensure its top-level value is an object.",
        ))
        return None

    dependencies = content.get("dependencies")
    if not isinstance(dependencies, dict):
        findings.append(_finding(
            "package_manifest", "ERROR",
            "The dependencies value in manifest.json must be an object.",
            'Use a JSON object for "dependencies", with package names mapped to non-empty version or source strings.',
        ))
        return None

    invalid = [
        name for name, value in dependencies.items()
        if not isinstance(name, str) or not name.strip()
        or not isinstance(value, str) or not value.strip()
    ]
    if invalid:
        findings.append(_finding(
            "package_manifest", "ERROR",
            f"manifest.json contains {len(invalid)} invalid dependency name/value pair(s).",
            "Give every dependency a non-empty package name and a non-empty string version or source.",
        ))
        return None

    registries = content.get("scopedRegistries", [])
    if not isinstance(registries, list):
        findings.append(_finding(
            "package_manifest_registries", "ERROR",
            '"scopedRegistries" in manifest.json must be an array.',
            'Change "scopedRegistries" to an array of registry objects or remove the property.',
        ))
        return None

    malformed_registry = False
    for registry in registries:
        if not isinstance(registry, dict):
            malformed_registry = True
            break
        if not all(isinstance(registry.get(key), str) and registry[key].strip()
                   for key in ("name", "url")):
            malformed_registry = True
            break
        if not isinstance(registry.get("scopes"), list) or not all(
            isinstance(scope, str) and scope.strip() for scope in registry["scopes"]
        ):
            malformed_registry = True
            break
    if malformed_registry:
        findings.append(_finding(
            "package_manifest_registries", "ERROR",
            "One or more scoped registry entries are malformed.",
            "Each scoped registry needs non-empty name and url strings plus a scopes array of strings.",
        ))
    else:
        findings.append(_finding(
            "package_manifest", "OK",
            f"manifest.json is valid ({len(dependencies)} dependencies).",
        ))
        if registries:
            findings.append(_finding(
                "package_manifest_registries", "OK",
                f"{len(registries)} scoped package registry/registries configured.",
            ))
    return dependencies


def _check_lockfile(
    root: Path, findings: list[dict[str, str]], manifest_dependencies: dict[str, Any] | None
) -> None:
    lockfile = root / "Packages" / "packages-lock.json"
    if not lockfile.is_file():
        findings.append(_finding(
            "packages_lock", "INFO",
            "Packages/packages-lock.json was not found; resolved package checks were skipped.",
            "Open the project in Unity and allow Package Manager to resolve packages and generate the lock file.",
        ))
        return

    try:
        data = json.loads(_read_text(lockfile))
        if not isinstance(data, dict) or not isinstance(data.get("dependencies"), dict):
            raise ValueError('top-level object must contain a "dependencies" object')
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        findings.append(_finding(
            "packages_lock", "ERROR", f"Could not validate packages-lock.json: {exc}",
            "Restore or regenerate Packages/packages-lock.json using Unity Package Manager.",
        ))
        return

    packages = data["dependencies"]
    malformed = []
    for package_name, details in packages.items():
        if not isinstance(package_name, str) or not package_name.strip() or not isinstance(details, dict):
            malformed.append(str(package_name))
            continue
        version = details.get("version")
        depth = details.get("depth")
        if not isinstance(version, str) or not version.strip():
            malformed.append(package_name)
        elif depth is not None and (
            isinstance(depth, bool) or not isinstance(depth, int) or depth < 0
        ):
            malformed.append(package_name)
        package_dependencies = details.get("dependencies", {})
        if not isinstance(package_dependencies, dict) or not all(
            isinstance(k, str) and isinstance(v, str)
            for k, v in package_dependencies.items()
        ):
            malformed.append(package_name)

    if malformed:
        findings.append(_finding(
            "packages_lock", "ERROR",
            f"packages-lock.json has malformed entries: {', '.join(sorted(set(malformed))[:5])}.",
            "Regenerate the lock file with Unity Package Manager; each package entry needs a version and valid metadata.",
        ))
        return

    findings.append(_finding(
        "packages_lock", "OK",
        f"packages-lock.json is valid ({len(packages)} resolved packages).",
    ))
    if manifest_dependencies is not None:
        missing = sorted(set(manifest_dependencies) - set(packages))
        if missing:
            findings.append(_finding(
                "locked_dependencies", "WARNING",
                "Direct manifest dependencies missing from the lock file: " + ", ".join(missing[:8]) + ".",
                "Open the project in Unity and let Package Manager resolve dependencies; inspect the Console if resolution fails.",
            ))
        else:
            findings.append(_finding(
                "locked_dependencies", "OK",
                "All direct manifest dependencies are present in the package lock file.",
            ))


def _check_version(root: Path, findings: list[dict[str, str]]) -> None:
    version_file = root / "ProjectSettings" / "ProjectVersion.txt"
    if not version_file.is_file():
        findings.append(_finding(
            "unity_version", "INFO",
            "ProjectSettings/ProjectVersion.txt was not found.",
            "Open and save the project in Unity to generate its editor version metadata.",
        ))
        return
    try:
        text = _read_text(version_file)
    except (OSError, UnicodeError) as exc:
        findings.append(_finding(
            "unity_version", "WARNING", f"Could not read ProjectVersion.txt: {exc}",
            "Check file permissions and encoding, then reopen the project in Unity.",
        ))
        return

    match = re.search(r"(?m)^\s*m_EditorVersion:\s*(\S+)\s*$", text)
    if not match:
        findings.append(_finding(
            "unity_version", "WARNING",
            "ProjectVersion.txt does not contain an m_EditorVersion value.",
            "Restore ProjectSettings/ProjectVersion.txt from version control or save the project in Unity Hub.",
        ))
        return
    version = match.group(1)
    if not re.fullmatch(r"\d+\.\d+\.\d+[abfp]\d+", version):
        findings.append(_finding(
            "unity_version", "WARNING",
            f"Unity editor version '{version}' has an unfamiliar format.",
            "Confirm the version string in Unity Hub; avoid manually guessing or changing the editor version.",
        ))
    else:
        findings.append(_finding(
            "unity_version", "INFO", f"Unity editor version: {version}",
        ))


def _check_build_scenes(root: Path, findings: list[dict[str, str]]) -> None:
    settings = root / "ProjectSettings" / "EditorBuildSettings.asset"
    if not settings.is_file():
        findings.append(_finding(
            "build_scenes", "INFO",
            "EditorBuildSettings.asset was not found; build scene references were skipped.",
            "Configure scenes under File > Build Profiles (or Build Settings in older Unity versions) and save the project.",
        ))
        return
    try:
        content = _read_text(settings)
    except (OSError, UnicodeError) as exc:
        findings.append(_finding(
            "build_scenes", "WARNING", f"Could not read EditorBuildSettings.asset: {exc}",
            "Check file permissions and reopen/save the project in Unity.",
        ))
        return

    entries = re.findall(
        r"(?m)^\s*-\s*enabled:\s*([01])\s*\n\s*path:\s*([^\r\n]+)",
        content,
    )
    if not entries:
        findings.append(_finding(
            "build_scenes", "INFO",
            "No build scene entries were found in EditorBuildSettings.asset.",
            "Add scenes to your build configuration if you intend to create a player build.",
        ))
        return

    enabled = [scene.strip().strip('"').strip("'") for flag, scene in entries if flag == "1"]
    if not enabled:
        findings.append(_finding(
            "build_scenes", "WARNING",
            f"{len(entries)} build scene(s) are listed, but none are enabled.",
            "Enable at least one scene in the build configuration if the project should produce a playable build.",
        ))
        return

    missing = []
    unsafe = []
    assets_root = (root / "Assets").resolve()
    for scene in enabled:
        scene_path = Path(scene.replace("\\", "/"))
        if scene_path.is_absolute() or ".." in scene_path.parts or not scene.startswith("Assets/"):
            unsafe.append(scene)
            continue
        candidate = (root / scene_path).resolve()
        try:
            candidate.relative_to(assets_root)
        except ValueError:
            unsafe.append(scene)
            continue
        if not candidate.is_file():
            missing.append(scene)

    if unsafe:
        findings.append(_finding(
            "build_scenes", "WARNING",
            "Build settings contain scene paths outside Assets/: " + ", ".join(unsafe[:5]) + ".",
            "Use project-relative scene paths inside Assets and re-add the scenes through Unity's build configuration UI.",
        ))
    if missing:
        findings.append(_finding(
            "build_scenes", "WARNING",
            "Enabled build scene file(s) were not found: " + ", ".join(missing[:5]) + ".",
            "Restore the missing .unity scene files or remove stale entries from the build configuration.",
        ))
    if not unsafe and not missing:
        findings.append(_finding(
            "build_scenes", "OK",
            f"All {len(enabled)} enabled build scene reference(s) exist under Assets/.",
        ))



def _iter_asset_paths(assets_root: Path):
    """Yield asset files/directories without following symlinks."""
    ignored_names = {".git", ".vs", "Library", "Temp", "obj", "bin"}
    if not assets_root.is_dir():
        return
    for path in assets_root.rglob("*"):
        try:
            if path.is_symlink():
                continue
            relative_parts = path.relative_to(assets_root).parts
        except (OSError, ValueError):
            continue
        if any(part in ignored_names for part in relative_parts):
            continue
        yield path


def _check_asset_meta(root: Path, findings: list[dict[str, str]]) -> None:
    """Check missing and malformed .meta files and duplicate asset GUIDs."""
    assets_root = root / "Assets"
    if not assets_root.is_dir():
        findings.append(_finding(
            "asset_meta", "INFO", "Asset metadata checks were skipped because Assets/ is missing.",
            "Restore the Assets/ folder or confirm that the selected folder is the Unity project root.",
        ))
        return

    missing: list[str] = []
    malformed: list[str] = []
    guid_paths: dict[str, list[str]] = {}

    for path in _iter_asset_paths(assets_root):
        try:
            is_dir = path.is_dir()
        except OSError:
            continue
        if path.name.endswith(".meta"):
            continue
        meta_path = Path(str(path) + ".meta")
        if not meta_path.is_file():
            missing.append(path.relative_to(root).as_posix())

    for meta_path in assets_root.rglob("*.meta"):
        try:
            if meta_path.is_symlink() or not meta_path.is_file():
                continue
            relative_parts = meta_path.relative_to(assets_root).parts
            if any(part in {".git", ".vs", "Library", "Temp", "obj", "bin"} for part in relative_parts):
                continue
            text = _read_text(meta_path)
        except (OSError, UnicodeError, ValueError):
            malformed.append(meta_path.relative_to(root).as_posix())
            continue

        guids = re.findall(r"(?m)^\s*guid:\s*([0-9a-fA-F]+)\s*$", text)
        relative = meta_path.relative_to(root).as_posix()
        if len(guids) != 1 or not re.fullmatch(r"[0-9a-fA-F]{32}", guids[0] if guids else ""):
            malformed.append(relative)
            continue
        guid_paths.setdefault(guids[0].lower(), []).append(relative)

    duplicates = {guid: paths for guid, paths in guid_paths.items() if len(paths) > 1}

    if missing:
        sample = ", ".join(missing[:5])
        suffix = " ..." if len(missing) > 5 else ""
        findings.append(_finding(
            "asset_meta_missing", "WARNING",
            f"{len(missing)} Assets item(s) are missing matching .meta files: {sample}{suffix}",
            "Open the project in Unity to regenerate missing metadata, then commit the new .meta files. Do not delete existing .meta files: their GUIDs preserve asset references.",
        ))
    else:
        findings.append(_finding(
            "asset_meta_missing", "OK", "Every inspected item under Assets/ has a matching .meta file."
        ))

    if malformed:
        sample = ", ".join(malformed[:5])
        suffix = " ..." if len(malformed) > 5 else ""
        findings.append(_finding(
            "asset_meta_format", "WARNING",
            f"{len(malformed)} .meta file(s) could not be read or do not contain exactly one valid 32-character GUID: {sample}{suffix}",
            "Restore affected .meta files from version control or let Unity regenerate them only after backing up the project. Check for merge-conflict markers and malformed GUID lines.",
        ))
    else:
        findings.append(_finding(
            "asset_meta_format", "OK", f"All {len(guid_paths)} inspected .meta GUID(s) have valid format."
        ))

    if duplicates:
        examples = []
        for guid, paths in list(sorted(duplicates.items()))[:3]:
            examples.append(f"{guid}: {' and '.join(paths[:3])}")
        findings.append(_finding(
            "asset_meta_duplicate_guid", "ERROR",
            f"Found {len(duplicates)} duplicate asset GUID(s): " + "; ".join(examples),
            "Restore unique .meta GUIDs from version control. Do not manually change GUIDs unless you also understand and repair every serialized reference to the affected assets.",
        ))
    else:
        findings.append(_finding(
            "asset_meta_duplicate_guid", "OK", "No duplicate asset GUIDs were found under Assets/."
        ))


def _check_assembly_definitions(root: Path, findings: list[dict[str, str]]) -> None:
    """Validate the JSON structure of .asmdef and .asmref assets."""
    scan_roots = [root / "Assets", root / "Packages"]
    asmdef_paths: list[Path] = []
    asmref_paths: list[Path] = []
    for scan_root in scan_roots:
        if not scan_root.is_dir():
            continue
        try:
            asmdef_paths.extend(p for p in scan_root.rglob("*.asmdef") if p.is_file() and not p.is_symlink())
            asmref_paths.extend(p for p in scan_root.rglob("*.asmref") if p.is_file() and not p.is_symlink())
        except OSError:
            continue

    invalid: list[str] = []
    names: dict[str, list[str]] = {}
    expected_array_fields = (
        "references", "includePlatforms", "excludePlatforms", "precompiledReferences",
        "defineConstraints", "optionalUnityReferences",
    )
    for path in asmdef_paths:
        relative = path.relative_to(root).as_posix()
        try:
            data = json.loads(_read_text(path))
        except (OSError, UnicodeError, json.JSONDecodeError):
            invalid.append(f"{relative} (invalid JSON or unreadable)")
            continue
        if not isinstance(data, dict):
            invalid.append(f"{relative} (top-level value must be an object)")
            continue
        assembly_name = data.get("name")
        if not isinstance(assembly_name, str) or not assembly_name.strip():
            invalid.append(f"{relative} (missing non-empty name)")
        else:
            names.setdefault(assembly_name.strip(), []).append(relative)
        bad_fields = [
            field for field in expected_array_fields
            if field in data and (
                not isinstance(data[field], list)
                or not all(isinstance(value, str) for value in data[field])
            )
        ]
        if bad_fields:
            invalid.append(f"{relative} (invalid array field(s): {', '.join(bad_fields)})")
        if "autoReferenced" in data and not isinstance(data["autoReferenced"], bool):
            invalid.append(f"{relative} (autoReferenced must be true or false)")
        if "allowUnsafeCode" in data and not isinstance(data["allowUnsafeCode"], bool):
            invalid.append(f"{relative} (allowUnsafeCode must be true or false)")
        if "rootNamespace" in data and not isinstance(data["rootNamespace"], str):
            invalid.append(f"{relative} (rootNamespace must be a string)")

    duplicate_names = {name: paths for name, paths in names.items() if len(paths) > 1}
    if invalid:
        findings.append(_finding(
            "assembly_definition_format", "ERROR",
            f"{len(invalid)} assembly definition file(s) have invalid structure: " + "; ".join(invalid[:5]),
            "Open each .asmdef as JSON and correct the name and field types. Unity's Assembly Definition Inspector can also rewrite valid settings.",
        ))
    else:
        findings.append(_finding(
            "assembly_definition_format", "OK",
            f"All {len(asmdef_paths)} .asmdef file(s) have valid JSON and basic field types."
        ))

    if duplicate_names:
        details = "; ".join(
            f"{name}: {', '.join(paths[:3])}" for name, paths in list(sorted(duplicate_names.items()))[:3]
        )
        findings.append(_finding(
            "assembly_definition_duplicate_name", "WARNING",
            "Assembly definition names are duplicated: " + details,
            "Give each assembly definition a unique name, unless the duplicate is intentional and isolated by platform or package layout.",
        ))
    elif asmdef_paths:
        findings.append(_finding(
            "assembly_definition_duplicate_name", "OK", "No duplicate .asmdef names were found."
        ))

    invalid_refs: list[str] = []
    for path in asmref_paths:
        relative = path.relative_to(root).as_posix()
        try:
            data = json.loads(_read_text(path))
        except (OSError, UnicodeError, json.JSONDecodeError):
            invalid_refs.append(f"{relative} (invalid JSON or unreadable)")
            continue
        if not isinstance(data, dict) or not isinstance(data.get("reference"), str) or not data["reference"].strip():
            invalid_refs.append(f"{relative} (missing non-empty reference string)")
    if invalid_refs:
        findings.append(_finding(
            "assembly_reference_format", "ERROR",
            f"{len(invalid_refs)} assembly reference file(s) are malformed: " + "; ".join(invalid_refs[:5]),
            'Each .asmref file should be a JSON object with a non-empty "reference" string. Recreate it using Unity if unsure.',
        ))
    elif asmref_paths:
        findings.append(_finding(
            "assembly_reference_format", "OK",
            f"All {len(asmref_paths)} .asmref file(s) contain a reference string."
        ))


def _check_missing_script_markers(root: Path, findings: list[dict[str, str]]) -> None:
    """Look for Unity YAML MonoBehaviour components with a null m_Script reference."""
    assets_root = root / "Assets"
    if not assets_root.is_dir():
        findings.append(_finding(
            "missing_script_references", "INFO",
            "Missing-script marker checks were skipped because Assets/ is missing."
        ))
        return

    scanned = 0
    matches: list[tuple[str, int]] = []
    extensions = {".unity", ".prefab", ".asset"}
    marker = re.compile(r"(?m)^\s*m_Script:\s*\{[^}\n]*fileID:\s*0(?:\s*,|\s*})")
    for path in assets_root.rglob("*"):
        try:
            if not path.is_file() or path.is_symlink() or path.suffix.lower() not in extensions:
                continue
            if any(part in {".git", ".vs", "Library", "Temp", "obj", "bin"} for part in path.relative_to(assets_root).parts):
                continue
            content = _read_text(path)
        except (OSError, UnicodeError, ValueError):
            continue
        scanned += 1
        count = len(marker.findall(content))
        if count:
            matches.append((path.relative_to(root).as_posix(), count))

    total = sum(count for _, count in matches)
    if matches:
        detail = ", ".join(f"{name} ({count})" for name, count in matches[:5])
        suffix = " ..." if len(matches) > 5 else ""
        findings.append(_finding(
            "missing_script_references", "WARNING",
            f"Found {total} null m_Script reference(s) in text-based Unity assets: {detail}{suffix}",
            "Open the listed scenes, prefabs, or assets in Unity and inspect components shown as Missing (Mono Script). Reattach the correct script or remove the missing component.",
        ))
    else:
        findings.append(_finding(
            "missing_script_references", "OK",
            f"No null m_Script references were found in {scanned} inspected scene/prefab/asset file(s)."
        ))

def inspect_project(project_path: str | Path) -> dict[str, Any]:
    """Inspect a directory and return structured findings without modifying it."""
    root = Path(project_path).expanduser().resolve()
    findings: list[dict[str, str]] = []

    if not root.exists():
        findings.append(_finding(
            "project_path", "ERROR", "Path does not exist.",
            "Check the folder path and run the command again.",
        ))
        return _report(root, False, findings)
    if not root.is_dir():
        findings.append(_finding(
            "project_path", "ERROR", "Path is not a directory.",
            "Pass the path to the Unity project folder, not to a file.",
        ))
        return _report(root, False, findings)

    for folder in ("Assets", "Packages", "ProjectSettings"):
        if (root / folder).is_dir():
            findings.append(_finding(folder, "OK", f"{folder}/ exists."))
        else:
            findings.append(_finding(
                folder, "WARNING", f"{folder}/ folder was not found.",
                f"Confirm this is the Unity project root; restore or create the {folder}/ folder if it is missing.",
            ))

    manifest_dependencies = _check_manifest(root, findings)
    _check_lockfile(root, findings, manifest_dependencies)
    _check_version(root, findings)
    _check_build_scenes(root, findings)
    _check_asset_meta(root, findings)
    _check_assembly_definitions(root, findings)
    _check_missing_script_markers(root, findings)
    return _report(root, True, findings)


def _report(root: Path, is_directory: bool, findings: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "project": str(root),
        "is_directory": is_directory,
        "findings": findings,
        "summary": {
            "passed": sum(item["status"] == "OK" for item in findings),
            "warnings": sum(item["status"] == "WARNING" for item in findings),
            "errors": sum(item["status"] == "ERROR" for item in findings),
            "info": sum(item["status"] == "INFO" for item in findings),
        },
    }
