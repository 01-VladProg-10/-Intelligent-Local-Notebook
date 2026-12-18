"""Okno aplikacji (Tkinter). Caly SQL jest w NoteRepository, tu tylko interfejs."""

import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Optional

from notebook.repository import NoteRepository


class NotebookApp:
    def __init__(self, root: tk.Tk, repo: NoteRepository):
        self.root = root
        self.repo = repo
        self.selected_id: Optional[int] = None  # None = nowa, jeszcze niezapisana notatka

        self.search_var = tk.StringVar()
        self.title_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Gotowy.")

        root.title("Inteligentny notatnik lokalny")
        root.geometry("900x560")
        root.minsize(700, 420)

        self._build_widgets()
        self.search_var.trace_add("write", lambda *_: self.refresh_list())
        self.refresh_list()

    # ------------------------------------------------------------------
    # budowa okna
    # ------------------------------------------------------------------

    def _build_widgets(self) -> None:
        status = ttk.Label(self.root, textvariable=self.status_var, relief="sunken", anchor="w")
        status.pack(side="bottom", fill="x")

        self._build_left_panel()
        self._build_right_panel()

    def _build_left_panel(self) -> None:
        left = ttk.Frame(self.root, padding=8)
        left.pack(side="left", fill="y")

        ttk.Label(left, text="Szukaj (tytuł lub treść):").pack(anchor="w")
        ttk.Entry(left, textvariable=self.search_var, width=36).pack(fill="x", pady=(0, 6))

        self.tree = ttk.Treeview(
            left, columns=("title", "updated"), show="headings", selectmode="browse", height=18
        )
        self.tree.heading("title", text="Tytuł")
        self.tree.heading("updated", text="Zmieniono")
        self.tree.column("title", width=170)
        self.tree.column("updated", width=130)
        self.tree.pack(fill="y", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

    def _build_right_panel(self) -> None:
        right = ttk.Frame(self.root, padding=8)
        right.pack(side="left", fill="both", expand=True)

        ttk.Label(right, text="Tytuł:").pack(anchor="w")
        self.title_entry = ttk.Entry(right, textvariable=self.title_var)
        self.title_entry.pack(fill="x", pady=(0, 6))

        ttk.Label(right, text="Treść:").pack(anchor="w")
        text_frame = ttk.Frame(right)
        text_frame.pack(fill="both", expand=True)
        scrollbar = ttk.Scrollbar(text_frame)
        scrollbar.pack(side="right", fill="y")
        self.content_text = tk.Text(text_frame, wrap="word", yscrollcommand=scrollbar.set, undo=True)
        self.content_text.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.content_text.yview)

        buttons = ttk.Frame(right)
        buttons.pack(fill="x", pady=(8, 0))
        ttk.Button(buttons, text="Nowa notatka", command=self.new_note).pack(side="left")
        ttk.Button(buttons, text="Zapisz", command=self.save_note).pack(side="left", padx=6)
        ttk.Button(buttons, text="Anuluj zmiany", command=self.cancel_edit).pack(side="left")
        ttk.Button(buttons, text="Usuń", command=self.delete_note).pack(side="right")

    # ------------------------------------------------------------------
    # lista notatek
    # ------------------------------------------------------------------

    def refresh_list(self) -> None:
        """Wczytuje liste z bazy (z uwzglednieniem wyszukiwania)."""
        try:
            notes = self.repo.search(self.search_var.get())
        except sqlite3.Error as error:
            self._show_db_error(error)
            return

        self.tree.delete(*self.tree.get_children())
        for note in notes:
            self.tree.insert("", "end", iid=str(note.id), values=(note.title, note.updated_at))

        if self.selected_id is not None and self.tree.exists(str(self.selected_id)):
            self.tree.selection_set(str(self.selected_id))
        self.status_var.set(f"Liczba notatek: {len(notes)}")

    def on_select(self, _event=None) -> None:
        selection = self.tree.selection()
        if not selection:
            return
        note_id = int(selection[0])
        if note_id != self.selected_id:
            self._load_note(note_id)

    def _load_note(self, note_id: int) -> None:
        try:
            note = self.repo.get(note_id)
        except sqlite3.Error as error:
            self._show_db_error(error)
            return

        if note is None:
            self.status_var.set("Ta notatka już nie istnieje.")
            self.new_note()
            self.refresh_list()
            return

        self.selected_id = note.id
        self._set_form(note.title, note.content)
        self.status_var.set(f"Notatka z {note.created_at}, ostatnia zmiana: {note.updated_at}")

    # ------------------------------------------------------------------
    # formularz
    # ------------------------------------------------------------------

    def _set_form(self, title: str, content: str) -> None:
        self.title_var.set(title)
        self.content_text.delete("1.0", "end")
        self.content_text.insert("1.0", content)
        self.content_text.edit_reset()

    def new_note(self) -> None:
        self.selected_id = None
        self.tree.selection_remove(self.tree.selection())
        self._set_form("", "")
        self.title_entry.focus_set()

    def cancel_edit(self) -> None:
        """Odrzuca zmiany w formularzu i wraca do zapisanej wersji."""
        if self.selected_id is None:
            self._set_form("", "")
        else:
            self._load_note(self.selected_id)
        self.status_var.set("Zmiany anulowane.")

    def save_note(self) -> None:
        title = self.title_var.get()
        content = self.content_text.get("1.0", "end-1c")

        if not title.strip():
            messagebox.showwarning("Brak tytułu", "Tytuł notatki nie może być pusty.")
            self.title_entry.focus_set()
            return
        if not content.strip():
            messagebox.showwarning("Brak treści", "Treść notatki nie może być pusta.")
            self.content_text.focus_set()
            return

        try:
            if self.selected_id is None:
                self.selected_id = self.repo.add(title, content)
                message = "Dodano notatkę."
            elif self.repo.update(self.selected_id, title, content):
                message = "Zapisano zmiany."
            else:
                messagebox.showwarning("Błąd", "Edytowana notatka została wcześniej usunięta.")
                self.selected_id = None
                self.refresh_list()
                return
        except sqlite3.Error as error:
            self._show_db_error(error)
            return

        self.refresh_list()
        self.status_var.set(message)

    def delete_note(self) -> None:
        if self.selected_id is None:
            messagebox.showinfo("Usuwanie", "Najpierw wybierz notatkę z listy.")
            return

        title = self.title_var.get()
        if not messagebox.askyesno("Usuwanie", f"Czy na pewno usunąć notatkę „{title}”?"):
            return

        try:
            self.repo.delete(self.selected_id)
        except sqlite3.Error as error:
            self._show_db_error(error)
            return

        self.new_note()
        self.refresh_list()
        self.status_var.set("Notatka usunięta.")

    # ------------------------------------------------------------------

    def _show_db_error(self, error: Exception) -> None:
        messagebox.showerror("Błąd bazy danych", f"Operacja na bazie nie powiodła się:\n{error}")
        self.status_var.set("Błąd bazy danych.")
