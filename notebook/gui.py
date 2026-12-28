"""Okno aplikacji (Tkinter). Caly SQL jest w NoteRepository, a Ollama w LocalNoteAssistant."""

import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Optional

from notebook.llm_service import InvalidResponseError, LlmError, LocalNoteAssistant, parse_tags
from notebook.repository import NoteRepository
from notebook.worker import BackgroundWorker

AI_LABEL = {"summary": "streszczenie", "tags": "tagi"}


class NotebookApp:
    def __init__(self, root: tk.Tk, repo: NoteRepository, assistant: LocalNoteAssistant):
        self.root = root
        self.repo = repo
        self.assistant = assistant
        self.worker = BackgroundWorker(root)
        self.selected_id: Optional[int] = None  # None = nowa, jeszcze niezapisana notatka
        self.ai_note_id: Optional[int] = None  # notatka, dla ktorej widoczny jest wynik AI
        self.ai_kind = "summary"
        self.ai_busy = False
        # Wynik gotowy, gdy uzytkownik ogladal inna notatke: (id, rodzaj, tekst).
        self.pending_ai = None

        self.search_var = tk.StringVar()
        self.title_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Gotowy.")
        self.ai_info_var = tk.StringVar()

        root.title("Inteligentny notatnik lokalny")
        root.geometry("980x680")
        root.minsize(780, 560)
        root.protocol("WM_DELETE_WINDOW", self.on_close)

        self._build_widgets()
        self.search_var.trace_add("write", lambda *_: self.refresh_list())
        self._clear_ai_panel()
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

        ttk.Label(right, text="Treść (dane użytkownika):").pack(anchor="w")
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

        self._build_ai_panel(right)

    def _build_ai_panel(self, parent: ttk.Frame) -> None:
        panel = ttk.LabelFrame(parent, text="Wynik AI (wygenerowano automatycznie)", padding=8)
        panel.pack(fill="x", pady=(10, 0))

        ttk.Label(panel, textvariable=self.ai_info_var, wraplength=560).pack(anchor="w")

        self.ai_text = tk.Text(panel, wrap="word", height=6, undo=True)
        self.ai_text.pack(fill="x", pady=(4, 6))

        row = ttk.Frame(panel)
        row.pack(fill="x")
        self.summary_button = ttk.Button(row, text="Streszczenie", command=lambda: self.start_ai("summary"))
        self.summary_button.pack(side="left")
        self.tags_button = ttk.Button(row, text="Tagi", command=lambda: self.start_ai("tags"))
        self.tags_button.pack(side="left", padx=6)
        ttk.Button(row, text="Zapisz wynik AI", command=self.save_ai_result).pack(side="left")
        ttk.Button(row, text="Usuń wynik AI", command=self.delete_ai_result).pack(side="left", padx=6)
        self.show_summary_button = ttk.Button(row, text="Pokaż streszczenie", command=lambda: self.show_saved_ai("summary"))
        self.show_summary_button.pack(side="right")
        self.show_tags_button = ttk.Button(row, text="Pokaż tagi", command=lambda: self.show_saved_ai("tags"))
        self.show_tags_button.pack(side="right", padx=6)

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
        if not self.ai_busy:
            self._show_saved_or_clear(note.id)
        self.status_var.set(f"Notatka z {note.created_at}, ostatnia zmiana: {note.updated_at}")

    def _show_saved_or_clear(self, note_id: int) -> None:
        try:
            summary = self.repo.get_ai_result(note_id, "summary")
            tags = self.repo.get_ai_result(note_id, "tags")
        except sqlite3.Error as error:
            self._show_db_error(error)
            return

        if self.pending_ai is not None and self.pending_ai[0] == note_id:
            _, kind, text = self.pending_ai
            self.pending_ai = None
            self._fill_ai_panel(kind, text, saved=None)
        elif summary is not None:
            self._fill_ai_panel("summary", summary.content, saved=summary)
        elif tags is not None:
            self._fill_ai_panel("tags", tags.content, saved=tags)
        else:
            self._clear_ai_panel()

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
        if not self.ai_busy:
            self._clear_ai_panel()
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
    # AI
    # ------------------------------------------------------------------

    def start_ai(self, kind: str) -> None:
        if self.ai_busy or self.worker.busy:
            messagebox.showinfo("AI", "Operacja AI już trwa. Poczekaj na jej zakończenie.")
            return
        if self.selected_id is None:
            messagebox.showwarning("AI", "Najpierw zapisz notatkę, potem uruchom funkcję AI.")
            return

        note_id = self.selected_id
        # Do modelu idzie zapisana w bazie tresc, a nie niedokonczona edycja w formularzu.
        note = self.repo.get(note_id)
        if note is None:
            messagebox.showwarning("AI", "Wybrana notatka już nie istnieje.")
            return

        self.ai_note_id = note_id
        self.ai_kind = kind
        self._set_ai_busy(True)

        def work():
            if kind == "summary":
                return self.assistant.summarize(note.content)
            return self.assistant.generate_tags(note.content)

        self.worker.start(work, self._on_ai_success, self._on_ai_error)

    def _on_ai_success(self, result) -> None:
        self._set_ai_busy(False)
        if self.ai_kind == "tags":
            text = ", ".join(result)
        else:
            text = result
        if self.selected_id != self.ai_note_id:
            self.pending_ai = (self.ai_note_id, self.ai_kind, text)
            self.status_var.set(
                "Wynik AI jest gotowy. Wróć do tej notatki, sprawdź go i zapisz."
            )
            return
        self._fill_ai_panel(self.ai_kind, text, saved=None)
        self.status_var.set("Wynik AI gotowy. Możesz go poprawić przed zapisem.")

    def _on_ai_error(self, error: Exception) -> None:
        self._set_ai_busy(False)
        message = str(error) if isinstance(error, LlmError) else f"Nieoczekiwany błąd AI: {error}"
        messagebox.showerror("Błąd AI", message)
        self.status_var.set("Funkcja AI nie powiodła się. Notatka pozostała bez zmian.")

    def save_ai_result(self) -> None:
        if self.selected_id is None:
            messagebox.showwarning("AI", "Najpierw wybierz zapisaną notatkę.")
            return
        if self.ai_note_id != self.selected_id:
            messagebox.showwarning("AI", "Ten wynik AI nie dotyczy wybranej notatki.")
            return

        content = self.ai_text.get("1.0", "end-1c")
        if self.ai_kind == "tags":
            try:
                tags = parse_tags(content)
            except InvalidResponseError as error:
                messagebox.showwarning("Niepoprawne tagi", str(error))
                return
            content = ", ".join(tags)

        if not content.strip():
            messagebox.showwarning("Pusty wynik", "Wynik AI nie może być pusty.")
            return

        try:
            self.repo.save_ai_result(
                self.selected_id, self.ai_kind, content, self.assistant.model
            )
            saved = self.repo.get_ai_result(self.selected_id, self.ai_kind)
        except (sqlite3.Error, ValueError) as error:
            self._show_db_error(error)
            return

        self.pending_ai = None
        self._fill_ai_panel(self.ai_kind, saved.content, saved=saved)
        self.status_var.set("Zapisano wynik AI. Treść notatki pozostała bez zmian.")

    def delete_ai_result(self) -> None:
        if self.selected_id is None:
            messagebox.showinfo("AI", "Najpierw wybierz notatkę z listy.")
            return
        kind = self.ai_kind
        if not messagebox.askyesno(
            "Usuwanie wyniku AI",
            f"Usunąć zapisany wynik ({AI_LABEL[kind]})? Treść notatki zostanie bez zmian.",
        ):
            return
        try:
            self.repo.delete_ai_result(self.selected_id, kind)
        except sqlite3.Error as error:
            self._show_db_error(error)
            return
        self._show_saved_or_clear(self.selected_id)
        self.status_var.set("Usunięto wynik AI.")

    def show_saved_ai(self, kind: str) -> None:
        if self.ai_busy:
            return
        if self.selected_id is None:
            return
        try:
            saved = self.repo.get_ai_result(self.selected_id, kind)
        except sqlite3.Error as error:
            self._show_db_error(error)
            return
        if saved is None:
            self.status_var.set(f"Brak zapisanego wyniku: {AI_LABEL[kind]}.")
            return
        self._fill_ai_panel(kind, saved.content, saved=saved)

    def _set_ai_busy(self, busy: bool) -> None:
        self.ai_busy = busy
        state = "disabled" if busy else "normal"
        self.summary_button.config(state=state)
        self.tags_button.config(state=state)
        if busy:
            self.status_var.set("Przetwarzanie… Model pracuje. Okno pozostaje aktywne.")
            self.ai_info_var.set("Przetwarzanie…")

    def _fill_ai_panel(self, kind: str, content: str, saved) -> None:
        self.ai_note_id = self.selected_id
        self.ai_kind = kind
        self.ai_text.delete("1.0", "end")
        self.ai_text.insert("1.0", content)
        if saved is None:
            self.ai_info_var.set(
                f"Wygenerowano automatycznie ({AI_LABEL[kind]}, model {self.assistant.model}). "
                "Sprawdź i popraw tekst przed zapisem. Wynik nie jest częścią treści notatki."
            )
        else:
            self.ai_info_var.set(
                f"Wygenerowano automatycznie ({AI_LABEL[kind]}, model {saved.model}, {saved.created_at})."
            )

    def _clear_ai_panel(self) -> None:
        self.ai_note_id = None
        self.ai_kind = "summary"
        self.ai_text.delete("1.0", "end")
        self.ai_info_var.set(
            f"Brak wyniku AI. Używany model: {self.assistant.model}. "
            "Funkcje AI uruchamiasz samodzielnie przyciskiem."
        )

    # ------------------------------------------------------------------

    def on_close(self) -> None:
        self.worker.stop()
        self.root.destroy()

    def _show_db_error(self, error: Exception) -> None:
        messagebox.showerror("Błąd bazy danych", f"Operacja na bazie nie powiodła się:\n{error}")
        self.status_var.set("Błąd bazy danych.")
