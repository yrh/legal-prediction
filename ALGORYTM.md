# Algorytm – projekt (bez kodu)

Stan: projekt, 08.12.2026. Kod powstaje dopiero po zatwierdzeniu.

## 0. Zasady nadrzędne

1. **Fakt i teza są rozdzielone.** Każdy wynik ma jedną z dwóch etykiet:
   - **FAKT**: coś, co wynika wprost z danych i arytmetyki, z dowodem w postaci wiersza danych lub dokumentu. Przykład: zajęcie 15.04, rata płatna do 15.04.
   - **TEZA**: wniosek prawny, który łączy fakt z przepisem. Przykład: zajęcie przed wymagalnością, art. 111 § 1 KC. Teza ma przepis, stan weryfikacji przepisu i kontrprzepis, jeśli jakiś istnieje (np. art. 1083 § 4 KPC).
   Narzędzie nigdy nie wydaje werdyktu. Pokazuje „widzę zależność” i dołącza przepis.
2. **Najpierw przepis.** Teza powstaje tylko na przepisie, którego tekst pobrano z oficjalnego źródła (API Sejmu ELI, Dziennik Ustaw) i sprawdzono pod kątem nowelizacji na dzień zdarzenia.
3. **Dane użytkownika nie opuszczają jego komputera.** Na zewnątrz wychodzą tylko dane po `anonimizuj` oraz anonimowe sygnały (reguła, przepis, ocena, wynik, miesiąc).
4. **Zakres ustawiany etapami.** Narzędzie przechodzi do kolejnego działu dopiero, gdy wyczerpie bieżący (pkt 6):
   egzekucja komornicza → prawo cywilne → prawo karne → zależności między działami.
   Poza bieżącym działem narzędzie robi tylko **wypis**: listę faktów i przepisów do oceny przez pełnomocnika, bez tez.

## 1. Model danych

- **Zdarzenie**: data, typ, sprawa, kwota, źródło, dowód.
- **Tytuł**: rata, dzień płatności, pierwsza rata, rodzaj (wyrok / ugoda), z czego wynika termin.
- **Kalendarz**: dni wolne i soboty, a z nich koniec terminu według art. 111 i art. 115 KC.
- **Przepis**: akt, artykuł, paragraf, tekst, wersja (od–do), źródło, skrót SHA-256 tekstu, data weryfikacji.
- **Reguła**: warunek na zdarzeniach (fakt), przepis (teza), kontrprzepisy, granice czasowe i kwotowe.
- **Erratum**: znany błąd wnioskowania, wzorzec do wykrycia i wyjątki.

## 2. Silnik skanu (deterministyczny)

1. Wczytanie danych i budowa osi czasu z saldem każdej sprawy na każdy dzień (rano i wieczorem).
2. Uruchomienie reguł R1…Rn, które dają FAKTY i TEZY.
3. **Skan granic.** Dla każdej reguły, która zależy od daty lub kwoty, silnik sam sprawdza punkty brzegowe:
   - daty: d−1, d, d+1 wokół każdego terminu, z końcem terminu przesuniętym według art. 115 KC,
   - kwoty: rata, rata + koszty, wielokrotności raty, 3/5 (art. 1083 § 1 KPC), kwota wolna.
   Każde zdarzenie, które leży na granicy albo po złej stronie granicy, jest sygnałem.
   To właśnie ten krok sam powinien był wykryć „zajęcie 15.04 zamiast 16.04”.
4. **Odwrócone wagi.** Każdy sygnał dostaje prawdopodobieństwo P, że jest przypadkowy, liczone z rozkładu w danych społeczności. Raport sortuje sygnały od najmniej prawdopodobnych, bo tam są anomalie. Sygnały typowe też zostają w raporcie, ale niżej.
   - Sygnał z **P ≤ 0.35** trafia do sekcji „anomalie”, a sygnał z wyższym P do sekcji „typowe”.
   - Na górę raportu idzie **15% najrzadszych** sygnałów.
   - Oba progi są startowe; później kalibruje je społeczność.
4a. **Granice wg testu t-Studenta.**
   - Każda granica liczbowa (dni od terminu, nadwyżka blokady nad zaległością, stała C w A8, czas przekazania środków) jest testowana testem t-Studenta (Gosset, 1908), na poziomie istotności α = 0.05.
   - Test jednej próby sprawdza średnią odchyłkę od wartości wymaganej przez prawo, np. 0 dni od wymagalności.
   - Test dwóch prób (Welcha) porównuje okres przed i po zdarzeniu, np. przed i po dacie wiedzy komornika.
   - Do raportu trafia przedział ufności 95% oparty na rozkładzie t.
   - Rozkład t dobrze działa przy małej liczbie obserwacji, a pojedyncza sprawa ma ich zwykle 5–20.
   - Wynik testu to FAKT statystyczny. Tezą prawną staje się dopiero razem z przepisem.
   - Implementacja: w prototypie SciPy (`scipy.stats.ttest_1samp`, `ttest_ind(equal_var=False)`), w C++ Boost.Math (`students_t`). Obie wersje muszą dawać ten sam wynik w testach.
5. **Scenariusze.** Przy każdej niewiadomej (brak karty, brak daty doręczenia) silnik liczy wszystkie warianty. Do raportu trafia tylko to, co zachodzi we wszystkich wariantach („odporne”). Reszta jest opisana jako zależna od brakującego dokumentu.
6. **Wynik** to pytania TAK / NIE / BRAK DANYCH, a pod nimi FAKT, TEZA, przepis i brakujący dowód.

## 3. Samouczenie (cykl dzienny)

Raz na dobę u każdego użytkownika, który się na to zgodził:

1. **Aktualizacja prawa.** Pobranie zmian z API ELI od ostatniego przebiegu. Gdy skrót przepisu się zmienił, wszystkie reguły i tezy oparte na tym przepisie dostają status „do ponownej weryfikacji” i wpis w dzienniku.
2. **Skan ciągły.** Ponowny skan wszystkich spraw z nowym kalendarzem i nowymi przepisami. Nowe sygnały są porównywane z wczorajszymi.
3. **Generowanie hipotez.** Ze zdarzeń, których nie wyjaśnia żadna reguła, silnik buduje kandydatów na reguły: stałe różnice, powtarzalne przyrosty, przesunięcia dni (tak jak A8). Kandydat to **TEZA-KANDYDAT** bez mocy raportowej.
   **Burza mózgów (model językowy).** Dodatkowe hipotezy generuje model językowy. Każda próba dostaje losową temperaturę T ~ N(μ = 0.9, σ = 0.25), obciętą do przedziału [0.3, 1.5], a próbkowanie odbywa się z top_p = 0.95. Prób jest wiele, np. 50 na cykl. Dzięki temu powstają też pomysły mało prawdopodobne.
   Ziarno losowania jest zapisywane, więc każdą burzę mózgów da się odtworzyć.
   Losowość dotyczy tylko generowania. Każda hipoteza przechodzi te same bramki (przepis, predykcja, test t, regresja). Raport końcowy powstaje przy temperaturze 0.
4. **Predykcja.** Każdy kandydat przewiduje przyszłe zdarzenie, np. „blokada 10.01 wzrośnie o X”. Gdy przyjdą nowe dane, predykcja zostaje potwierdzona albo obalona.
   - Potwierdzona N razy, na danych M niezależnych użytkowników: kandydat idzie do przeglądu prawnego (pkt 4).
   - Obalona: kandydat trafia do erraty jako „wzorzec fałszywy” i system uczy się na tym błędzie.
5. **Indeks RAG.** Dotrenowanie modelu wyszukiwania na parach (fakt → przepis) z potwierdzonych tez. Bramka: recall@5 nie może spaść na zestawie kontrolnym, inaczej model wraca do poprzedniej wersji.
6. **Lint erraty.** Raporty i pisma są sprawdzane pod kątem znanych błędów, np. martwego przepisu, złego terminu czy pomylonego paragrafu.

Nic z samouczenia nie zmienia reguł produkcyjnych bez bramek z pkt 4.

## 4. Bramki (zanim coś stanie się „wiedzą”)

| Co | Warunek przyjęcia |
|---|---|
| Nowa reguła | przepis zweryfikowany ze źródłem + ≥ N potwierdzonych predykcji + test regresji (stare sprawy dają te same wyniki tam, gdzie nie powinny się zmienić) |
| Fragment RAG od użytkownika | kwarantanna → tekst porównany ze źródłem oficjalnym (skrót / ELI) → brak sprzeczności z bazą → test „pułapek” (pytania z znaną odpowiedzią) → dopiero potem indeks |
| Sygnał społeczności | waga rośnie z liczbą niezależnych źródeł, maleje dla źródeł, których wkład był wcześniej odrzucony (reputacja) |
| Teza w raporcie | zawsze z kontrprzepisem, jeśli istnieje; status DO_OCENY, nigdy „naruszenie” bez sądu |

Ochrona przed zatruciem bazy obejmuje:
- duplikaty od jednego źródła liczone jako 1,
- odrzucanie skrajnych wartości (mediana, nie średnia),
- losowe ponowne sprawdzenie wkładów już przyjętych.

## 5. Obliczenia rozproszone

- Każdy użytkownik liczy u siebie, na swoim procesorze, ewentualnie na CUDA.
- Wysyłany jest tylko **sygnał**: (reguła, przepis, wynik, granica, miesiąc), bez danych sprawy.
- Agregacja daje rozkłady z pkt 2.4 i liczniki potwierdzeń z pkt 3.4.
- Agregacja jest powtarzalna: ten sam zestaw sygnałów daje ten sam wynik u każdego, więc każdy może ją sprawdzić.
- **„Przekazuję dane – 1 klik”**: anonimizacja → podgląd tego, co wyjdzie → zgoda → wysyłka. Bez podglądu wysyłki nie ma.
- Asystent AI użytkownika (np. w jego abonamencie) jest tylko interfejsem: tłumaczy raport i pomaga przygotować dane. Liczenie i bramki są w programie, nie w modelu językowym, dzięki czemu wynik jest powtarzalny.

## 5a. Tożsamość uczestnika i współautorstwo

- **Unikalne ID bez konta.** Przy pierwszym uruchomieniu program generuje lokalnie parę kluczy Ed25519. ID uczestnika to skrót klucza publicznego.
  - ID nie powstaje z żadnych danych osobowych.
  - Klucz prywatny nie opuszcza komputera.
  - Jest też kopia zapasowa w postaci 24 słów do odtworzenia klucza.
- **Praca bez dostępu do sieci i bez AI.** Silnik, skan, test t i anonimizacja działają lokalnie bez AI. Sygnały czekają w kolejce na dysku, każdy podpisany kluczem. Gdy wróci połączenie, kolejka wysyła się sama, ale tylko jeśli wcześniej była zgoda i podgląd.
- **Późniejsze założenie konta.** Użytkownik podpisuje kluczem oświadczenie „to ID należy do tego konta”. Cała wcześniejsza historia sygnałów przechodzi wtedy na konto razem z reputacją. Bez podpisu nikt nie przejmie cudzego ID.
- **Współautorstwo.** Każde ID, którego wkład przeszedł bramki (pkt 4), trafia do `WSPOLAUTORZY.md`.
  - Wpis zawiera skrót ID albo wybrany pseudonim, liczbę przyjętych wkładów i ich rodzaj (sygnały, przypadki, fragmenty RAG, poprawki).
  - Imię i nazwisko pojawia się tylko na wyraźne życzenie.
  - Kod pisze Claude. Współautorzy wnoszą dane, weryfikację i kalibrację.
- **Ochrona przed sztucznym tłumem.**
  - Nowe ID ma wagę bliską zera. Waga rośnie dopiero z każdą predykcją, którą potwierdziły dane innych.
  - Wiele ID z tymi samymi danymi liczy się jako jedno źródło. Odcisk danych po anonimizacji daje się porównać bez ujawniania treści.

## 6. Kiedy dział jest „wyczerpany”

Dział (np. egzekucja) uznaje się za wyczerpany, gdy przez K kolejnych cykli dziennych zachodzą wszystkie trzy warunki:
- nie powstaje żaden nowy kandydat z potwierdzoną predykcją,
- recall@5 na zestawie kontrolnym działu ≥ próg,
- wszystkie przepisy działu mają aktualną weryfikację.

Następnie włącza się kolejny dział: najpierw cywilny, potem karny, potem zależności między nimi (np. ten sam fakt jako delikt z art. 415 KC i czyn z kodeksu karnego). Poprzednie działy dalej działają w cyklu dziennym.

## 7. Program (kolejka – po zatwierdzeniu algorytmu)

- **Język:** C++20, budowanie przez CMake. Jeden rdzeń, bez WSL.
- **Windows:** natywny program z instalatorem w standardzie Windows (MSI), podpisany.
- **Linux:** kod źródłowy (tar + CMake) oraz pakiety .deb i .rpm. **Bez snap.**
- **Biblioteki** (wszystkie działają natywnie na Windows i Linux):
  - SQLite: dane, przepisy, dziennik,
  - ONNX Runtime: model wektorowy na CPU, opcjonalnie dostawca CUDA,
  - hnswlib lub FAISS-CPU: indeks wektorowy,
  - libcurl: API ELI,
  - Qt albo interfejs w przeglądarce lokalnej (do decyzji).
- **Kolejność prac:**
  1. port silnika skanu i reguł z Pythona z testami 1:1,
  2. kalendarz i art. 115 KC,
  3. anonimizator,
  4. RAG (ONNX + indeks),
  5. cykl dzienny,
  6. sygnały i agregacja,
  7. instalatory.
- Prototyp w Pythonie zostaje jako wzorzec. Każdy test Pythona musi dawać ten sam wynik w C++.
