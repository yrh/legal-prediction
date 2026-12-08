# Legal prediction – audyt egzekucji

> **Jawność autorstwa:** kod, algorytm i dokumentację pisze **Claude (AI, Anthropic)** – jest autorem commitów (pole *author*). Opiekun repozytorium (**yrh**) jest *committerem*: zatwierdza i publikuje, dostarcza dane i wymagania. Każdy commit pokazuje oba pola. Szczegóły: [AUTORZY.md](AUTORZY.md).

> **Roadmap (EN), fazy i status:** [ROADMAP.md](ROADMAP.md). **Ścieżka nauki na tym repo:** [NAUKA.md](NAUKA.md).

> **Założenia, znane błędy i ograniczenia – stan faktyczny:** [ZALOZENIA.md](ZALOZENIA.md). Kod pisze Claude w wielu osobnych sesjach; ciągłość niesie repozytorium.

> **Jawność wyników:** każda zmiana, która zmienia wyniki, jest zapisana w [bezpieczenstwo/ZMIANY_WYNIKOW.md](bezpieczenstwo/ZMIANY_WYNIKOW.md): co się zmieniło względem poprzedniego zrzutu (snapshotu) i w którym commicie. Bez takiego wpisu kontrola blokuje zmianę.

> **Dane są anonimizowane. Każdy ma prawo zmienić zależności. Każda zmiana przechodzi automatyczną kontrolę bezpieczeństwa:** prywatność, wstrzyknięcia, schemat danych, niebezpieczny kod i stabilność wyników. Kod, który próbuje cokolwiek wstrzyknąć albo destabilizować wyniki, nie wchodzi. Szczegóły: [BEZPIECZENSTWO.md](BEZPIECZENSTWO.md).

> **Baza RAG – jedna zasada:** każdy może wgrać fragment przepisu (`spolecznosc/rag_kwarantanna/`), ale do systemu wchodzi tylko to, co przejdzie walidację: zgodność z oficjalnym tekstem z API Sejmu, brak wstrzyknięć i danych osobowych, brak sprzeczności z bazą, brak spadku trafności.

> **Projekt rozproszony (stan faktyczny):** nie ma centralnego serwera ani centralnej bazy spraw. Każdy liczy u siebie (CPU), a dane sprawy nie opuszczają jego komputera. Działa już: anonimizator, eksport i import anonimowych ocen (`rag_prawo.py eksport/importuj`) oraz kontrola każdej zmiany. **W przygotowaniu** (opis w [ALGORYTM.md](ALGORYTM.md), pkt 5 i 5a, jeszcze bez kodu): podpisane sygnały, unikalne ID uczestnika, agregacja rozproszona i cykl dzienny.

Otwarte narzędzie do wykrywania anomalii w egzekucji komorniczej (na początek: alimenty), które z czasem ma prowadzić do prawniczego konsensusu budowanego przez użytkowników.

## Motyw

Dłużnik albo wierzyciel ma wyciągi bankowe, zrzuty blokad i pisma, ale nie ma narzędzia, które zestawi je z przepisami. Prawnik to koszt, a komornik nie musi niczego tłumaczyć. Ten projekt robi trzy rzeczy:

1. **Liczy** – saldo dzień po dniu, blokady wobec należności, pobrania wobec terminów z tytułu wykonawczego.
2. **Pokazuje zależności** – „widzę zależność: fakt ↔ przepis”, z kontrargumentem i tym, co sprawę rozstrzyga. **Nigdy nie wydaje wyroku.** Ocenę robi prawnik, organ albo sąd.
3. **Ma się uczyć od użytkowników.** Każdy może oznaczyć wskazanie jako trafne albo nietrafne i dopisać, czy zadziałało (sąd uwzględnił, organ poprawił). Oceny można już eksportować i importować anonimowo. Kalibracja na dużej liczbie ocen wymaga jednak danych, których jeszcze nie ma, więc dziś to założenie, a nie wynik. Każdy wykryty błąd prawny trafia do rejestru błędów (errata) i od tej chwili pilnuje kolejnych analiz – to działa już teraz.

Projekt jest darmowy i otwarty. Działa na zwykłym komputerze (CPU); karta graficzna z CUDA tylko przyspiesza.

## Co jest w środku

| Moduł | Co robi |
|---|---|
| `walidator/walidator_egzekucji.py` | reguły R1–R8 (przekazanie alimentów, blokady ponad należność, pobrania bez zaległości, zawiadomienia, wiedza organu, wpłata przed terminem), wątki poboczne A1–A7, pytania kontrolne TAK/NIE |
| `walidator/scenariusze.py` | te same dane w 54 wariantach założeń (opłata, wydatki, podział przelewów, wymagalność) – pokazuje ustalenia **odporne** |
| `walidator/razem.py` | kilka spraw jako jeden dług (np. dwoje dzieci, dwa terminy) |
| `walidator/zaleznosci_dok.py` | zależności z dokumentów: odpowiedź w części spraw, adres organu, kanał komunikacji (predykcja), data wiedzy, stawka 3%, „zaległość” w dniu bez zaległości, dopisanie rat przed terminem, gmina |
| `walidator/badanie.py` | tryb „dąż do wyniku”: każdą anomalię bada do końca – stawia hipotezy niewinne (koszty, druga sprawa, termin wg art. 115 KC) i próbuje je obalić, liczy test t-Studenta (SciPy; jeśli jest GNU Octave – liczy drugi raz i porównuje). Stan końcowy: POTWIERDZONA / WYJAŚNIONA / OTWARTA (z dokumentem, który rozstrzygnie) |
| `walidator/anonimizuj.py` | zamienia Twoje dane na anonimowe (sprawy → S1, S2; daty przesunięte o wielokrotność 28 lat; kwoty × losowa liczba całkowita; opisy i adresy usunięte) – wyniki wszystkich reguł zostają identyczne, więc anonimowe dane można bezpiecznie wgrać i udostępnić |
| `walidator/errata.json` | rejestr błędów prawnych – reguły kontrolne dla pism i wskazań |
| `rag/rag_prawo.py` | RAG: aktualne teksty ustaw z API Sejmu (ELI) → wektory → kandydaci przepisów dla każdego faktu; oceny, sesje nauki, eksport/import ocen społeczności, lint pism |
| `przyklad/` | zmyślone dane przykładowe |

Jest też wersja w przeglądarce (bez instalacji, dane nie opuszczają przeglądarki): strona „Audyt egzekucji alimentów”.

## Szybki start (CPU)

```
pip install torch sentence-transformers faiss-cpu pypdf
cd walidator
python walidator_egzekucji.py --sprawy ../przyklad/sprawy.json --zdarzenia ../przyklad/zdarzenia.csv --out raport.md
python scenariusze.py   --sprawy ../przyklad/sprawy.json --zdarzenia ../przyklad/zdarzenia.csv
python zaleznosci_dok.py --sprawy ../przyklad/sprawy.json --zdarzenia ../przyklad/zdarzenia.csv --dokumenty ../przyklad/dokumenty.csv --brzegowe
cd ../rag
python rag_prawo.py ingest        # pobiera aktualne teksty jednolite ustaw
python rag_prawo.py index         # wektory (CPU: multilingual-e5-small; GPU: mmlw-retrieval-roberta-base)
python rag_prawo.py szukaj --brzegowe
```

Własne dane: skopiuj `przyklad/` do osobnego katalogu i ustaw `AUDYT_DANE=/ścieżka`. **Nie wrzucaj własnych danych do repozytorium.**
Chcesz udostępnić swoją sprawę jako przykład dla innych? Najpierw: `python walidator/anonimizuj.py --sprawy moje/sprawy.json --zdarzenia moje/zdarzenia.csv --dokumenty moje/dokumenty.csv --wyjscie anon/` – i dopiero katalog `anon/` dołącz do `spolecznosc/sprawy/`.

## Jak pomóc w kalibracji

```
python rag_prawo.py ocen "R2|09.05.2026|Sprawa A" KPC:889 trafne --wynik skuteczne
python rag_prawo.py eksport moje_oceny.jsonl      # tylko: kod reguły, przepis, ocena, wynik, miesiąc
python rag_prawo.py importuj spolecznosc/*.jsonl  # wagi z ocen wszystkich
python rag_prawo.py nauka                         # douczenie wyszukiwarki; nowa wersja zostaje tylko, jeśli jest lepsza
```

Eksport nie zawiera treści faktów, kwot, dat zdarzeń, sygnatur, nazwisk ani adresów. Sprawdź plik przed wysłaniem.

## Zasady

- Przepisy tylko z aktualnych tekstów jednolitych (ELI); przy każdym wskazaniu – wersja i liczba zmian po t.j.
- Status zamiast wyroku: `NARUSZENIE` tylko tam, gdzie przepis podaje próg wprost (np. przekazanie alimentów po > 7 dniach), reszta `DO OCENY`.
- Predykcja ≠ stan prawny: wnioski z zachowania organu są oznaczone jako predykcje.
- Błąd znaleziony raz staje się regułą kontrolną (errata), fałszywy alarm – wyjątkiem.

To narzędzie nie jest poradą prawną.

## Autor

Kod i algorytm napisał **Claude** (model AI firmy Anthropic). Opiekun repozytorium dostarcza dane i wymagania – szczegóły w [AUTORZY.md](AUTORZY.md). Projekt algorytmu: [ALGORYTM.md](ALGORYTM.md).

## Wymagania

Python 3.10+, `scipy` (test t). Opcjonalnie GNU Octave z pakietem `statistics` (drugie, niezależne liczenie testu t):
- Debian/Ubuntu: `sudo apt install octave octave-statistics`
- Fedora: `sudo dnf install octave octave-statistics`
- Windows: instalator ze strony octave.org, potem w Octave `pkg install -forge statistics`
