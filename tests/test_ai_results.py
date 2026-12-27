"""Testy tabeli ai_results i migracji schematu."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from notebook.repository import SCHEMA_VERSION, NoteRepository


class AiResultsTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "ai_test.db"
        self.repo = NoteRepository(self.db_path)
        self.repo.initialize()
        self.note_id = self.repo.add("Notatka", "Dluga tresc notatki")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_save_and_get_result(self):
        self.repo.save_ai_result(self.note_id, "summary", "Krotkie streszczenie", "llama3.2:3b")
        result = self.repo.get_ai_result(self.note_id, "summary")

        self.assertEqual(result.content, "Krotkie streszczenie")
        self.assertEqual(result.model, "llama3.2:3b")
        self.assertTrue(result.created_at)

    def test_get_missing_result_returns_none(self):
        self.assertIsNone(self.repo.get_ai_result(self.note_id, "tags"))

    def test_new_result_replaces_old_one(self):
        self.repo.save_ai_result(self.note_id, "tags", "a, b", "model-1")
        self.repo.save_ai_result(self.note_id, "tags", "c, d", "model-2")

        result = self.repo.get_ai_result(self.note_id, "tags")
        self.assertEqual(result.content, "c, d")
        self.assertEqual(result.model, "model-2")

    def test_summary_and_tags_are_stored_separately(self):
        self.repo.save_ai_result(self.note_id, "summary", "streszczenie", "m")
        self.repo.save_ai_result(self.note_id, "tags", "tag1, tag2", "m")

        self.assertEqual(self.repo.get_ai_result(self.note_id, "summary").content, "streszczenie")
        self.assertEqual(self.repo.get_ai_result(self.note_id, "tags").content, "tag1, tag2")

    def test_note_text_is_not_changed_by_ai_result(self):
        self.repo.save_ai_result(self.note_id, "summary", "streszczenie", "m")
        note = self.repo.get(self.note_id)
        self.assertEqual(note.content, "Dluga tresc notatki")

    def test_deleting_note_deletes_its_results(self):
        self.repo.save_ai_result(self.note_id, "summary", "streszczenie", "m")
        self.repo.delete(self.note_id)
        self.assertIsNone(self.repo.get_ai_result(self.note_id, "summary"))

    def test_delete_result_keeps_note(self):
        self.repo.save_ai_result(self.note_id, "summary", "streszczenie", "m")
        self.assertTrue(self.repo.delete_ai_result(self.note_id, "summary"))
        self.assertIsNotNone(self.repo.get(self.note_id))

    def test_result_for_missing_note_is_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.repo.save_ai_result(999, "summary", "tekst", "m")

    def test_invalid_kind_or_empty_content_is_rejected(self):
        with self.assertRaises(ValueError):
            self.repo.save_ai_result(self.note_id, "poem", "tekst", "m")
        with self.assertRaises(ValueError):
            self.repo.save_ai_result(self.note_id, "summary", "   ", "m")

    def test_result_survives_restart(self):
        self.repo.save_ai_result(self.note_id, "summary", "streszczenie", "m")

        new_repo = NoteRepository(self.db_path)
        new_repo.initialize()
        self.assertEqual(new_repo.get_ai_result(self.note_id, "summary").content, "streszczenie")

    def test_polish_characters_and_apostrophe_in_result(self):
        text = "Zażółć gęślą jaźń, O'Brien"
        self.repo.save_ai_result(self.note_id, "summary", text, "m")
        self.assertEqual(self.repo.get_ai_result(self.note_id, "summary").content, text)


class MigrationTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "old.db"

    def tearDown(self):
        self.temp_dir.cleanup()

    def get_user_version(self) -> int:
        connection = sqlite3.connect(self.db_path)
        try:
            return connection.execute("PRAGMA user_version").fetchone()[0]
        finally:
            connection.close()

    def test_new_database_gets_latest_version(self):
        NoteRepository(self.db_path).initialize()
        self.assertEqual(self.get_user_version(), SCHEMA_VERSION)

    def test_old_database_is_migrated_and_keeps_notes(self):
        # Baza z poprzedniej wersji aplikacji: tylko tabela notes, bez wersji.
        connection = sqlite3.connect(self.db_path)
        connection.execute(
            "CREATE TABLE notes (id INTEGER PRIMARY KEY, "
            "title TEXT NOT NULL CHECK(length(trim(title)) > 0), "
            "content TEXT NOT NULL CHECK(length(trim(content)) > 0), "
            "created_at TEXT NOT NULL, updated_at TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO notes(title, content, created_at, updated_at) "
            "VALUES ('Stara', 'stara tresc', '2026-01-01 10:00:00', '2026-01-01 10:00:00')"
        )
        connection.commit()
        connection.close()

        repo = NoteRepository(self.db_path)
        repo.initialize()

        self.assertEqual(self.get_user_version(), SCHEMA_VERSION)
        note = repo.list_all()[0]
        self.assertEqual(note.title, "Stara")
        repo.save_ai_result(note.id, "summary", "streszczenie", "m")
        self.assertIsNotNone(repo.get_ai_result(note.id, "summary"))

    def test_initialize_twice_is_safe(self):
        repo = NoteRepository(self.db_path)
        repo.initialize()
        repo.initialize()
        self.assertEqual(self.get_user_version(), SCHEMA_VERSION)


if __name__ == "__main__":
    unittest.main()
