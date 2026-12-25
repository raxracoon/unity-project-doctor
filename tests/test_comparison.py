import unittest

from unity_project_doctor.comparison import compare_reports


class CompareReportsTests(unittest.TestCase):
    def report(self, findings):
        return {"findings": findings}

    def finding(self, check, message, status="OK", suggestion=""):
        return {"check": check, "message": message, "status": status, "suggestion": suggestion}

    def test_detects_new_and_resolved_findings(self):
        previous = self.report([self.finding("Assets", "Assets exists")])
        current = self.report([self.finding("manifest", "Invalid JSON", "ERROR")])
        result = compare_reports(previous, current)
        self.assertEqual(result["summary"]["introduced"], 1)
        self.assertEqual(result["summary"]["resolved"], 1)
        self.assertEqual(result["introduced"][0]["finding"]["check"], "manifest")
        self.assertEqual(result["resolved"][0]["finding"]["check"], "Assets")

    def test_detects_severity_change(self):
        previous = self.report([self.finding("package", "bad package", "WARNING")])
        current = self.report([self.finding("package", "bad package", "ERROR")])
        result = compare_reports(previous, current)
        self.assertEqual(result["summary"]["status_changed"], 1)
        self.assertEqual(result["status_changed"][0]["from"], "WARNING")
        self.assertEqual(result["status_changed"][0]["to"], "ERROR")

    def test_detects_unchanged_findings(self):
        item = self.finding("Assets", "Assets exists", "OK")
        result = compare_reports(self.report([item]), self.report([item]))
        self.assertEqual(result["summary"]["unchanged"], 1)

    def test_identical_reports_have_no_changes(self):
        report = self.report([self.finding("Assets", "Assets exists")])
        result = compare_reports(report, report)
        self.assertEqual(result["summary"]["introduced"], 0)
        self.assertEqual(result["summary"]["resolved"], 0)
        self.assertEqual(result["summary"]["status_changed"], 0)

    def test_duplicate_findings_are_counted(self):
        item = self.finding("meta", "Missing metadata", "WARNING")
        previous = self.report([item])
        current = self.report([item, item])
        result = compare_reports(previous, current)
        self.assertEqual(result["summary"]["introduced"], 1)
        self.assertEqual(result["summary"]["unchanged"], 1)

    def test_rejects_invalid_findings_shape(self):
        with self.assertRaises(ValueError):
            compare_reports({"findings": None}, {"findings": []})


if __name__ == "__main__":
    unittest.main()
