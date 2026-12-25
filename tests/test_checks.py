import json
import tempfile
import unittest
from pathlib import Path

from unity_project_doctor.checks import inspect_project


class InspectProjectTests(unittest.TestCase):
    def make_project(self, root):
        for folder in ("Assets", "Packages", "ProjectSettings"):
            (root / folder).mkdir()
        (root / "Packages" / "manifest.json").write_text(
            json.dumps({"dependencies": {"com.unity.test-framework": "1.1.0"}}),
            encoding="utf-8",
        )
        (root / "ProjectSettings" / "ProjectVersion.txt").write_text(
            "m_EditorVersion: 6000.6.5f1\n", encoding="utf-8"
        )

    def test_reports_missing_path(self):
        with tempfile.TemporaryDirectory() as temp:
            report = inspect_project(Path(temp) / "does-not-exist")
        self.assertEqual(report["summary"]["errors"], 1)
        self.assertEqual(report["findings"][0]["status"], "ERROR")
        self.assertTrue(report["findings"][0]["suggestion"])

    def test_recognizes_basic_project_and_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_project(root)
            report = inspect_project(root)
        self.assertEqual(report["summary"]["errors"], 0)
        self.assertEqual(report["summary"]["warnings"], 0)
        self.assertTrue(any("6000.6.5f1" in f["message"] for f in report["findings"]))

    def test_invalid_manifest_is_an_error(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Packages").mkdir()
            (root / "Packages" / "manifest.json").write_text("{not json", encoding="utf-8")
            report = inspect_project(root)
        self.assertGreaterEqual(report["summary"]["errors"], 1)

    def test_manifest_rejects_empty_dependency_value(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_project(root)
            (root / "Packages" / "manifest.json").write_text(
                json.dumps({"dependencies": {"com.example.package": ""}}), encoding="utf-8"
            )
            report = inspect_project(root)
        self.assertTrue(any(f["check"] == "package_manifest" and f["status"] == "ERROR"
                            for f in report["findings"]))

    def test_validates_lockfile_and_direct_dependencies(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_project(root)
            (root / "Packages" / "packages-lock.json").write_text(
                json.dumps({"dependencies": {
                    "com.unity.test-framework": {"version": "1.1.0", "depth": 0, "source": "registry"}
                }}), encoding="utf-8"
            )
            report = inspect_project(root)
        self.assertTrue(any(f["check"] == "packages_lock" and f["status"] == "OK"
                            for f in report["findings"]))
        self.assertTrue(any(f["check"] == "locked_dependencies" and f["status"] == "OK"
                            for f in report["findings"]))

    def test_warns_when_enabled_build_scene_is_missing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_project(root)
            (root / "ProjectSettings" / "EditorBuildSettings.asset").write_text(
                "m_Scenes:\n- enabled: 1\n  path: Assets/Scenes/Main.unity\n  guid: abc\n",
                encoding="utf-8",
            )
            report = inspect_project(root)
        self.assertTrue(any(f["check"] == "build_scenes" and f["status"] == "WARNING"
                            for f in report["findings"]))

    def test_accepts_existing_enabled_build_scene(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_project(root)
            (root / "Assets" / "Main.unity").write_text("%YAML 1.1\n", encoding="utf-8")
            (root / "ProjectSettings" / "EditorBuildSettings.asset").write_text(
                "m_Scenes:\n- enabled: 1\n  path: Assets/Main.unity\n  guid: abc\n",
                encoding="utf-8",
            )
            report = inspect_project(root)
        self.assertTrue(any(f["check"] == "build_scenes" and f["status"] == "OK"
                            for f in report["findings"]))


    def test_warns_when_asset_has_no_meta_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_project(root)
            (root / "Assets" / "Player.cs").write_text("public class Player {}", encoding="utf-8")
            report = inspect_project(root)
        finding = next(f for f in report["findings"] if f["check"] == "asset_meta_missing")
        self.assertEqual(finding["status"], "WARNING")
        self.assertIn("Player.cs", finding["message"])

    def test_reports_duplicate_asset_guids(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_project(root)
            for filename in ("One.txt", "Two.txt"):
                (root / "Assets" / filename).write_text("sample", encoding="utf-8")
                (root / "Assets" / (filename + ".meta")).write_text(
                    "fileFormatVersion: 2\nguid: 0123456789abcdef0123456789abcdef\n", encoding="utf-8"
                )
            report = inspect_project(root)
        finding = next(f for f in report["findings"] if f["check"] == "asset_meta_duplicate_guid")
        self.assertEqual(finding["status"], "ERROR")

    def test_reports_malformed_meta_guid(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_project(root)
            (root / "Assets" / "Note.txt").write_text("note", encoding="utf-8")
            (root / "Assets" / "Note.txt.meta").write_text("guid: short\n", encoding="utf-8")
            report = inspect_project(root)
        finding = next(f for f in report["findings"] if f["check"] == "asset_meta_format")
        self.assertEqual(finding["status"], "WARNING")

    def test_validates_assembly_definition(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_project(root)
            (root / "Assets" / "Game.asmdef").write_text(
                json.dumps({"name": "Game", "references": [], "autoReferenced": True}),
                encoding="utf-8",
            )
            report = inspect_project(root)
        finding = next(f for f in report["findings"] if f["check"] == "assembly_definition_format")
        self.assertEqual(finding["status"], "OK")

    def test_rejects_invalid_assembly_definition(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_project(root)
            (root / "Assets" / "Bad.asmdef").write_text(
                json.dumps({"name": "", "references": "not-a-list"}), encoding="utf-8"
            )
            report = inspect_project(root)
        finding = next(f for f in report["findings"] if f["check"] == "assembly_definition_format")
        self.assertEqual(finding["status"], "ERROR")

    def test_warns_about_missing_script_marker_in_scene(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_project(root)
            scene = root / "Assets" / "Broken.unity"
            scene.write_text(
                "--- !u!114 &1\nMonoBehaviour:\n  m_Script: {fileID: 0}\n",
                encoding="utf-8",
            )
            report = inspect_project(root)
        finding = next(f for f in report["findings"] if f["check"] == "missing_script_references")
        self.assertEqual(finding["status"], "WARNING")
        self.assertIn("Broken.unity", finding["message"])

    def test_reports_ok_when_no_missing_script_markers(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_project(root)
            (root / "Assets" / "Main.unity").write_text(
                "--- !u!1 &1\nGameObject:\n  m_Name: Main\n", encoding="utf-8"
            )
            report = inspect_project(root)
        finding = next(f for f in report["findings"] if f["check"] == "missing_script_references")
        self.assertEqual(finding["status"], "OK")


if __name__ == "__main__":
    unittest.main()
