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
        """Tworzy schemat bazy, jesli jeszcze nie istnieje."""
        with self.connect() as connection:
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
