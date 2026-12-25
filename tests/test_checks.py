import json
import tempfile
import unittest
from pathlib import Path

from unity_project_doctor.checks import inspect_project


class InspectProjectTests(unittest.TestCase):
    def test_reports_missing_path(self):
        with tempfile.TemporaryDirectory() as temp:
            missing = Path(temp) / "does-not-exist"
            report = inspect_project(missing)
        self.assertEqual(report["summary"]["errors"], 1)
        self.assertEqual(report["findings"][0]["status"], "ERROR")

    def test_recognizes_basic_project_and_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for folder in ("Assets", "Packages", "ProjectSettings"):
                (root / folder).mkdir()
            (root / "Packages" / "manifest.json").write_text(
                json.dumps({"dependencies": {"com.unity.test-framework": "1.1.0"}}),
                encoding="utf-8",
            )
            (root / "ProjectSettings" / "ProjectVersion.txt").write_text(
                "m_EditorVersion: 2022.3.20f1\n", encoding="utf-8"
            )
            report = inspect_project(root)

        self.assertEqual(report["summary"]["errors"], 0)
        self.assertEqual(report["summary"]["warnings"], 0)
        self.assertTrue(any("2022.3.20f1" in f["message"] for f in report["findings"]))

    def test_invalid_manifest_is_an_error(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Packages").mkdir()
            (root / "Packages" / "manifest.json").write_text("{not json", encoding="utf-8")
            report = inspect_project(root)
        self.assertEqual(report["summary"]["errors"], 1)


if __name__ == "__main__":
    unittest.main()
