# Założenia, znane błędy i ograniczenia (stan faktyczny)

Projekt jest otwarty, więc ograniczenia są tylko takie, które da się uzasadnić. Poniżej jest opisane, jak jest, a nie jak ma być.

## Jak powstaje projekt
- Kod, testy i dokumentację pisze **Claude (AI, Anthropic)** w wielu osobnych sesjach, które uruchamia opiekun. Każda sesja zaczyna bez pamięci poprzednich. Ciągłość zapewnia samo repozytorium: kod, testy, dziennik zmian wyników.
- W tle nie działa żaden stały proces. Nic nie uczy się samo między sesjami.
- Opiekun (**yrh**) dostarcza dane z jednej realnej sprawy (zanonimizowane), wymagania i weryfikację. Zatwierdza też każdą publikację.
- Każdy commit ma autora (Claude) i zatwierdzającego (yrh).

## Założenia projektu
1. Fakt (dane i arytmetyka) jest oddzielony od tezy (fakt, przepis i kontrprzepis). Narzędzie nie wydaje werdyktów.
2. Terminy liczone są według art. 111 § 1 i art. 115 KC. Rata płatna „do X” jest zaległa od X+1, a sobota lub święto przesuwa koniec terminu.
3. Dane użytkownika zostają na jego komputerze. Udostępnia się je tylko po anonimizacji.
4. Każdy może zmienić reguły i zależności. Każda zmiana przechodzi kontrolę K1–K5, a zmiana wyników musi być wpisana do jawnego dziennika.
5. Baza wiedzy prawnej przyjmuje tylko tekst zgodny z oficjalnym źródłem (API Sejmu, ELI).
6. Docelowo projekt ma działać w modelu rozproszonym: bez centralnego serwera, z anonimowymi sygnałami.
7. Zasada komunikacji: lepiej powiedzieć mniej, niż jest faktycznie.

## Gdzie projekt dziś się myli albo czego nie potrafi
| Obszar | Stan faktyczny |
|---|---|
| Dane | Reguły sprawdzono na **jednej** realnej sprawie (alimenty, dwa tytuły) i na danych syntetycznych. Nie wiadomo, jak trafiają w innych sprawach. |
| Kalibracja społecznościowa | Opisana i częściowo zaprogramowana (eksport/import ocen). Nie ma jeszcze danych. Liczba głosów nie rozstrzyga, co mówi prawo; rozstrzyga przepis i sąd. Głosy będą przekrzywione, bo dane wgrają głównie osoby niezadowolone z egzekucji. |
| Statystyka | Test t przy 3–6 obserwacjach słabo rozróżnia. Najmocniejsze dowody to arytmetyka (kwoty stałe co do grosza), a nie p-wartości. |
| Samouczenie i burza mózgów | Tylko w projekcie (ALGORYTM.md). Bez kodu. |
| Podpisane sygnały, ID uczestnika, agregacja | Tylko w projekcie. Bez kodu. |
| Weryfikacja przepisów | Korpus w repozytorium to **skróty testowe**. Pełne teksty pobiera `rag_prawo.py ingest` z API Sejmu. Wyniki „odczytu” z API mogą wymagać sprawdzenia w Dzienniku Ustaw. |
| Koszty komornicze | Narzędzie przyjmuje bufor 10% (art. 27 UKK). Faktyczne koszty zna tylko karta rozliczeniowa. |
| Dane wejściowe | Wynik jest tak dobry, jak dane wpisane przez użytkownika. Błąd w wyciągu oznacza błąd w wyniku. |
| Zakres | Na razie tylko egzekucja komornicza (alimenty). Prawo cywilne i karne to plan, a każdy dział to osobny, duży projekt. |
| Program C++ | Zaczęty: przeniesiony jest tylko kalendarz terminów, test 1:1 z Pythonem na 5 844 dniach, budowanie na Linuksie i Windowsie w CI. Reguły i instalatory to wciąż plan. |

## Ograniczenia, które zostają (z uzasadnieniem)
- **Brak danych osobowych w repozytorium**: ochrona ludzi, RODO.
- **Kontrola K1–K5 każdej zmiany**: chroni przed wstrzyknięciami i cichą zmianą wyników.
- **Publikacja pod nazwiskiem opiekuna wymaga jego potwierdzenia**: to jego nazwisko.
- **Narzędzie nie wydaje werdyktów**: nie jest sądem ani pełnomocnikiem.

Poza tym żadnych ograniczeń: kod, reguły, dane przykładowe, dziennik wyników i błędy są jawne.
