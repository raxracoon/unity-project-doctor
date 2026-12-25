import unittest

from unity_project_doctor.html_report import render_html_report


class HtmlReportTests(unittest.TestCase):
    def sample_report(self):
        return {
            "project": "C:/Games/A&B <test>",
            "is_directory": True,
            "summary": {"passed": 1, "warnings": 1, "errors": 0, "info": 2},
            "findings": [
                {"check": "Assets", "status": "OK", "message": "Assets exists."},
                {"check": "meta", "status": "WARNING", "message": "Missing <meta> file.",
                 "suggestion": "Inspect & restore the corresponding .meta file."},
            ],
        }

    def test_renders_standalone_html_with_summary_and_findings(self):
        html = render_html_report(self.sample_report(), generated_at="2026-12-25T10:00:00+05:30")
        self.assertIn("<!doctype html>", html.lower())
        self.assertIn("C:/Games/A&amp;B &lt;test&gt;", html)
        self.assertIn("Checks passed", html)
        self.assertIn("Missing &lt;meta&gt; file.", html)
        self.assertIn("Inspect &amp; restore", html)
        self.assertIn("2026-12-25T10:00:00+05:30", html)

    def test_handles_empty_report(self):
        html = render_html_report({"project": "empty", "summary": {}, "findings": []})
        self.assertIn("No findings were recorded", html)
        self.assertIn("0</div>", html)

    def test_unknown_status_is_safely_rendered(self):
        html = render_html_report({
            "summary": {},
            "findings": [{"status": "CUSTOM", "check": "x", "message": "safe"}],
        })
        self.assertIn("CUSTOM", html)
        self.assertIn('class="badge info"', html)


if __name__ == "__main__":
    unittest.main()
