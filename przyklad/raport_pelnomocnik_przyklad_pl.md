> **Przykład syntetyczny (analogia).** Wygenerowany przez `walidator/raport_pelnomocnik.py` z danych syntetycznych w tym folderze (Sprawa A, Sprawa B – sprawy zmyślone, bez prawdziwych osób, kwot i sygnatur). Pokazuje, co dostaje pełnomocnik: co wygląda na nieprawidłowe, jak odporny jest każdy punkt, przepisy do zbadania i przepis przeciwny. Ponowne wygenerowanie: `cd walidator && python raport_pelnomocnik.py --sprawy ../przyklad/sprawy.json --zdarzenia ../przyklad/zdarzenia.csv --dzis 2026-12-07 --lang pl`

# Raport wstępny dla pełnomocnika – 07.12.2026

*Narzędzie wyłącznie pomocnicze dla stron i prawników – nie jest poradą prawną i nie zastępuje prawnika. Jurysdykcja: tylko prawo polskie. Każdy przepis sprawdzić ręcznie.*

Status: POTWIERDZONE W DANYCH = co najmniej jedno ustalenie odporne na usunięcie dowolnego wiersza, każdy wariant założeń i wszystkie scenariusze · PRAWDOPODOBNE = zależy od wskazanego wiersza lub założenia · OTWARTE = brak dokumentu.

## Na co zwrócić uwagę najpierw

### 1. Blokada zwiększona, choć żadna rata nie była zaległa — **POTWIERDZONE W DANYCH** (Liczba: 4; odporne na wszystko: 2)
- **Gdzie:** 09.06.2026 (Sprawa A), 19.06.2026 (Sprawa B), 09.07.2026 (Sprawa A), 19.07.2026 (Sprawa B)
- **Egzekucja:** art. 799 § 1 KPC; art. 889 § 1 KPC; art. 1083 § 4 KPC (kontrprzepis)
- **Cywilne (wskazówka):** art. 36 UKomS
- **Karne (wskazówka):** art. 231 § 1 KK (tylko przy spełnieniu znamion, liczby ich nie wykazują)
- **Zależy od:** 2026-05-09 BLOKADA Sprawa A 601.20; 2026-05-19 BLOKADA Sprawa B 401.20

### 2. Blokada ponad zaległość z kosztami — **POTWIERDZONE W DANYCH** (Liczba: 8; odporne na wszystko: 8)
- **Gdzie:** 09.05.2026 (Sprawa A), 19.05.2026 (Sprawa B), 09.06.2026 (Sprawa A), 19.06.2026 (Sprawa B), 09.07.2026 (Sprawa A), 19.07.2026 (Sprawa B) …
- **Egzekucja:** art. 889 § 1 KPC; art. 799 § 1 KPC; art. 1083 § 4 KPC (kontrprzepis)
- **Cywilne (wskazówka):** art. 36 UKomS; art. 405 KC
- **Karne (wskazówka):** art. 231 § 1 KK

### 3. Pobranie przy braku zaległej raty — **POTWIERDZONE W DANYCH** (Liczba: 2; odporne na wszystko: 2)
- **Gdzie:** 08.04.2026 (Sprawa A), 19.04.2026 (Sprawa B)
- **Egzekucja:** tytuł wykonawczy; art. 799 § 1 KPC
- **Cywilne (wskazówka):** art. 36 UKomS; art. 405 KC
- **Karne (wskazówka):** art. 231 § 1 KK

### 4. Czynność bez zawiadomienia w danych — **POTWIERDZONE W DANYCH** (Liczba: 3; odporne na wszystko: 3)
- **Gdzie:** 20.03.2026 (Sprawa B), 09.05.2026 (Sprawa A), 19.05.2026 (Sprawa B)
- **Egzekucja:** art. 763 § 1 KPC; art. 889 § 1 pkt 2 KPC; art. 767 § 4 KPC
- **Cywilne (wskazówka):** art. 36 UKomS
- **Karne (wskazówka):** —

### 5. Przekazanie wierzycielowi – terminy — **POTWIERDZONE W DANYCH** (Liczba: 10; odporne na wszystko: 4)
- **Gdzie:** 14.03.2026 (Sprawa A), 25.03.2026–16.07.2026 (Sprawa B), 05.04.2026 (Sprawa A), 08.04.2026 (Sprawa A), 04.05.2026 (Sprawa A), 06.06.2026 (Sprawa A) …
- **Egzekucja:** art. 31 ust. 1–2 UKomS
- **Cywilne (wskazówka):** art. 36 UKomS
- **Karne (wskazówka):** —
- **Zależy od:** 6/10 nie we wszystkich 54 scenariuszach (opłata, wydatki, podział przelewów, wykładnia wymagalności)

### 6. Zajęcie przed wymagalnością raty — **PRAWDOPODOBNE** (Liczba: 1; odporne na wszystko: 0)
- **Gdzie:** 20.03.2026 (Sprawa B)
- **Egzekucja:** art. 111 § 1 KC; art. 115 KC; art. 799 § 1 KPC; art. 1083 § 4 KPC (kontrprzepis)
- **Cywilne (wskazówka):** art. 36 UKomS; art. 415 KC
- **Karne (wskazówka):** art. 231 § 1 KK
- **Zależy od:** 1/1 nie we wszystkich 54 scenariuszach (opłata, wydatki, podział przelewów, wykładnia wymagalności)

### 7. Rata pokryta wpłatą, mimo to pobrana — **PRAWDOPODOBNE** (Liczba: 2; odporne na wszystko: 0)
- **Gdzie:** 05.04.2026 (Sprawa A), 15.04.2026 (Sprawa B)
- **Egzekucja:** art. 457 KC; art. 799 § 1 KPC
- **Cywilne (wskazówka):** art. 405 KC
- **Karne (wskazówka):** —
- **Zależy od:** 2026-04-08 POBRANIE Sprawa A 601.20; 2026-04-19 POBRANIE Sprawa B 401.20

### 8. Brak ograniczenia po dacie wiedzy organu — **PRAWDOPODOBNE** (Liczba: 2; odporne na wszystko: 0)
- **Gdzie:** 09.09.2026 (Sprawa A), 19.09.2026 (Sprawa B)
- **Egzekucja:** art. 222 UKomS
- **Cywilne (wskazówka):** art. 36 UKomS
- **Karne (wskazówka):** art. 231 § 1 KK (tylko przy spełnieniu znamion, liczby ich nie wykazują)
- **Zależy od:** knowledge date +30 days

## Wzorce graniczne

6/6 stanów blokady nie da się wyjaśnić żadnym założeniem kosztowym (zaległość = 0 lub margines > 100%).

## Asymetria

6/6 odchyleń w jednym kierunku, test znaków p = 0.0312. Przyczyna systemowa, nie zamiar.

## Dokumenty, które rozstrzygną punkty OTWARTE

- wniosek egzekucyjny i tytuł (raty sprzed pierwszej egzekwowanej?)
- karta rozliczeniowa (koszty, księgowanie wpłat)
- wyciąg wierzyciela (daty przekazań)
- akta: dowody wysyłki zawiadomień
- zrzuty blokad po ostatnim w danych

*Przepisy cywilne i karne to wskazówki do zbadania, nie ustalenia: wymagają szkody, winy lub zamiaru, których same liczby nie wykazują.*

---
*Report a remark (uwaga) – we check every one: https://github.com/yrh/legal-prediction/issues/new?template=remark.yml*