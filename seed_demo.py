"""Wstawia przykladowe notatki demonstracyjne (bez danych osobowych).

Uruchomienie z katalogu projektu:
    py -3 seed_demo.py
"""

from notebook.config import load_config
from notebook.repository import NoteRepository

DEMO_NOTES = [
    (
        "Zakupy na tydzień",
        "Kupić mleko, chleb, jajka i jabłka. "
        "Sprawdzić, czy w domu jest kawa. Nie zapomnieć o workach na śmieci.",
    ),
    (
        "Notatka z zajęć",
        "Python 3, Tkinter i SQLite. Zapytania SQL mają być parametryzowane. "
        "Model językowy działa lokalnie przez Ollama i nie jest potrzebny do CRUD.",
    ),
    (
        "Znaki specjalne",
        "Zażółć gęślą jaźń. O'Brien napisał: 100% to nie jest znak wieloznaczny. "
        "Apostrof i polskie litery muszą zapisać się bez błędu.",
    ),
]


def seed(db_path: str) -> int:
    """Dodaje notatki demonstracyjne. Zwraca liczbe dodanych rekordow.

    Notatka o tym samym tytule nie jest dodawana drugi raz.
    """
    repo = NoteRepository(db_path)
    repo.initialize()
    existing_titles = {note.title for note in repo.list_all()}
    added = 0
    for title, content in DEMO_NOTES:
        if title in existing_titles:
            continue
        repo.add(title, content)
        added += 1
    return added


def main() -> None:
    config = load_config()
    added = seed(config.db_path)
    print(f"Dodano {added} notatek demonstracyjnych do bazy {config.db_path}.")


if __name__ == "__main__":
    main()
