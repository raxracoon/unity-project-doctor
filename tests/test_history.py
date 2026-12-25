import json
import tempfile
import unittest
from pathlib import Path

from unity_project_doctor.history import HistoryStorageError, ScanHistoryStore


class ScanHistoryStoreTests(unittest.TestCase):
    def sample_report(self, project="C:/Unity/Game", errors=0):
        return {
            "project": project,
            "is_directory": True,
            "findings": [{"check": "Assets", "status": "OK", "message": "Assets exists."}],
            "summary": {"passed": 1, "warnings": 0, "errors": errors, "info": 0},
        }

    def test_add_and_load_report(self):
        with tempfile.TemporaryDirectory() as temp:
            store = ScanHistoryStore(Path(temp) / "history.json")
            entry = store.add_report(self.sample_report())
            entries = store.list_entries()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["id"], entry["id"])
        self.assertEqual(entries[0]["report"]["project"], "C:/Unity/Game")
        self.assertTrue(entries[0]["scanned_at"])

    def test_history_is_bounded_and_newest_first(self):
        with tempfile.TemporaryDirectory() as temp:
            store = ScanHistoryStore(Path(temp) / "history.json", limit=2)
            store.add_report(self.sample_report("first"))
            store.add_report(self.sample_report("second"))
            store.add_report(self.sample_report("third"))
            entries = store.list_entries()
        self.assertEqual([item["project"] for item in entries], ["third", "second"])

    def test_delete_entry(self):
        with tempfile.TemporaryDirectory() as temp:
            store = ScanHistoryStore(Path(temp) / "history.json")
            entry = store.add_report(self.sample_report())
            self.assertTrue(store.delete_entry(entry["id"]))
            self.assertFalse(store.delete_entry(entry["id"]))
            self.assertEqual(store.list_entries(), [])

    def test_clear_history(self):
        with tempfile.TemporaryDirectory() as temp:
            store = ScanHistoryStore(Path(temp) / "history.json")
            store.add_report(self.sample_report("one"))
            store.add_report(self.sample_report("two"))
            self.assertEqual(store.clear(), 2)
            self.assertEqual(store.list_entries(), [])

    def test_missing_history_is_empty(self):
        with tempfile.TemporaryDirectory() as temp:
            store = ScanHistoryStore(Path(temp) / "missing.json")
            self.assertEqual(store.list_entries(), [])

    def test_corrupt_history_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "history.json"
            path.write_text("{not json", encoding="utf-8")
            store = ScanHistoryStore(path)
            with self.assertRaises(HistoryStorageError):
                store.list_entries()

    def test_invalid_limit_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                ScanHistoryStore(Path(temp) / "history.json", limit=0)


if __name__ == "__main__":
    unittest.main()
