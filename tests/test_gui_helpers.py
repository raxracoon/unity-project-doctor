import unittest

from unity_project_doctor.gui_helpers import filter_findings, format_summary


class GuiHelperTests(unittest.TestCase):
    def test_format_summary_handles_all_counts(self):
        self.assertEqual(
            format_summary({"passed": 3, "warnings": 2, "errors": 1, "info": 4}),
            "3 checks passed   2 warnings   1 error   4 info items",
        )

    def test_format_summary_defaults_missing_counts_to_zero(self):
        self.assertEqual(
            format_summary({}),
            "0 checks passed   0 warnings   0 errors   0 info items",
        )

    def test_filter_all_returns_all_findings(self):
        items = [{"status": "OK"}, {"status": "WARNING"}, {"status": "ERROR"}]
        self.assertEqual(filter_findings(items, "ALL"), items)

    def test_filter_returns_only_selected_status(self):
        items = [{"status": "OK"}, {"status": "WARNING"}, {"status": "WARNING"}]
        self.assertEqual(filter_findings(items, "WARNING"), items[1:])


if __name__ == "__main__":
    unittest.main()
