"""Testy repozytorium notatek na tymczasowej bazie SQLite."""

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from notebook.repository import NoteRepository


class NoteRepositoryTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_notes.db"
        self.repo = NoteRepository(self.db_path)
        self.repo.initialize()

    def tearDown(self):
        self.temp_dir.cleanup()

    # --- inicjalizacja ---

    def test_initialize_creates_database_file(self):
        self.assertTrue(self.db_path.exists())

    def test_initialize_twice_keeps_data(self):
        self.repo.add("Tytul", "Tresc")
        self.repo.initialize()
        self.assertEqual(len(self.repo.list_all()), 1)

    # --- CRUD ---

    def test_add_and_get(self):
        note_id = self.repo.add("  Zakupy  ", "mleko, chleb")
        note = self.repo.get(note_id)
        self.assertEqual(note.title, "Zakupy")  # tytul jest przycinany
        self.assertEqual(note.content, "mleko, chleb")
        self.assertEqual(note.created_at, note.updated_at)

    def test_get_missing_note_returns_none(self):
        self.assertIsNone(self.repo.get(999))

    def test_list_all_newest_first(self):
        first = self.repo.add("Pierwsza", "a")
        second = self.repo.add("Druga", "b")
        ids = [note.id for note in self.repo.list_all()]
        self.assertEqual(ids, [second, first])

    def test_update_changes_text_and_modification_date(self):
        with patch("notebook.repository.now", return_value="2030-01-01 10:00:00"):
            note_id = self.repo.add("Stary", "stara tresc")
        with patch("notebook.repository.now", return_value="2030-01-02 12:30:00"):
            changed = self.repo.update(note_id, "Nowy", "nowa tresc")

        note = self.repo.get(note_id)
        self.assertTrue(changed)
        self.assertEqual(note.title, "Nowy")
        self.assertEqual(note.content, "nowa tresc")
        self.assertEqual(note.created_at, "2030-01-01 10:00:00")
        self.assertEqual(note.updated_at, "2030-01-02 12:30:00")

    def test_update_missing_note_returns_false(self):
        self.assertFalse(self.repo.update(999, "Tytul", "Tresc"))

    def test_delete(self):
        note_id = self.repo.add("Do usuniecia", "tresc")
        self.assertTrue(self.repo.delete(note_id))
        self.assertIsNone(self.repo.get(note_id))

    def test_delete_missing_note_returns_false(self):
        self.assertFalse(self.repo.delete(999))

    # --- walidacja i ograniczenia ---

    def test_empty_title_or_content_is_rejected(self):
        with self.assertRaises(ValueError):
            self.repo.add("   ", "tresc")
        with self.assertRaises(ValueError):
            self.repo.add("Tytul", "   ")
        self.assertEqual(self.repo.list_all(), [])

    def test_update_with_empty_title_is_rejected(self):
        note_id = self.repo.add("Tytul", "Tresc")
        with self.assertRaises(ValueError):
            self.repo.update(note_id, "", "Tresc")
        self.assertEqual(self.repo.get(note_id).title, "Tytul")

    def test_database_check_constraint_blocks_empty_title(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with self.repo.connect() as connection:
                connection.execute(
                    "INSERT INTO notes(title, content, created_at, updated_at) "
                    "VALUES ('  ', 'x', 'a', 'a')"
                )

    # --- transakcje ---

    def test_error_inside_transaction_rolls_back(self):
        with self.assertRaises(RuntimeError):
            with self.repo.connect() as connection:
                connection.execute(
                    "INSERT INTO notes(title, content, created_at, updated_at) "
                    "VALUES ('A', 'B', 'x', 'x')"
                )
                raise RuntimeError("blad w srodku transakcji")
        self.assertEqual(self.repo.list_all(), [])

    # --- apostrof, polskie znaki, wstrzykniecie SQL ---

    def test_apostrophe_and_polish_characters(self):
        text = "Zażółć gęślą jaźń, O'Brien"
        note_id = self.repo.add("Żółw d'Artagnan", text)
        note = self.repo.get(note_id)
        self.assertEqual(note.title, "Żółw d'Artagnan")
        self.assertEqual(note.content, text)

    def test_search_polish_characters_ignores_case(self):
        self.repo.add("Test", "Zażółć gęślą jaźń")
        self.assertEqual(len(self.repo.search("ŻÓŁĆ")), 1)
        self.assertEqual(len(self.repo.search("gęślą")), 1)

    def test_search_with_apostrophe(self):
        self.repo.add("Imiona", "O'Brien i d'Artagnan")
        self.assertEqual(len(self.repo.search("O'Brien")), 1)

    def test_search_in_title_and_content(self):
        self.repo.add("Python", "jezyk programowania")
        self.repo.add("Zakupy", "kupic mleko")
        self.assertEqual([n.title for n in self.repo.search("python")], ["Python"])
        self.assertEqual([n.title for n in self.repo.search("mleko")], ["Zakupy"])
        self.assertEqual(self.repo.search("nic takiego"), [])

    def test_search_empty_phrase_returns_everything(self):
        self.repo.add("A", "a")
        self.repo.add("B", "b")
        self.assertEqual(len(self.repo.search("  ")), 2)

    def test_search_percent_is_plain_text(self):
        self.repo.add("Rabat", "zniżka 50% na wszystko")
        self.repo.add("Inna", "bez znaku procent")
        self.assertEqual([n.title for n in self.repo.search("50%")], ["Rabat"])

    def test_sql_injection_text_is_stored_as_text(self):
        evil = "x'); DROP TABLE notes; --"
        self.repo.add(evil, evil)
        self.assertEqual(self.repo.search("drop table")[0].title, evil)
        self.assertEqual(len(self.repo.list_all()), 1)

    # --- trwalosc ---

    def test_data_survives_application_restart(self):
        note_id = self.repo.add("Trwala", "notatka po restarcie")

        new_repo = NoteRepository(self.db_path)  # "nowe uruchomienie"
        new_repo.initialize()
        note = new_repo.get(note_id)
        self.assertEqual(note.title, "Trwala")
        self.assertEqual(note.content, "notatka po restarcie")


if __name__ == "__main__":
    unittest.main()
