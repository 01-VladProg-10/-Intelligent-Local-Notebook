# Inteligentny notatnik lokalny

Projekt 3 z przedmiotu Programowanie V (laboratoria 10-12).

Prosta aplikacja desktopowa do tworzenia, przegladania, edycji, wyszukiwania
i usuwania notatek. Notatki sa zapisywane w lokalnej bazie SQLite. Opcjonalnie
mozna poprosic lokalny model jezykowy (przez Ollama) o streszczenie notatki
albo wygenerowanie tagow.

> Ten plik jest wersja wstepna. Pelna instrukcja (instalacja Ollama, modelu,
> uruchomienie, testy, ograniczenia) pojawi sie w ostatnim kroku projektu.

## Prywatnosc

- Notatki sa przechowywane tylko na twoim komputerze (plik SQLite).
- Aplikacja nie wysyla zadnych danych do uslug chmurowych.
- Model jezykowy dziala lokalnie przez Ollama (`http://localhost:11434`).
- Podstawowe funkcje notatnika dzialaja takze bez Ollama i bez modelu.

## Konfiguracja

Skopiuj `config.example.json` do `config.json` i zmien wartosci:

| Pole              | Znaczenie                                  |
|-------------------|--------------------------------------------|
| `db_path`         | sciezka do pliku bazy SQLite               |
| `ollama_host`     | adres lokalnego serwera Ollama             |
| `model`           | nazwa modelu, np. `llama3.2:3b`            |
| `timeout_seconds` | limit czasu odpowiedzi modelu w sekundach  |

Gdy `config.json` nie istnieje, uzywane sa wartosci domyslne.

## Autorzy

Vladyslav Polishchuk
