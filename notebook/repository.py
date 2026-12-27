"""Repozytorium notatek - caly SQL aplikacji jest tylko w tym pliku."""

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterator, List, Optional


@dataclass(frozen=True)
class Note:
    id: int
    title: str
    content: str
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class AiResult:
    """Wynik wygenerowany przez model (streszczenie albo tagi) dla notatki."""

    id: int
    note_id: int
    kind: str
    content: str
    model: str
    created_at: str


# Wersja schematu zapisana w bazie (PRAGMA user_version):
#   0 - nowa, pusta baza
#   1 - tabela notes
#   2 - dodana tabela ai_results
SCHEMA_VERSION = 2

# Dozwolone rodzaje wynikow AI
AI_KINDS = ("summary", "tags")


def now() -> str:
    """Aktualny czas lokalny jako tekst, np. '2026-12-17 22:15:03'."""
    return datetime.now().isoformat(sep=" ", timespec="seconds")


def _validate(title: str, content: str) -> None:
    if not title.strip():
        raise ValueError("Tytul notatki nie moze byc pusty.")
    if not content.strip():
        raise ValueError("Tresc notatki nie moze byc pusta.")


class NoteRepository:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """Otwiera polaczenie, a na koniec zatwierdza (commit) albo cofa
        (rollback) transakcje i zawsze zamyka polaczenie."""
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        # SQLite domyslnie ignoruje wielkosc polskich liter (ł/Ł) w LIKE,
        # dlatego dodajemy wlasna funkcje zamiany na male litery.
        connection.create_function("py_lower", 1, lambda text: text.lower())
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        """Tworzy schemat bazy albo uaktualnia go do najnowszej wersji.

        Kazdy krok migracji uzywa IF NOT EXISTS, wiec mozna go bezpiecznie
        powtorzyc. Stare bazy (bez tabeli ai_results) zachowuja swoje notatki.
        """
        with self.connect() as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]

            if version < 1:
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS notes (
                        id INTEGER PRIMARY KEY,
                        title TEXT NOT NULL CHECK(length(trim(title)) > 0),
                        content TEXT NOT NULL CHECK(length(trim(content)) > 0),
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                    """
                )

            if version < 2:
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS ai_results (
                        id INTEGER PRIMARY KEY,
                        note_id INTEGER NOT NULL
                            REFERENCES notes(id) ON DELETE CASCADE,
                        kind TEXT NOT NULL CHECK(kind IN ('summary', 'tags')),
                        content TEXT NOT NULL CHECK(length(trim(content)) > 0),
                        model TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        UNIQUE(note_id, kind)
                    )
                    """
                )

            if version < SCHEMA_VERSION:
                # PRAGMA nie przyjmuje parametrow "?"; wstawiamy stala z kodu,
                # a nie dane uzytkownika.
                connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    def add(self, title: str, content: str) -> int:
        """Dodaje notatke i zwraca jej id."""
        _validate(title, content)
        timestamp = now()
        with self.connect() as connection:
            cursor = connection.execute(
                "INSERT INTO notes(title, content, created_at, updated_at) "
                "VALUES (?, ?, ?, ?)",
                (title.strip(), content, timestamp, timestamp),
            )
            return int(cursor.lastrowid)

    def get(self, note_id: int) -> Optional[Note]:
        """Zwraca notatke albo None, gdy nie istnieje."""
        with self.connect() as connection:
            row = connection.execute(
                "SELECT id, title, content, created_at, updated_at "
                "FROM notes WHERE id = ?",
                (note_id,),
            ).fetchone()
        return Note(**dict(row)) if row else None

    def list_all(self) -> List[Note]:
        """Zwraca wszystkie notatki, najnowiej zmieniane na poczatku."""
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT id, title, content, created_at, updated_at "
                "FROM notes ORDER BY updated_at DESC, id DESC"
            ).fetchall()
        return [Note(**dict(row)) for row in rows]

    def update(self, note_id: int, title: str, content: str) -> bool:
        """Zmienia tytul i tresc. Zwraca False, gdy notatki nie ma."""
        _validate(title, content)
        with self.connect() as connection:
            cursor = connection.execute(
                "UPDATE notes SET title = ?, content = ?, updated_at = ? "
                "WHERE id = ?",
                (title.strip(), content, now(), note_id),
            )
            return cursor.rowcount > 0

    def delete(self, note_id: int) -> bool:
        """Usuwa notatke. Zwraca False, gdy notatki nie ma."""
        with self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM notes WHERE id = ?", (note_id,)
            )
            return cursor.rowcount > 0

    def search(self, phrase: str) -> List[Note]:
        """Szuka frazy w tytule lub tresci (bez rozrozniania wielkosci liter)."""
        phrase = phrase.strip()
        if not phrase:
            return self.list_all()

        # Znaki % i _ w frazie uzytkownika maja byc zwyklym tekstem.
        escaped = (
            phrase.lower()
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        pattern = f"%{escaped}%"
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT id, title, content, created_at, updated_at FROM notes
                WHERE py_lower(title) LIKE ? ESCAPE '\\'
                   OR py_lower(content) LIKE ? ESCAPE '\\'
                ORDER BY updated_at DESC, id DESC
                """,
                (pattern, pattern),
            ).fetchall()
        return [Note(**dict(row)) for row in rows]

    # ------------------------------------------------------------------
    # wyniki AI (streszczenia, tagi)
    # ------------------------------------------------------------------

    def save_ai_result(self, note_id: int, kind: str, content: str, model: str) -> None:
        """Zapisuje wynik AI. Nowy wynik tego samego rodzaju zastepuje stary.

        Tresc samej notatki nigdy sie nie zmienia. Dla nieistniejacej notatki
        baza zwroci sqlite3.IntegrityError (klucz obcy).
        """
        if kind not in AI_KINDS:
            raise ValueError(f"Nieznany rodzaj wyniku AI: {kind}")
        if not content.strip():
            raise ValueError("Wynik AI nie moze byc pusty.")

        with self.connect() as connection:
            # Usuniecie starego i dodanie nowego wyniku to jedna transakcja.
            connection.execute(
                "DELETE FROM ai_results WHERE note_id = ? AND kind = ?",
                (note_id, kind),
            )
            connection.execute(
                "INSERT INTO ai_results(note_id, kind, content, model, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (note_id, kind, content.strip(), model, now()),
            )

    def get_ai_result(self, note_id: int, kind: str) -> Optional[AiResult]:
        """Zwraca zapisany wynik AI danego rodzaju albo None."""
        with self.connect() as connection:
            row = connection.execute(
                "SELECT id, note_id, kind, content, model, created_at "
                "FROM ai_results WHERE note_id = ? AND kind = ?",
                (note_id, kind),
            ).fetchone()
        return AiResult(**dict(row)) if row else None

    def delete_ai_result(self, note_id: int, kind: str) -> bool:
        """Usuwa wynik AI. Notatka zostaje bez zmian."""
        with self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM ai_results WHERE note_id = ? AND kind = ?",
                (note_id, kind),
            )
            return cursor.rowcount > 0
