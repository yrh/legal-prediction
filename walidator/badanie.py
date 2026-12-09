#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
badanie.py – tryb „dąż do wyniku”: każda anomalia jest badana aż do stanu końcowego.

Dla każdej anomalii program:
  1. stawia hipotezy niewinne (H0) – zwykłe wyjaśnienia (koszty, druga sprawa, termin wg art. 115 KC, …)
     i próbuje każdą z nich OBALIĆ na danych,
  2. liczy test t-Studenta tam, gdzie są serie liczb (SciPy; jeśli jest GNU Octave – liczy drugi raz i porównuje),
  3. kończy w jednym ze stanów:
       POTWIERDZONA  – wszystkie H0 obalone na danych (fakt odporny); teza = przepis z reguły
       WYJAŚNIONA    – któraś H0 się utrzymała (anomalia ma zwykłe wyjaśnienie)
       OTWARTA       – H0 nie da się obalić bez dokumentu; podany jest dokument, który rozstrzygnie
  4. powtarza rundę do 5 razy i kończy, gdy stan się nie zmienia. Uczciwie: rundy NIE przekazują sobie wyników
     (każda liczy od nowa na tych samych danych), więc w praktyce kończy się po 2. rundzie – to kontrola
     powtarzalności, nie uczenie się. Pętla z informacją zwrotną to wnioski.py + omylnosc.py.

Użycie:
  python badanie.py [--sprawy sprawy.json] [--zdarzenia zdarzenia.csv] [--dzis RRRR-MM-DD] [--out badanie.md]
"""
import argparse, json, shutil, subprocess, sys, datetime as dt
from collections import defaultdict
from decimal import Decimal as D

import walidator_egzekucji as W

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ALFA = 0.05
P_ANOMALIA = 0.35      # próg odwróconych wag (ALGORITHM.md, 2.4)
GORA = 0.15            # odsetek najrzadszych sygnałów na górze


# --------------------------------------------------------------------------- statystyka
def t_1(x, mu=0.0):
    """test t-Studenta jednej próby; zwraca (n, średnia, s, t, p, ci95) albo None"""
    import math
    from scipy import stats
    stala = len(set(x)) == 1          # porównanie dokładne (Decimal) – bez błędów zmiennoprzecinkowych
    x = [float(v) for v in x]
    n = len(x)
    if n < 2:
        return None
    m = sum(x) / n
    s = (sum((v - m) ** 2 for v in x) / (n - 1)) ** 0.5
    if stala or s < 1e-9:
        return dict(n=n, m=m, s=0.0, t=math.inf if m != mu else 0.0, p=0.0 if m != mu else 1.0,
                    ci=(m, m), uwaga="zerowa wariancja – wartość stała co do grosza (wynik deterministyczny)")
    r = stats.ttest_1samp(x, mu)
    h = stats.t.ppf(1 - ALFA / 2, n - 1) * s / n ** 0.5
    return dict(n=n, m=m, s=s, t=float(r.statistic), p=float(r.pvalue), ci=(m - h, m + h), uwaga="")


def t_welch(a, b):
    from scipy import stats
    a, b = [float(v) for v in a], [float(v) for v in b]
    if len(a) < 2 or len(b) < 2:
        return None
    r = stats.ttest_ind(a, b, equal_var=False)
    return dict(na=len(a), nb=len(b), ma=sum(a) / len(a), mb=sum(b) / len(b), t=float(r.statistic), p=float(r.pvalue))


def octave_p(x, mu):
    """drugie liczenie w GNU Octave (pakiet statistics); None gdy brak Octave"""
    oc = shutil.which("octave") or shutil.which("octave-cli")
    if not oc:
        return None
    v = " ".join(repr(float(e)) for e in x)
    try:
        out = subprocess.run([oc, "--no-gui", "-q", "--eval",
                              f"pkg load statistics; [h,p]=ttest([{v}],{float(mu)}); printf('%.12g', p)"],
                             capture_output=True, text=True, timeout=60).stdout.strip().splitlines()
        return float(out[-1]) if out else None
    except Exception:
        return None


def opis_t(r, jedn="zł"):
    if r is None:
        return "za mało obserwacji do testu t (n < 2)"
    if r.get("uwaga"):
        return f"n={r['n']}, wartość {r['m']:.2f} {jedn} w każdej obserwacji – {r['uwaga']}"
    return (f"n={r['n']}, średnia {r['m']:.2f} {jedn}, s={r['s']:.2f}, t={r['t']:.2f}, p={r['p']:.4f}, "
            f"95% CI [{r['ci'][0]:.2f}; {r['ci'][1]:.2f}] – " + ("istotne (p < 0,05)" if r["p"] < ALFA else "nieistotne"))


# --------------------------------------------------------------------------- badacz
class Badanie:
    def __init__(self, w):
        self.w = w
        self.wyniki = []          # dict: id, sprawa, data, co, hipotezy[(H, stan, dowód)], test, stan, rozstrzygnie, przepis
        self.zgodnosc_octave = []

    # pomocnicze
    def laczne_saldo(self, dzien):
        return sum((self.w.saldo_rano(s, dzien) for s in self.w.sprawy), D(0))

    def snaps(self, sid):
        return sorted({z.data for z in self.w.zd if z.typ == "BLOKADA" and z.sprawa == sid})

    def blokada(self, sid, d_):
        return sum((z.kwota for z in self.w.zd if z.typ == "BLOKADA" and z.sprawa == sid and z.data == d_), D(0))

    def dodaj(self, **k):
        self.wyniki.append(k)

    # --- anomalia 1: pobranie przy braku zaległości (R3)
    def pobrania_bez_zaleglosci(self):
        for x in self.w.u:
            if x["regula"] != "R3" or "przy braku zaległej" not in x["fakt"]:
                continue
            sid, dzien = x["sprawa"], W.d("-".join(reversed(x["data"].split("."))))
            z = next((e for e in self.w.zd if e.nr == x.get("nr")), None)
            # same balance as rule R3 (including earlier rows of the same day), not the morning balance
            sal = self.w.saldo(sid, dzien, bez=z) if z is not None else self.w.saldo_rano(sid, dzien)
            nad = -sal
            koszty = (self.w.sprawy[sid].rata * self.w.koszt_proc).quantize(D("0.01"))
            laczne = self.laczne_saldo(dzien)
            H = []
            H.append(("H0a: pobranie pokrywa koszty egzekucji",
                      "OBALONA" if nad > koszty else "UTRZYMANA",
                      f"nadpłata przed pobraniem {W.zl(nad)} vs koszty od raty (bufor {int(self.w.koszt_proc*100)}%) {W.zl(koszty)}"))
            H.append(("H0b: zaległość w drugiej sprawie (przeksięgowanie)",
                      "OBALONA" if laczne <= 0 else "UTRZYMANA",
                      f"łączne saldo obu spraw tego dnia: {'nadpłata ' + W.zl(-laczne) if laczne <= 0 else 'zaległość ' + W.zl(laczne)}"))
            H.append(("H0c: rata już wymagalna (art. 111 § 1, art. 115 KC)", "OBALONA",
                      "saldo liczone z końcem terminu wg art. 111 § 1 i art. 115 KC – rata jeszcze niewymagalna"))
            H.append(("H0d: zaległość sprzed egzekucji (nieznana)", "NIE DO OBALENIA",
                      "zależy od karty rozliczeniowej / wniosku wierzyciela"))
            self.zamknij("pobranie przy braku zaległości", sid, x["data"], x["fakt"], H, None,
                         "karta rozliczeniowa (czy przed egzekucją była zaległość)", "R3: tytuł wykonawczy; art. 799 § 1 KPC")

    # --- anomalia 2: zajęcie przed wymagalnością (R4)
    def zajecia_przed_wymagalnoscia(self):
        for x in self.w.u:
            if x["regula"] != "R4":
                continue
            sid, dzien = x["sprawa"], W.d("-".join(reversed(x["data"].split("."))))
            inne = [s for s in self.w.sprawy if s != sid and self.w.saldo_rano(s, dzien) > 0]
            H = [("H0a: rata wymagalna tego dnia", "OBALONA", x["fakt"].split("); ", 1)[-1]),
                 ("H0b: zaległość w innej sprawie uzasadnia to zajęcie",
                  "OBALONA" if not inne else "NIE DO OBALENIA",
                  ("brak zaległości w innych sprawach" if not inne else
                   f"zaległość w {', '.join(inne)} – ale to osobny tytuł; zajęcie w {sid} wymaga zaległości w {sid}")),
                 ("H0c: tytuł obejmuje zaległe alimenty sprzed pierwszej raty", "NIE DO OBALENIA",
                  "treść tytułu / wniosku wierzyciela")]
            self.zamknij("zajęcie przed wymagalnością", sid, x["data"], x["fakt"], H, None,
                         "tytuł wykonawczy i wniosek egzekucyjny (czy obejmują raty sprzed pierwszej raty)",
                         "R4: art. 111 § 1, art. 115 KC; tytuł wykonawczy; por. art. 1083 § 4 KPC")

    # --- anomalia 3: przyrosty zajęcia – stała kwota? (A1) + test t
    def przyrosty(self):
        for sid, sp in self.w.sprawy.items():
            ds = self.snaps(sid)
            dop = []
            for d0, d1 in zip(ds, ds[1:]):
                pob = sum((z.kwota for z in self.w.zd if z.typ == "POBRANIE" and z.sprawa == sid and d0 < z.data <= d1), D(0))
                v = self.blokada(sid, d1) - self.blokada(sid, d0) + pob
                if v > 0:
                    n = max(1, round(v / sp.rata))
                    dop.append(v / n)
            if len(dop) < 2:
                continue
            odch = [v - sp.rata for v in dop]
            r = t_1(odch, 0)
            self.porownaj_octave(odch, 0)
            H = [("H0a: przyrost = rata", "OBALONA" if r and r["p"] < ALFA else "UTRZYMANA", opis_t(r)),
                 ("H0b: przyrost wyliczany z salda (zmienny)", "OBALONA" if r and r["s"] < 0.01 else "UTRZYMANA",
                  f"odchylenie standardowe przyrostów {r['s']:.2f} zł" if r else "")]
            if r and r["s"] >= 0.01 and len(odch) >= 3:
                # dążenie do wyniku: czy zmienność daje JEDNA obserwacja? (wynik pomocniczy – nie zmienia stanu na POTWIERDZONA)
                k = max(range(len(odch)), key=lambda i: abs(odch[i] - sorted(odch)[len(odch) // 2]))
                reszta = odch[:k] + odch[k + 1:]
                r2 = t_1(reszta, 0)
                if r2 and len(set(reszta)) == 1 and reszta[0] != 0:
                    H.append(("H0c: zmienność ma wiele źródeł (nie jedna obserwacja odstająca)", "NIE DO OBALENIA",
                              f"bez przyrostu {W.zl(dop[k])} pozostałe {len(reszta)} = rata + {W.zl(reszta[0])} co do grosza; "
                              f"skąd {W.zl(dop[k])} – wyjaśni karta"))
            self.zamknij("stały przyrost zajęcia ponad ratę", sid, f"{W.pl(ds[0])}–{W.pl(ds[-1])}",
                         f"{len(dop)} przyrostów na ratę: {', '.join(W.zl(v) for v in dop)}", H, r,
                         "karta rozliczeniowa (z czego końcówka ponad ratę)", "art. 889 § 1 pkt 1 KPC; art. 27 UKK")

    # --- anomalia 4: nadmiar blokady przed i po dacie wiedzy (Welch)
    def nadmiar_po_wiedzy(self):
        if not self.w.wiedza:
            return
        for sid, sp in self.w.sprawy.items():
            a, b = [], []
            for d_ in self.snaps(sid):
                sal = max(self.w.saldo_rano(sid, d_), D(0))
                nad = self.blokada(sid, d_) - sal * (1 + self.w.koszt_proc)
                (b if d_ > self.w.wiedza else a).append(nad)     # same boundary as R7: strictly after
            r = t_welch(a, b)
            r1 = t_1(b, 0)
            H = [("H0a: po dacie wiedzy nadmiar zniknął (zajęcie ograniczono)",
                  "OBALONA" if b and min(b) > 0 else ("UTRZYMANA" if b else "NIE DO OBALENIA"),
                  f"nadmiar po {W.pl(self.w.wiedza)}: {', '.join(W.zl(v) for v in b) or 'brak zrzutów'}"),
                 ("H0b: nadmiar = 0 po dacie wiedzy (test t jednej próby)",
                  "OBALONA" if r1 and r1["p"] < ALFA else ("NIE DO OBALENIA" if r1 is None else "UTRZYMANA"), opis_t(r1)),
                 ("H0c: po dacie wiedzy nadmiar mniejszy niż przed (Welch)",
                  "NIE DO OBALENIA" if r is None else ("OBALONA" if r["mb"] >= r["ma"] else "UTRZYMANA"),
                  "za mało zrzutów przed/po" if r is None else
                  f"średnio przed {r['ma']:.2f} zł (n={r['na']}), po {r['mb']:.2f} zł (n={r['nb']}), t={r['t']:.2f}, p={r['p']:.4f}")]
            self.zamknij("nadmiar zajęcia po dacie wiedzy", sid, f"od {W.pl(self.w.wiedza)}",
                         f"zrzutów przed: {len(a)}, po: {len(b)}", H, r1,
                         "kolejne zrzuty blokad (zmiana = ograniczenie)", "art. 799 § 1 KPC; art. 222 UKomS")

    # --- asymmetry: direction of deviations (sign test on distinct states)
    def asymetria(self):
        """Counts in which direction the freezes deviate from arrears + costs.
        Random errors go both ways; one-directional deviations indicate a systematic cause.
        Only distinct states are counted (one freeze persisting across snapshots = one state).
        This is a statistical FACT; it says nothing about intent."""
        from scipy import stats
        wynik = []
        for sid in self.w.sprawy:
            stany = []
            for d_ in self.snaps(sid):
                sal = max(self.w.saldo_rano(sid, d_), D(0))
                v = self.blokada(sid, d_) - sal * (1 + self.w.koszt_proc)
                if v != 0 and (not stany or stany[-1] != v):
                    stany.append(v)
            plus, minus = sum(1 for v in stany if v > 0), sum(1 for v in stany if v < 0)
            n = plus + minus
            if n == 0:
                continue
            p = float(stats.binomtest(max(plus, minus), n, 0.5, alternative="two-sided").pvalue)
            wynik.append(dict(sprawa=sid, stany=n, powyzej=plus, ponizej=minus, p=p,
                              kierunek="against the debtor" if plus > minus else ("in the debtor's favour" if minus > plus else "balanced")))
        if len(wynik) > 1:
            P_, M_ = sum(x["powyzej"] for x in wynik), sum(x["ponizej"] for x in wynik)
            p = float(stats.binomtest(max(P_, M_), P_ + M_, 0.5, alternative="two-sided").pvalue)
            wynik.append(dict(sprawa="ALL CASES", stany=P_ + M_, powyzej=P_, ponizej=M_, p=p,
                              kierunek="against the debtor" if P_ > M_ else ("in the debtor's favour" if M_ > P_ else "balanced")))
        self.asym = wynik
        return wynik

    # --- boundary patterns: how big a margin would the other side need?
    def granice(self):
        """For every distinct freeze state: the cost margin (as % of arrears) that would be needed to
        explain the freeze. Arrears = 0 means no margin can explain it (invariant to the cost assumption).
        Same idea for deductions: a deduction on a day with no arrears is invariant to any cost buffer."""
        out = []
        for sid in self.w.sprawy:
            prev = None
            for d_ in self.snaps(sid):
                b = self.blokada(sid, d_)
                sal = max(self.w.saldo_rano(sid, d_), D(0))
                if (b, sal) == prev:
                    continue
                prev = (b, sal)
                if b <= 0:
                    continue
                if sal == 0:
                    potrzebny = None   # infinite – no cost margin explains it
                else:
                    potrzebny = float((b / sal - 1) * 100)
                out.append(dict(sprawa=sid, data=W.pl(d_), blokada=b, zaleglosc=sal, margines=potrzebny,
                                niezmiennik=potrzebny is None or potrzebny > 100))
        self.gran = out
        return out

    # --- zamknięcie: stan końcowy
    def zamknij(self, co, sid, data, fakt, H, test, rozstrzygnie, przepis):
        stany = [h[1] for h in H]
        if "UTRZYMANA" in stany and "NIE DO OBALENIA" in stany and H[-1][1] == "NIE DO OBALENIA" and H[-1][0].startswith("H0c: zmienność"):
            stan = "OTWARTA"
        elif "UTRZYMANA" in stany:
            stan = "WYJAŚNIONA"
        elif "NIE DO OBALENIA" in stany:
            stan = "OTWARTA"
        else:
            stan = "POTWIERDZONA"
        self.dodaj(co=co, sprawa=sid, data=data, fakt=fakt, H=H, test=test, stan=stan,
                   rozstrzygnie=rozstrzygnie if stan == "OTWARTA" else "", przepis=przepis)

    def porownaj_octave(self, x, mu):
        r = t_1(x, mu)
        if r is None or r.get("uwaga"):
            return
        po = octave_p(x, mu)
        if po is not None:
            self.zgodnosc_octave.append((r["p"], po, abs(r["p"] - po) < 1e-6))

    # --- pętla „dąż do wyniku”
    def run(self, rundy=5):
        poprzedni = None
        for i in range(1, rundy + 1):
            self.wyniki = []
            self.pobrania_bez_zaleglosci()
            self.zajecia_przed_wymagalnoscia()
            self.przyrosty()
            self.nadmiar_po_wiedzy()
            self.asymetria()
            self.granice()
            stan = [(x["co"], x["sprawa"], x["data"], x["stan"]) for x in self.wyniki]
            if stan == poprzedni:
                self.rundy = i
                break
            poprzedni = stan
        else:
            self.rundy = rundy
        # odwrócone wagi: rzadkość stanu w tym zbiorze → góra raportu
        licz = defaultdict(int)
        for x in self.wyniki:
            licz[x["co"]] += 1
        n = len(self.wyniki) or 1
        for x in self.wyniki:
            x["P"] = licz[x["co"]] / n
            x["anomalia"] = x["P"] <= P_ANOMALIA
        self.wyniki.sort(key=lambda x: (x["P"], x["co"], x["data"]))
        return self.wyniki


def raport(b):
    w = b.wyniki
    L = ["# Badanie anomalii – tryb „dąż do wyniku”", "",
         "*Only an aid for parties and lawyers – not legal advice; check every finding with a lawyer. Jurisdiction: Polish law only.*", "",
         f"Rund: {b.rundy} (stop, gdy stan się nie zmienia). Próg anomalii P ≤ {P_ANOMALIA}; na górze {int(GORA*100)}% najrzadszych.", ""]
    if b.zgodnosc_octave:
        ok = all(z[2] for z in b.zgodnosc_octave)
        L.append(f"Test t policzony drugi raz w GNU Octave: {len(b.zgodnosc_octave)} testów, zgodność {'pełna' if ok else 'BRAK – sprawdź'}.")
        L.append("")
    if getattr(b, "asym", None):
        L += ["## Asymmetry – direction of deviations (statistical fact, not a claim of intent)", "",
              "| Case | Distinct states | Above arrears+costs | Below | Sign test p (two-sided) | Direction |", "|---|---|---|---|---|---|"]
        for a in b.asym:
            L.append(f"| {a['sprawa']} | {a['stany']} | {a['powyzej']} | {a['ponizej']} | {a['p']:.4f} | {a['kierunek']} |")
        L += ["", "Random errors go both ways. One-directional deviations point to a systematic cause "
              "(e.g. a formula that ignores payments). Intent cannot be read from numbers and is not needed for a complaint.", ""]
    if getattr(b, "gran", None):
        L += ["## Boundary patterns – margin the other side would need", "",
              "| Case | From | Freeze | Arrears | Cost margin needed to explain it | Invariant to cost assumption |", "|---|---|---|---|---|---|"]
        for g in b.gran:
            m = "none possible (arrears = 0)" if g["margines"] is None else f"{g['margines']:.0f}%"
            L.append(f"| {g['sprawa']} | {g['data']} | {W.zl(g['blokada'])} | {W.zl(g['zaleglosc'])} | {m} | {'YES' if g['niezmiennik'] else 'no'} |")
        L += ["", "A finding is invariant when no realistic cost assumption (up to 100% of arrears) can explain it. "
              "Arrears = 0 means any percentage of zero is zero.", ""]
    ile = defaultdict(int)
    for x in w:
        ile[x["stan"]] += 1
    L += ["| Stan | Liczba |", "|---|---|"] + [f"| {k} | {v} |" for k, v in sorted(ile.items())] + [""]
    gora = max(1, round(len(w) * GORA)) if w else 0
    for i, x in enumerate(w):
        if i == 0:
            L.append("## Na górze – najrzadsze")
        if i == gora:
            L.append("## Pozostałe")
        L.append(f"### {x['stan']} – {x['co']} ({x['sprawa']}, {x['data']})  · P={x['P']:.2f}{' · ANOMALIA' if x['anomalia'] else ''}")
        L.append(f"**FAKT:** {x['fakt']}  ")
        L.append(f"**TEZA (do oceny):** {x['przepis']}")
        L.append("")
        L.append("| Hipoteza niewinna | Wynik | Dowód |")
        L.append("|---|---|---|")
        for h, s, dow in x["H"]:
            L.append(f"| {h} | {s} | {dow} |")
        if x["rozstrzygnie"]:
            L.append(f"\n*Rozstrzygnie:* {x['rozstrzygnie']}")
        L.append("")
    L += ["", "---", "*Report a remark (uwaga) – we check every one: https://github.com/yrh/legal-prediction/issues/new?template=remark.yml*"]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sprawy", default="sprawy.json"); ap.add_argument("--zdarzenia", default="zdarzenia.csv")
    ap.add_argument("--dzis", default=dt.date.today().isoformat()); ap.add_argument("--out")
    a = ap.parse_args(argv)
    cfg, s, z = W.wczytaj(a.sprawy, a.zdarzenia)
    w = W.Walidator(cfg, s, z, W.d(a.dzis)); w.run()
    b = Badanie(w); b.run()
    txt = raport(b)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(txt)
    else:
        print(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
