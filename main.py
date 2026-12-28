"""Uruchomienie aplikacji: py -3 main.py"""

import sqlite3
import tkinter as tk
from tkinter import messagebox

from notebook.config import load_config
from notebook.gui import NotebookApp
from notebook.llm_service import LocalNoteAssistant
from notebook.repository import NoteRepository


def main() -> None:
    config = load_config()
    repo = NoteRepository(config.db_path)

    root = tk.Tk()
    try:
        repo.initialize()
    except sqlite3.Error as error:
        messagebox.showerror("Błąd bazy danych", f"Nie można otworzyć bazy:\n{error}")
        root.destroy()
        return

    assistant = LocalNoteAssistant(
        model=config.model,
        host=config.ollama_host,
        timeout_seconds=config.timeout_seconds,
    )
    NotebookApp(root, repo, assistant)
    root.mainloop()


if __name__ == "__main__":
    main()
