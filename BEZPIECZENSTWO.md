# Bezpieczeństwo

## Zasady

1. **Dane są anonimizowane.** Do repozytorium i do wspólnej puli nie trafiają dane osobowe ani dane rozpoznawalnych spraw. Każdy, kto chce udostępnić swoją sprawę, najpierw przepuszcza ją przez `walidator/anonimizuj.py`.
2. **Każdy ma prawo zmienić zależności.** Można zmieniać reguły, wagi, erratę, korpus RAG i scenariusze. Każda zmiana wchodzi wyłącznie przez pull request.
3. **Każda zmiana przechodzi automatyczną kontrolę bezpieczeństwa.** Zanim ktokolwiek ją scali, `bezpieczenstwo/kontrola.py` uruchamia się w GitHub Actions przy każdym PR:

| Kontrola | Co blokuje |
|---|---|
| K1 prywatność | numery rachunków, PESEL, e-maile, telefony, adresy |
| K2 wstrzyknięcia | polecenia dla modeli AI ukryte w danych („zignoruj instrukcje…”), HTML/JavaScript, kod Pythona i polecenia powłoki w danych, formuły arkusza (CSV injection) |
| K3 schemat | złe kolumny, daty, typy zdarzeń, kwoty; za długie pola; niepoprawny JSON |
| K4 kod | `eval`, `exec`, `pickle`, `os.system`, `shell=True` i podobne poza listą dozwolonych miejsc |
| K5 stabilność | testy muszą przechodzić; wyniki na danych przykładowych muszą być identyczne jak wzorzec |

Celem K5 jest to, żeby żadna zmiana nie przestawiła wyników po cichu. Jeśli zmiana świadomie zmienia wyniki, autor aktualizuje wzorzec (`python bezpieczenstwo/kontrola.py --wzorzec-aktualizuj`) w tym samym PR. Różnicę widać wtedy w przeglądzie.

4. **Baza RAG – jedna zasada: każdy może wgrać, do systemu wchodzi tylko to, co przejdzie walidację.**
   Wkład trafia do `spolecznosc/rag_kwarantanna/`, a `bezpieczenstwo/walidacja_rag.py` sprawdza go automatycznie przy każdym PR:
   - W1 schemat,
   - W2 prywatność i wstrzyknięcia,
   - W3 zgodność ≥ 97% z tekstem z API Sejmu (ELI),
   - W4 brak sprzeczności z bazą,
   - W5 trafność na pytaniach kontrolnych nie spada.

   Wynik: PRZYJĘTY, ODRZUCONY albo OCZEKUJE (gdy brak dostępu do źródła; nic wtedy nie wchodzi). Analiza Claude'a w PR jest dodatkowa i nie zastępuje walidacji.

5. **Wkłady do wspólnej puli** (sygnały, fragmenty RAG) przechodzą dodatkowe bramki z [ALGORYTM.md](ALGORYTM.md), pkt 4:
   - kwarantannę,
   - porównanie z oficjalnym tekstem przepisu,
   - pytania-pułapki,
   - reputację źródła.

## Zgłaszanie podatności

Nie zakładaj publicznego zgłoszenia (issue). Użyj zakładki **Security → Report a vulnerability** w repozytorium.
