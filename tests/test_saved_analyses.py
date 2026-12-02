"""
Unit tests for Task 2 (Saved Analyses persistence, isolation, 50-item cap, atomic corrupt recovery, guest block, PDF).
"""

import tempfile
import unittest
from pathlib import Path

from modules.saved_analyses import (
    MAX_ITEMS_PER_USER,
    build_saved_payload,
    save_analysis,
    list_analyses,
    get_analysis,
    rename_analysis,
    delete_analysis,
    generate_saved_analysis_pdf,
)


USER_A = {"authenticated": True, "is_guest": False, "auth_method": "email_password", "identifier": "alice@example.com"}
USER_B = {"authenticated": True, "is_guest": False, "auth_method": "email_password", "identifier": "bob@example.com"}
GUEST = {"authenticated": True, "is_guest": True, "auth_method": "guest", "display_name": "Guest Explorer"}


class TestSavedAnalyses(unittest.TestCase):

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "saved_analyses.json"

    def tearDown(self):
        self.tmp_dir.cleanup()

    def _sample_payload(self, title: str = "Galaxy S24 FE Snapshot", nss: float = 42.5):
        return build_saved_payload(
            title=title,
            source_type="csv_excel",
            source="reviews.xlsx",
            counts={"reviews": 20, "positive": 14, "negative": 5, "neutral": 1},
            nss=nss,
            aspects=[{"aspect": "Battery", "mentions": 8, "nss": 62.5}],
            quotes={
                "positive": ["q1", "q2", "q3", "q4_should_be_clipped"],
                "negative": ["bad1", "bad2"],
            },
        )

    def test_save_list_rename_delete_and_pdf(self):
        """Supports save, newest-first listing, search, open, rename, PDF export, and delete."""
        saved1 = save_analysis(USER_A, self._sample_payload("First Run"), db_path=self.db_path)
        saved2 = save_analysis(USER_A, self._sample_payload("Second Run"), db_path=self.db_path)

        items = list_analyses(USER_A, db_path=self.db_path)
        self.assertEqual([it["id"] for it in items], [saved2["id"], saved1["id"]])
        self.assertEqual(len(saved1["quotes"]["positive"]), 3)

        filtered = list_analyses(USER_A, search_query="first", db_path=self.db_path)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]["id"], saved1["id"])

        opened = get_analysis(USER_A, saved1["id"], db_path=self.db_path)
        self.assertIsNotNone(opened)

        self.assertTrue(rename_analysis(USER_A, saved1["id"], "Renamed Snapshot", db_path=self.db_path))
        self.assertEqual(get_analysis(USER_A, saved1["id"], db_path=self.db_path)["title"], "Renamed Snapshot")

        pdf_bytes = generate_saved_analysis_pdf(get_analysis(USER_A, saved1["id"], db_path=self.db_path))
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))

        self.assertTrue(delete_analysis(USER_A, saved1["id"], db_path=self.db_path))
        self.assertEqual([it["id"] for it in list_analyses(USER_A, db_path=self.db_path)], [saved2["id"]])

    def test_user_isolation(self):
        """User B cannot see, open, rename, or delete User A's saved items."""
        saved_a = save_analysis(USER_A, self._sample_payload("Alice Private"), db_path=self.db_path)
        self.assertEqual(list_analyses(USER_B, db_path=self.db_path), [])
        self.assertIsNone(get_analysis(USER_B, saved_a["id"], db_path=self.db_path))
        self.assertFalse(rename_analysis(USER_B, saved_a["id"], "Hijacked", db_path=self.db_path))
        self.assertFalse(delete_analysis(USER_B, saved_a["id"], db_path=self.db_path))
        self.assertEqual(get_analysis(USER_A, saved_a["id"], db_path=self.db_path)["title"], "Alice Private")

    def test_fifty_item_cap_per_user(self):
        """Saving more than 50 items retains the newest 50 items per user."""
        for i in range(MAX_ITEMS_PER_USER + 5):
            save_analysis(USER_A, self._sample_payload(f"Item {i:02d}"), db_path=self.db_path)
        items = list_analyses(USER_A, db_path=self.db_path)
        self.assertEqual(len(items), MAX_ITEMS_PER_USER)
        self.assertEqual(items[0]["title"], f"Item {MAX_ITEMS_PER_USER + 4:02d}")

    def test_corrupt_file_recovery_creates_backup(self):
        """Corrupt JSON is backed up and storage recovers cleanly to empty without crashing."""
        self.db_path.write_text("{broken json!!!", encoding="utf-8")
        items = list_analyses(USER_A, db_path=self.db_path)
        self.assertEqual(items, [])
        backups = list(self.db_path.parent.glob("saved_analyses.json.corrupt.*.bak"))
        self.assertEqual(len(backups), 1)
        saved = save_analysis(USER_A, self._sample_payload("After Recovery"), db_path=self.db_path)
        self.assertEqual(len(list_analyses(USER_A, db_path=self.db_path)), 1)
        self.assertEqual(list_analyses(USER_A, db_path=self.db_path)[0]["title"], saved["title"])

    def test_guest_cannot_save(self):
        """Guest users are blocked from saving and receive no saved list."""
        self.assertEqual(list_analyses(GUEST, db_path=self.db_path), [])
        with self.assertRaises(PermissionError):
            save_analysis(GUEST, self._sample_payload("Should Fail"), db_path=self.db_path)


if __name__ == "__main__":
    unittest.main()
