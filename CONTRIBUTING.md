# Jak współtworzyć

Każdy ma prawo zmienić zależności, ale każda zmiana wchodzi przez pull request i musi przejść `python bezpieczenstwo/kontrola.py` (uruchamia się sama w GitHub Actions). Zasady: [BEZPIECZENSTWO.md](BEZPIECZENSTWO.md).

## 1. Oceny (najprostsze)
Uruchom `rag_prawo.py szukaj`, oceń wskazania (`ocen … trafne|nietrafne --wynik skuteczne|nieskuteczne|nieznany`), wyeksportuj (`eksport`) i dodaj plik do katalogu `spolecznosc/` przez pull request. Nazwa pliku: `RRRR-MM_losowy-identyfikator.jsonl`.

## 2. Błędy prawne (errata)
Znalazłeś przepis użyty źle albo nieistniejący? Dodaj wpis:
```
python rag/rag_prawo.py dodaj-blad "wyrażenie regularne" --blad "co jest źle" --poprawka "jak jest dobrze" --zrodlo "akt, artykuł, data sprawdzenia"
```
Każdy wpis musi mieć źródło: tekst jednolity z ELI/ISAP albo orzeczenie z sygnaturą.

## 3. Nowe reguły i detektory
Reguła = fakt z danych + przepis + kontrargument + co rozstrzyga. Dodaj test w `walidator/test_walidator.py`. Reguła bez testu nie wchodzi.

## 4. Prywatność
Do repozytorium nie trafiają żadne dane osobowe ani dane spraw: nazwiska, sygnatury, adresy, numery kont, kwoty i daty konkretnych zdarzeń. Dane przykładowe są zmyślone.
