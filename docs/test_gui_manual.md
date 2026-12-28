# Ręczne testy GUI

Uruchom aplikację:

```powershell
py -3 main.py
```

Opcjonalnie wcześniej:

```powershell
py -3 seed_demo.py
```

## CRUD bez Ollamy

1. Zamknij Ollamę albo zostaw ją wyłączoną.
2. Dodaj notatkę z tytułem i treścią. Lista odświeża się, notatka jest widoczna.
3. Spróbuj zapisać pusty tytuł, potem pustą treść. Pojawia się ostrzeżenie, nic nie zapisuje się.
4. Edytuj notatkę i kliknij „Anuluj zmiany”. Wraca zapisana wersja.
5. Wyszukaj fragment tytułu albo treści. Lista się zawęża. Wyczyść pole, wraca pełna lista.
6. Usuń notatkę. Najpierw jest pytanie o potwierdzenie. „Nie” zostawia notatkę, „Tak” ją usuwa.
7. Zamknij aplikację i uruchom ponownie. Notatki nadal są na liście.

## Znaki specjalne

1. Dodaj notatkę o tytule `Żółw d'Artagnan` i treści `Zażółć gęślą jaźń, O'Brien, 100%`.
2. Wyszukaj `O'Brien`, potem `żółć`. Notatka jest znajdowana, tekst nie jest obcięty.

## AI

1. Wybierz zapisaną notatkę i kliknij „Streszczenie” bez uruchomionej Ollamy. Pojawia się komunikat o braku połączenia. Notatka się nie zmienia, okno zostaje otwarte.
2. W `config.json` ustaw nieistniejący model, np. `nie-ma-takiego`. Komunikat podaje nazwę modelu, polecenie `ollama pull` i informację o `config.json`.
3. Ustaw `timeout_seconds` na `1` i uruchom streszczenie przy działającym, wolnym modelu. Okno pozostaje klikalne, widać „Przetwarzanie…”, po czasie wraca kontrola.
4. Przy działającej Ollamie wygeneruj streszczenie. Wynik ma etykietę, że został wygenerowany automatycznie. Popraw tekst i zapisz wynik AI. Treść notatki jest taka sama jak wcześniej.
5. Wygeneruj tagi. Jeśli model zwróci zdanie zamiast listy, zapis wyniku jest zablokowany. Popraw tagi ręcznie i zapisz.
6. W trakcie „Przetwarzanie…” kliknij ponownie „Streszczenie” albo „Tagi”. Druga operacja nie startuje.
7. Usuń zapisany wynik AI. Notatka zostaje.

## Restart po zapisie wyniku AI

1. Zapisz streszczenie dla notatki.
2. Zamknij i otwórz aplikację.
3. Wybierz tę samą notatkę. Zapisany wynik AI jest znowu widoczny.
