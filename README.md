# Inteligentny notatnik lokalny

Projekt 3 z przedmiotu Programowanie V (laboratoria 10–12).

Aplikacja desktopowa do tworzenia, przeglądania, edycji, wyszukiwania i usuwania notatek. Notatki są zapisywane w lokalnej bazie SQLite. Opcjonalnie, na żądanie użytkownika, lokalny model językowy (przez Ollama) tworzy streszczenie notatki albo listę tagów.

## Prywatność

- Notatki i wyniki AI są przechowywane tylko na tym komputerze, w pliku SQLite.
- Aplikacja nie wysyła treści notatek do usług chmurowych.
- Model językowy działa lokalnie przez Ollama pod adresem `http://localhost:11434`.
- Podstawowe funkcje notatnika (CRUD, wyszukiwanie, walidacja) działają także wtedy, gdy Ollama albo model są niedostępne.
- W logach zapisywany jest tylko rodzaj błędu komunikacji, nigdy treść notatki.

## Wymagania

- Python 3.10 lub nowszy (z Tkinter, zwykle dołączonym do instalacji Pythona)
- Windows, Linux albo macOS
- Opcjonalnie: [Ollama](https://ollama.com/) i pobrany model, np. `llama3.2:3b`

## Instalacja

W katalogu projektu:

```powershell
py -3 -m pip install -r requirements.txt
```

Na Linuksie lub macOS zamiast `py -3` użyj `python3`.

Jeśli chcesz korzystać z AI:

1. Zainstaluj Ollama ze strony [https://ollama.com/](https://ollama.com/).
2. Uruchom usługę Ollama (na Windowsie zwykle startuje razem z systemem).
3. Pobierz model:

```powershell
ollama pull llama3.2:3b
```

Inny model ustawisz w `config.json` (pole `model`). Nazwa musi być taka sama jak w `ollama list`.

## Uruchomienie

```powershell
py -3 main.py
```

Przy pierwszym starcie aplikacja sama tworzy plik bazy (domyślnie `notes.db`). Plik `config.json` nie jest wymagany: bez niego używane są wartości domyślne.

### Tryb bez modelu

Nie musisz instalować Ollamy. Notatnik działa normalnie: dodawanie, edycja, wyszukiwanie i usuwanie. Przyciski „Streszczenie” i „Tagi” pokażą komunikat o braku połączenia z Ollama. Treść notatki pozostaje bez zmian.

## Konfiguracja

Skopiuj `config.example.json` do `config.json` i zmień wartości:

| Pole | Znaczenie |
|------|-----------|
| `db_path` | ścieżka do pliku bazy SQLite |
| `ollama_host` | adres lokalnego serwera Ollama |
| `model` | nazwa modelu, np. `llama3.2:3b` |
| `timeout_seconds` | limit czasu odpowiedzi modelu w sekundach |

Gdy `config.json` nie istnieje albo jest uszkodzony, aplikacja używa wartości domyślnych.

## Funkcje

- Lista notatek i formularz edycji (tytuł oraz treść).
- Dodawanie, edycja, usuwanie z potwierdzeniem i wyszukiwanie po tytule lub treści.
- Walidacja pustego tytułu i pustej treści.
- Odświeżanie listy po każdej operacji.
- Streszczenie notatki (3 punkty) i tagi, uruchamiane jawnie przyciskiem.
- Wynik AI jest oznaczony jako wygenerowany automatycznie, można go poprawić przed zapisem i jest trzymany osobno od treści notatki.
- Model, host i timeout są konfigurowalne.
- Wywołanie modelu działa w tle: widać stan „Przetwarzanie…”, a ponowne kliknięcie tej samej operacji jest zablokowane.

## Dane demonstracyjne

```powershell
py -3 seed_demo.py
```

Skrypt dodaje trzy notatki bez danych osobowych (zakupy, notatka z zajęć, znaki specjalne). Możesz je potem edytować albo usunąć w aplikacji.

## Testy

```powershell
py -3 -m unittest discover -s tests -t . -v
```

Testy repozytorium używają tymczasowej bazy. Testy usługi LLM używają atrapy klienta albo lokalnego fałszywego serwera, więc nie wymagają zainstalowanego modelu. Testy GUI i wątku roboczego wymagają środowiska graficznego Tkinter.

Opis ręcznych testów GUI i macierz przypadków z instrukcji są w `docs/raport_testow.md` oraz `docs/test_gui_manual.md`.

## Ograniczenia

- Jakość streszczenia i tagów zależy od lokalnego modelu. Aplikacja nie ocenia „inteligencji” odpowiedzi, tylko sprawdza, czy wynik nie jest pusty i czy tagi mają poprawny format.
- Notatki dłuższe niż 6000 znaków są przycinane przed wysłaniem do modelu.
- Wynik AI nie nadpisuje treści notatki. Model nie dostaje instrukcji z niezapisanego formularza, tylko zapisaną treść z bazy.
- Aplikacja nie synchronizuje notatek między komputerami.
- Timeout i brak serwera kończą się komunikatem. Operacja AI nie jest wznawiana automatycznie.

## Struktura

```
main.py                 uruchomienie okna
seed_demo.py            przykładowe notatki
config.example.json     wzór konfiguracji
notebook/config.py      wczytywanie konfiguracji
notebook/repository.py  SQL, schemat i migracja
notebook/llm_service.py komunikacja z Ollama i walidacja odpowiedzi
notebook/worker.py      praca AI w tle
notebook/gui.py         okno Tkinter
tests/                  testy automatyczne
docs/                   raport testów i lista ręcznych sprawdzeń
```

## Źródła, biblioteki i narzędzia

- Python `sqlite3`: [https://docs.python.org/3/library/sqlite3.html](https://docs.python.org/3/library/sqlite3.html)
- Python `tkinter`: [https://docs.python.org/3/library/tkinter.html](https://docs.python.org/3/library/tkinter.html)
- Klient Ollama dla Pythona: [https://github.com/ollama/ollama-python](https://github.com/ollama/ollama-python)
- Ollama Chat API: [https://docs.ollama.com/api/chat](https://docs.ollama.com/api/chat)
- Wzorzec repozytorium i usługi LLM z instrukcji projektowej Programowanie V (fragment kodu inspiracyjnego)
- Biblioteka zewnętrzna: `ollama` (zależności pośrednie: `httpx`, `pydantic` i ich zależności)
- Testy: `unittest` z biblioteki standardowej
- Do pisania i porządkowania kodu użyto asystenta Cursor (model Composer). Autor rozumie wykorzystany kod i odpowiada za projekt.

## Autor

Vladyslav Polishchuk
