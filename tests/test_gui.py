"""Proste testy GUI: wywoluja metody okna, a okienka dialogowe sa podmienione."""

import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

from notebook.gui import NotebookApp
from notebook.repository import NoteRepository


class NotebookAppTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo = NoteRepository(Path(self.temp_dir.name) / "gui_test.db")
        self.repo.initialize()
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.temp_dir.cleanup()
            self.skipTest("Brak srodowiska graficznego dla Tkinter")
        self.root.withdraw()
        self.app = NotebookApp(self.root, self.repo)

    def tearDown(self):
        self.root.destroy()
        self.temp_dir.cleanup()

    def fill_form(self, title, content):
        self.app.title_var.set(title)
        self.app.content_text.delete("1.0", "end")
        self.app.content_text.insert("1.0", content)

    @patch("notebook.gui.messagebox")
    def test_empty_note_is_not_saved(self, messagebox):
        self.fill_form("   ", "tresc")
        self.app.save_note()
        self.fill_form("Tytul", "")
        self.app.save_note()

        self.assertEqual(messagebox.showwarning.call_count, 2)
        self.assertEqual(self.repo.list_all(), [])

    @patch("notebook.gui.messagebox")
    def test_add_note_refreshes_list(self, messagebox):
        self.fill_form("Zażółć", "O'Brien i gęślą jaźń")
        self.app.save_note()

        self.assertEqual(len(self.app.tree.get_children()), 1)
        self.assertEqual(self.repo.list_all()[0].content, "O'Brien i gęślą jaźń")

    @patch("notebook.gui.messagebox")
    def test_edit_note(self, messagebox):
        self.fill_form("Stary", "tresc")
        self.app.save_note()
        self.fill_form("Nowy", "nowa tresc")
        self.app.save_note()

        notes = self.repo.list_all()
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0].title, "Nowy")

    @patch("notebook.gui.messagebox")
    def test_delete_requires_confirmation(self, messagebox):
        self.fill_form("Tytul", "tresc")
        self.app.save_note()

        messagebox.askyesno.return_value = False
        self.app.delete_note()
        self.assertEqual(len(self.repo.list_all()), 1)

        messagebox.askyesno.return_value = True
        self.app.delete_note()
        self.assertEqual(self.repo.list_all(), [])
        self.assertEqual(len(self.app.tree.get_children()), 0)

    @patch("notebook.gui.messagebox")
    def test_search_filters_list(self, messagebox):
        self.repo.add("Python", "kod")
        self.repo.add("Zakupy", "mleko")
        self.app.refresh_list()

        self.app.search_var.set("mleko")
        self.assertEqual(len(self.app.tree.get_children()), 1)
        self.app.search_var.set("")
        self.assertEqual(len(self.app.tree.get_children()), 2)

    @patch("notebook.gui.messagebox")
    def test_cancel_restores_saved_text(self, messagebox):
        self.fill_form("Tytul", "tresc")
        self.app.save_note()
        self.fill_form("Zmieniony", "inna tresc")
        self.app.cancel_edit()

        self.assertEqual(self.app.title_var.get(), "Tytul")


if __name__ == "__main__":
    unittest.main()
