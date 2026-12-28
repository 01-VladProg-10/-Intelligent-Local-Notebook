"""Proste testy GUI: wywoluja metody okna, a okienka dialogowe sa podmienione."""

import tempfile
import threading
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

from notebook.gui import NotebookApp
from notebook.llm_service import ServerUnavailableError
from notebook.repository import NoteRepository


class FakeAssistant:
    """Atrapa uslugi LLM. Nie laczy sie z Ollama."""

    def __init__(self, summary="- punkt", tags=None, error=None, delay=0):
        self.model = "test-model"
        self.summary = summary
        self.tags = tags if tags is not None else ["python", "sqlite"]
        self.error = error
        self.delay = delay
        self.calls = 0

    def summarize(self, text):
        return self._run(self.summary)

    def generate_tags(self, text):
        return self._run(self.tags)

    def _run(self, value):
        self.calls += 1
        if self.delay:
            time.sleep(self.delay)
        if self.error is not None:
            raise self.error
        return value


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
        self.assistant = FakeAssistant()
        self.app = NotebookApp(self.root, self.repo, self.assistant)

    def tearDown(self):
        self.app.worker.stop()
        self.root.destroy()
        self.temp_dir.cleanup()

    def fill_form(self, title, content):
        self.app.title_var.set(title)
        self.app.content_text.delete("1.0", "end")
        self.app.content_text.insert("1.0", content)

    def wait_for_ai(self, timeout=2):
        deadline = time.time() + timeout
        while self.app.ai_busy and time.time() < deadline:
            self.root.update()
            time.sleep(0.02)
        self.assertFalse(self.app.ai_busy, "operacja AI nie zakonczyla sie w czasie")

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

    @patch("notebook.gui.messagebox")
    def test_ai_requires_saved_note(self, messagebox):
        self.fill_form("Nowa", "tresc")
        self.app.start_ai("summary")
        messagebox.showwarning.assert_called()
        self.assertEqual(self.assistant.calls, 0)

    @patch("notebook.gui.messagebox")
    def test_summary_is_shown_but_not_saved_automatically(self, messagebox):
        self.fill_form("Tytul", "dluga tresc notatki")
        self.app.save_note()
        self.app.start_ai("summary")
        self.wait_for_ai()

        self.assertIn("- punkt", self.app.ai_text.get("1.0", "end"))
        self.assertIn("automatycznie", self.app.ai_info_var.get().lower())
        self.assertIsNone(self.repo.get_ai_result(self.app.selected_id, "summary"))
        self.assertEqual(self.repo.get(self.app.selected_id).content, "dluga tresc notatki")

    @patch("notebook.gui.messagebox")
    def test_edited_summary_can_be_saved(self, messagebox):
        self.fill_form("Tytul", "tresc")
        self.app.save_note()
        self.app.start_ai("summary")
        self.wait_for_ai()

        self.app.ai_text.delete("1.0", "end")
        self.app.ai_text.insert("1.0", "poprawione streszczenie")
        self.app.save_ai_result()

        saved = self.repo.get_ai_result(self.app.selected_id, "summary")
        self.assertEqual(saved.content, "poprawione streszczenie")
        self.assertEqual(saved.model, "test-model")

    @patch("notebook.gui.messagebox")
    def test_invalid_tags_are_not_saved(self, messagebox):
        self.fill_form("Tytul", "tresc")
        self.app.save_note()
        self.app.start_ai("tags")
        self.wait_for_ai()

        self.app.ai_text.delete("1.0", "end")
        self.app.ai_text.insert("1.0", "To zdanie nie jest listą tagów!")
        self.app.save_ai_result()

        messagebox.showwarning.assert_called()
        self.assertIsNone(self.repo.get_ai_result(self.app.selected_id, "tags"))

    @patch("notebook.gui.messagebox")
    def test_valid_tags_can_be_saved(self, messagebox):
        self.fill_form("Tytul", "tresc")
        self.app.save_note()
        self.app.start_ai("tags")
        self.wait_for_ai()
        self.app.save_ai_result()

        saved = self.repo.get_ai_result(self.app.selected_id, "tags")
        self.assertEqual(saved.content, "python, sqlite")

    @patch("notebook.gui.messagebox")
    def test_ai_error_does_not_change_note(self, messagebox):
        self.assistant.error = ServerUnavailableError("Nie można połączyć się z Ollama.")
        self.fill_form("Tytul", "wazna tresc")
        self.app.save_note()
        self.app.start_ai("summary")
        self.wait_for_ai()

        messagebox.showerror.assert_called()
        self.assertEqual(self.repo.get(self.app.selected_id).content, "wazna tresc")
        self.assertEqual(str(self.app.summary_button.cget("state")), "normal")

    @patch("notebook.gui.messagebox")
    def test_second_ai_call_is_blocked(self, messagebox):
        started = threading.Event()
        release = threading.Event()

        def slow_summary(text):
            started.set()
            release.wait(2)
            return "- ok"

        self.assistant.summarize = slow_summary
        self.fill_form("Tytul", "tresc")
        self.app.save_note()
        self.app.start_ai("summary")
        self.assertTrue(started.wait(1))
        self.assertEqual(str(self.app.summary_button.cget("state")), "disabled")

        self.app.start_ai("tags")
        messagebox.showinfo.assert_called()

        release.set()
        self.wait_for_ai()
        self.assertEqual(str(self.app.summary_button.cget("state")), "normal")


if __name__ == "__main__":
    unittest.main()
