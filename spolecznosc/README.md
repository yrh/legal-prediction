# Wspólny zbiór ocen

Jeden plik JSONL na użytkownika i miesiąc. Każda linia:

```
{"regula": "R2", "art": "KPC:889", "ocena": "trafne", "wynik": "skuteczne", "miesiac": "2026-12"}
```

- `regula` – kod reguły (R1–R8, A1–A7, zapytanie)
- `art` – przepis w formacie AKT:numer (np. UKomS:31, KPC:1083)
- `ocena` – trafne / nietrafne
- `wynik` – skuteczne / nieskuteczne / nieznany (co się stało po użyciu przepisu)

`python rag/rag_prawo.py importuj spolecznosc/*.jsonl` liczy z tych plików wagi kalibracji.
