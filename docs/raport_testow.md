# Raport testów

Data: 28 grudnia 2026.

Polecenie:

```powershell
py -3 -m unittest discover -s tests -t . -v
```

Ostatnie uruchomienie: **72 testy, wszystkie OK**. Testy GUI wymagają Tkinter.

## Trzy reprezentatywne dane testowe

| Notatka | Tytuł | Treść | Oczekiwany wynik |
|---------|-------|--------|------------------|
| 1 | Zakupy na tydzień | Kupić mleko, chleb, jajka i jabłka. Sprawdzić, czy w domu jest kawa. | Zapis i wyszukanie po „mleko” zwracają tę notatkę. Streszczenie ma 3 punkty, tagi np. `zakupy, mleko, lista`. |
| 2 | Notatka z zajęć | Python 3, Tkinter i SQLite. Zapytania SQL mają być parametryzowane. | Wyszukanie „sqlite” działa bez względu na wielkość liter. CRUD nie wymaga Ollamy. |
| 3 | Znaki specjalne | Zażółć gęślą jaźń. O'Brien napisał: 100% to nie jest znak wieloznaczny. | Zapis i wyszukanie „O'Brien”, „ŻÓŁĆ” i „100%” nie powodują błędu SQL i nie gubią tekstu. |

Te same notatki dodaje `seed_demo.py`.

## Macierz z instrukcji

| Przypadek | Oczekiwany rezultat | Jak sprawdzono | Wynik |
|-----------|---------------------|----------------|-------|
| Restart aplikacji | Notatki i zapisane wyniki zostają w bazie | Test `test_data_survives_application_restart` oraz `test_result_survives_restart`; ręcznie: zamknij i otwórz `main.py` | OK w testach automatycznych |
| Apostrof i polskie znaki | Zapis i wyszukiwanie bez błędu SQL i utraty tekstu | Testy repozytorium i GUI z tekstem `Zażółć` oraz `O'Brien` | OK |
| Pusta notatka | Zapis zablokowany z czytelnym komunikatem | Test GUI `test_empty_note_is_not_saved` | OK |
| Brak serwera Ollama | CRUD działa; AI kończy się kontrolowanym komunikatem | Test `test_server_not_running_gives_controlled_error`; GUI z atrapą `ServerUnavailableError` | OK |
| Brak wskazanego modelu | Komunikat podaje nazwę modelu i sposób konfiguracji | Test `test_missing_model_message_has_name_and_hint` | OK |
| Długa odpowiedź / timeout | GUI nie zamarza; użytkownik widzi stan i odzyskuje kontrolę | Test timeoutu z fałszywym serwerem; praca AI w wątku (`test_work_runs_on_another_thread`) | OK |
| Niepoprawny wynik tagów | Aplikacja waliduje albo pozwala poprawić wynik przed zapisem | Testy `parse_tags` oraz GUI `test_invalid_tags_are_not_saved` | OK |

## Co jeszcze pokrywają testy automatyczne

- Schemat tworzy się sam, daty `created_at` i `updated_at` działają poprawnie, `update` zmienia tylko datę modyfikacji.
- Transakcja z błędem w środku robi rollback.
- Tekst wyglądający jak SQL jest zwykłym tekstem.
- Wynik AI nie zmienia treści notatki. Usunięcie notatki usuwa jej wyniki.
- Stara baza bez tabeli `ai_results` jest migrowana i zachowuje notatki.
- Pusta odpowiedź modelu, timeout i brak połączenia dają wyjątki z komunikatem dla użytkownika.
- Drugie uruchomienie operacji AI w tle jest odrzucane, dopóki pierwsze trwa.

## Testy ręczne

Lista kroków jest w `docs/test_gui_manual.md`. Część z nich (wygląd okna, stan „Przetwarzanie…”, praca z prawdziwym modelem) nie da się w pełni zastąpić testem automatycznym bez uruchomionej Ollamy.

## Źródła i narzędzia

Zobacz sekcję „Źródła, biblioteki i narzędzia” w `README.md`.
