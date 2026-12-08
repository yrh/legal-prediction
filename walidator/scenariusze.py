#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scenariusze.py — puszcza te same dane przez wiele założeń i pokazuje, które ustalenia
walidatora są ODPORNE (wychodzą w każdym scenariuszu), a które ZALEŻĄ od założeń.

Założenia, które zmieniamy (bo bez karty rozliczeniowej ich nie znamy):
  - opłata: ile z każdego wpływu idzie na opłatę, a nie na raty
      (0%; 3% od Twoich wpłat i 10% od pobrań – art. 27 ust. 2 i 1 UKK; 10% od wszystkiego)
  - wydatki komornika: dodatkowy koszt co miesiąc w każdej sprawie (0 / 20 / 50 zł)
  - podział przelewów oznaczonych w zrodlo jako „wspólny” między sprawy (pół na pół / całość na pierwszą / całość na drugą sprawę)
  - wymagalność: rata zaległa od dnia po terminie (zgodnie z tytułem) albo już w dniu terminu (wariant najgorszy dla Ciebie)

Użycie:
  python scenariusze.py --sprawy sprawy.json --zdarzenia zdarzenia.csv --dzis 2026-12-07 --out scenariusze.md
"""
import argparse, copy, itertools, sys, datetime as dt
from decimal import Decimal as D
from collections import defaultdict
import walidator_egzekucji as W

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

Q = D("0.01")


class Scen:
    def __init__(self, nazwa, fee_wpl, fee_pob, wydatki, podzial, w_dniu, start=False):
        self.nazwa, self.fee_wpl, self.fee_pob, self.start = nazwa, D(fee_wpl), D(fee_pob), start
        self.wydatki, self.podzial, self.w_dniu = D(wydatki), podzial, w_dniu


class SW(W.Walidator):
    """Walidator z parametrami scenariusza."""
    def __init__(self, cfg, sprawy, zd, dzis, sc):
        super().__init__(cfg, sprawy, zd, dzis)
        self.sc = sc
        self.koszt_proc = D(0)          # koszty liczone jawnie w scenariuszu, nie buforem

    def st(self, sid):
        return D(str(self.cfg['sprawy'][sid].get('nadplata_scenariusz', 0))) if self.sc.start else D(0)

    def zaliczone(self, z):
        f = self.sc.fee_wpl if z.typ == "WPLATA" else self.sc.fee_pob
        return (z.kwota / (1 + f)).quantize(Q)

    def nalezne(self, sid, dzien):
        sp = self.sprawy[sid]
        ter = sp.terminy(dzien)
        zal = [t for t in ter if (t <= dzien if self.sc.w_dniu else t < dzien)]
        return sp.rata * len(zal) + self.sc.wydatki * len(ter)

    def wplywy_przed(self, sid, dzien, wlacznie=False, bez=None):
        return sum((self.zaliczone(z) for z in self.zd if z.sprawa == sid and z.typ in ("WPLATA", "POBRANIE")
                    and z is not bez and (z.data < dzien or (wlacznie and z.data == dzien))), D(0))

    def saldo(self, sid, dzien, bez=None):
        wp = D(0)
        for z in self.zd:
            if z is bez:
                break
            if z.sprawa == sid and z.typ in ("WPLATA", "POBRANIE") and z.data <= dzien:
                wp += self.zaliczone(z)
        return self.nalezne(sid, dzien) - wp - self.st(sid)

    def saldo_rano(self, sid, dzien):
        return self.nalezne(sid, dzien) - self.wplywy_przed(sid, dzien) - self.st(sid)


def przydziel(zd, tryb):
    """Przelewy wspólne (oznaczone 'wspólny', 'połowa z …' albo 'część z …') w parach tego samego dnia: podział z danych albo całość na jedną sprawę."""
    if tryb == "pol":
        return zd
    out = []
    pary = defaultdict(list)
    for z in zd:
        # a shared transfer is any own payment split between cases in the data: "wspólny", "połowa z …", "część z …"
        # ("część z" was missing until 08.12.2026 – a shared transfer marked that way was never re-split by the scenarios)
        if z.typ == "WPLATA" and any(m in z.zrodlo for m in ("wspólny", "połowa", "część z")):
            pary[z.data].append(z)
    nazwy = sorted({z.sprawa for z in zd if z.sprawa})
    cel = nazwy[0] if tryb == "6" else nazwy[-1]
    pominiete = set()
    for d_, lst in pary.items():
        if len(lst) == 2:
            nowa = copy.copy(lst[0]); nowa.sprawa = cel; nowa.kwota = lst[0].kwota + lst[1].kwota
            nowa.zrodlo = lst[0].zrodlo + f" [scenariusz: całość na {cel}]"
            out.append(nowa); pominiete.update(id(x) for x in lst)
    out += [z for z in zd if id(z) not in pominiete]
    out.sort(key=lambda z: (z.data, z.nr))
    return out


def scenariusze():
    opl = [("bez opłaty", "0", "0"), ("3% wpłaty / 10% pobrania", "0.03", "0.10"), ("10% od wszystkiego", "0.10", "0.10")]
    wyd = ["0", "20", "50"]
    pod = [("pol", "pół na pół"), ("6", "przelew wspólny → pierwsza sprawa"), ("7", "przelew wspólny → druga sprawa")]
    wym = [(False, "zaległa od dnia po terminie"), (True, "zaległa już w dniu terminu")]
    sta = [(False, "")]  # nadpłaty sprzed egzekucji pominięte na życzenie (płatności ponad obowiązek)
    out = []
    for (on, fw, fp), w, (pk, pn), (wd, wn), (stt, stn) in itertools.product(opl, wyd, pod, wym, sta):
        out.append(Scen(f"{on}; wydatki {w} zł/mies.; {pn}; {wn}", fw, fp, w, pk, wd, stt))
    return out


def odpornosc(cfg, sprawy, zd0, dzis):
    """number of scenarios (out of all) in which each finding (rule, date, case) appears"""
    SC = scenariusze()
    licz = defaultdict(int)
    for sc in SC:
        w = SW(cfg, sprawy, przydziel(zd0, sc.podzial), dzis, sc)
        for x in w.run():
            if x["status"] in ("DO_OCENY", "NARUSZENIE"):
                licz[klucz(x)] += 1
    return licz, len(SC)


def klucz(u):
    """Tożsamość ustalenia niezależna od kwot – reguła, data, sprawa."""
    return (u["regula"], u["data"], u["sprawa"])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sprawy", default="sprawy.json")
    ap.add_argument("--zdarzenia", default="zdarzenia.csv")
    ap.add_argument("--dzis", default=dt.date.today().isoformat())
    ap.add_argument("--out", default="scenariusze.md")
    a = ap.parse_args(argv)
    cfg, sprawy, zd0 = W.wczytaj(a.sprawy, a.zdarzenia)
    dzis = W.d(a.dzis)
    SC = scenariusze()
    wyniki = []
    licz = defaultdict(int)
    for sc in SC:
        zd = przydziel(zd0, sc.podzial)
        w = SW(cfg, sprawy, zd, dzis, sc)
        u = [x for x in w.run() if x["status"] in ("DO_OCENY", "NARUSZENIE")]
        keys = {klucz(x) for x in u}
        for k in keys:
            licz[k] += 1
        sal = {sid: w.saldo(sid, dzis) for sid in sprawy}
        maxzal = {sid: max([w.saldo(sid, z.data) for z in zd if z.sprawa == sid] + [D(0)]) for sid in sprawy}
        blk = defaultdict(D)
        last = max((z.data for z in zd if z.typ == "BLOKADA"), default=None)
        for z in zd:
            if z.typ == "BLOKADA" and z.data == last:
                blk[z.sprawa] += z.kwota
        r3 = sum(1 for x in u if x["regula"] == "R3" and "przy braku zaległej" in x["fakt"])
        r3p = sum(1 for x in u if x["regula"] == "R3" and "ponad zaległość" in x["fakt"])
        wyniki.append(dict(sc=sc, sal=sal, maxzal=maxzal, blk=blk, r3=r3, r3p=r3p,
                           r8=sum(1 for x in u if x["regula"] == "R8"),
                           r2=sum(1 for x in u if x["regula"] == "R2"), r4=sum(1 for x in u if x["regula"] == "R4"),
                           r7=sum(1 for x in u if x["regula"] == "R7"), u=u))
    n = len(SC)
    # --- raport
    L = [f"# Analiza scenariuszowa – stan na {W.pl(dzis)}", "",
         f"Te same dane przeliczone w {n} scenariuszach (3 warianty opłaty × 3 poziomy wydatków × 3 podziały przelewów × 2 wykładnie wymagalności). "
         "Ustalenie ODPORNE pojawia się we wszystkich scenariuszach – nie da się go podważyć żadnym z tych założeń.", ""]
    sid_list = list(sprawy)
    def zakres(f):
        v = [f(r) for r in wyniki]
        return min(v), max(v)
    L.append("## Najważniejsze liczby – od najlepszego do najgorszego dla Ciebie wariantu")
    L.append("| Miara | Najmniej | Najwięcej |")
    L.append("|---|---|---|")
    for sid in sid_list:
        lo, hi = zakres(lambda r: r["sal"][sid])
        L.append(f"| {sid}: saldo na {W.pl(dzis)} (minus = nadpłata) | {W.zl(lo)} | {W.zl(hi)} |")
        lo, hi = zakres(lambda r: r["maxzal"][sid])
        L.append(f"| {sid}: największa zaległość w całym okresie | {W.zl(lo)} | {W.zl(hi)} |")
    lo, hi = zakres(lambda r: sum(r["sal"].values()))
    L.append(f"| Obie sprawy razem: saldo na {W.pl(dzis)} | {W.zl(lo)} | {W.zl(hi)} |")
    tb = sum(wyniki[0]["blk"].values())
    L.append(f"| Blokady razem (ostatni zrzut) | {W.zl(tb)} | {W.zl(tb)} |")
    for k, nm in [("r3", "pobrania przy braku zaległej raty"), ("r3p", "pobrania ponad zaległość"), ("r8", "raty pokryte wpłatą, a mimo to pobrane"),
                  ("r2", "odczyty blokad ponad zaległość"), ("r7", "odczyty z nadmiarem po dacie wiedzy"), ("r4", "zajęcia w dniu bez zaległości")]:
        lo, hi = zakres(lambda r: r[k])
        L.append(f"| Liczba: {nm} | {lo} | {hi} |")
    L.append("")
    # najgorszy wariant
    worst = max(wyniki, key=lambda r: sum(r["sal"].values()))
    L.append(f"**Wariant najgorszy dla Ciebie:** {worst['sc'].nazwa}. Saldo: " +
             ", ".join(f"{s} {'zaległość ' + W.zl(v) if v > 0 else 'nadpłata ' + W.zl(-v)}" for s, v in worst["sal"].items()) +
             f". Nawet wtedy blokady ({W.zl(tb)}) przekraczają zaległość o {W.zl(tb - max(sum(worst['sal'].values()), D(0)))}.")
    L.append("")
    L.append("## Odporność ustaleń")
    L.append("| Reguła | Data | Sprawa | W ilu scenariuszach | Ocena |")
    L.append("|---|---|---|---|---|")
    for k, c in sorted(licz.items(), key=lambda kv: (-kv[1], kv[0][0], kv[0][1])):
        oc = "ODPORNE" if c == n else ("prawie zawsze" if c >= n * 0.75 else ("zależne od założeń" if c >= n * 0.25 else "słabe"))
        L.append(f"| {k[0]} | {k[1]} | {k[2]} | {c}/{n} | {oc} |")
    L.append("")
    L.append("Wątki poboczne A1–A7 (przyrosty 501,20 zł, podwójne pobrania, końcówki, wzorzec dni, rozbieżności w dokumentach) "
             "nie zależą od żadnego z tych założeń – liczą tylko ruchy blokad i pobrań oraz treść dokumentów.")
    open(a.out, "w", encoding="utf-8").write("\n".join(L))
    print("\n".join(L[:40]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
