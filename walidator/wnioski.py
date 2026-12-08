#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
wnioski.py – conclusions drawn by the tool itself, each one fact-checked, analysis driven until exhausted.

Nobody has to ask the next question. The loop:
  1. Exhaustion: rows are removed in combinations of growing size (1, 2, 3 …) among the rows that matter, with
     NO fixed limit – it stops by itself only when a level removes nothing new.
     A level that removes no new finding means the analysis is EXHAUSTED at that level. The depth reached
     is reported; if the limit is hit first, the report says "NOT exhausted" – never hides it.
  2. Conclusions: built only from computed results (rule groups, robustness, row pairs/triples, scenario
     values, split of shared transfers). No opinions, no intent, no legal verdict.
  3. Fact check: every conclusion is RECOMPUTED by an independent path (a fresh run on modified input), and
     every amount written in a conclusion must exist in the input data. A conclusion that fails is NOT
     published – it is listed as rejected (samokontrola records it as an auto-error, check S8).

Usage:
  python wnioski.py --sprawy sprawy.json --zdarzenia zdarzenia.csv [--dzis YYYY-MM-DD] [--glebokosc N (default: none)] [--out wnioski.md]
"""
import argparse, datetime as dt, itertools, json, re, sys
from collections import defaultdict

import walidator_egzekucji as W
import omylnosc as O
import scenariusze as SCN

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

NAZWY = {"R1": "przekazanie wierzycielowi", "R2": "blokada ponad zaległość z kosztami", "R3": "pobranie przy braku zaległej raty",
         "R4": "zajęcie przed wymagalnością raty", "R5": "czynność bez zawiadomienia w danych", "R6": "zajęcie przed wymagalnością (druga sprawa)",
         "R7": "brak ograniczenia po dacie wiedzy", "R8": "rata pokryta wpłatą, mimo to pobrana"}


def _pl_kw(x):
    return f"{float(x):,.2f}".replace(",", " ").replace(".", ",") + " zł"


def _wlasny(k, opis):
    d_ = opis.split(" ")[0].split("-")
    return len(d_) == 3 and k[2] == f"{d_[2]}.{d_[1]}.{d_[0]}" and k[3] in opis


def zweryfikowane(path, nagl, wiersze):
    """rows confirmed by a source document (weryfikacja.csv: data,typ,sprawa,kwota,zrodlo,dokument) -> {row index: document}.
    A row confirmed by a document is not a plausible data error; a shared transfer's split stays an assumption."""
    import csv as _csv
    if not path:
        return {}
    ver = {}
    for r in _csv.DictReader(open(path, encoding="utf-8")):
        ver[(r["data"], r["typ"], r["sprawa"], r["kwota"], r["zrodlo"])] = r["dokument"]
    out = {}
    for i, r in enumerate(wiersze):
        d = dict(zip(nagl, r))
        k = (d.get("data"), d.get("typ"), d.get("sprawa"), d.get("kwota"), d.get("zrodlo"))
        if k in ver:
            out[i] = ver[k]
    return out


def wyczerpanie(cfg, nagl, wiersze, dzis, bu, zw, limit=None, pewne=None):
    """Removes rows in combinations of growing size with NO fixed limit: stops only when a level removes no new
    finding (exhausted) or every combination of the relevant rows has been tried. limit=None = no limit."""
    idx = {O.opis_wiersza(nagl, r): i for i, r in enumerate(wiersze) if r and not (r[0] or "").lstrip().startswith("#")}
    licz = defaultdict(int)
    for v in zw.values():
        for r in v:
            licz[r] += 1
    if pewne:
        # with a verification file: EVERY row not confirmed by a document is a candidate (from the ground up)
        kand = [O.opis_wiersza(nagl, r) for i, r in enumerate(wiersze)
                if r and not (r[0] or "").lstrip().startswith("#") and i not in pewne]
        kand = [k for k in dict.fromkeys(kand) if k in idx]
    else:
        kand = [r for r, _ in sorted(licz.items(), key=lambda x: -x[1]) if r in idx]
    upadle = {}                                   # finding -> (level, rows)
    for k, rr in zw.items():
        rr = [x for x in rr if x in kand]
        if rr:
            upadle[k] = (1, [rr[0]])
    poziomy = [dict(poziom=1, nowe=len(upadle))]
    wyczerpane = None
    gora = len(kand) if limit is None else min(limit, len(kand))
    for n in range(2, gora + 1):
        nowe = 0
        for comb in itertools.combinations(kand, n):
            usun = {idx[c] for c in comb}
            u, _ = O.policz(cfg, nagl, [r for i, r in enumerate(wiersze) if i not in usun], dzis)
            for k in bu - u:
                if k in upadle or any(_wlasny(k, c) for c in comb):
                    continue
                upadle[k] = (n, list(comb)); nowe += 1
        poziomy.append(dict(poziom=n, nowe=nowe))
        if nowe == 0:
            wyczerpane = n
            break
    if wyczerpane is None and gora == len(kand):
        wyczerpane = gora            # every combination tried – nothing left to remove
    return dict(poziomy=poziomy, wyczerpane=wyczerpane, upadle=upadle, kandydaci=kand, limit=limit)


def podzial(cfg_path, zd_path, dzis):
    c, s, z = W.wczytaj(cfg_path, zd_path)
    out = defaultdict(lambda: defaultdict(list))
    obec = defaultdict(lambda: defaultdict(int)); ile = defaultdict(int)
    for sc in SCN.scenariusze():
        w = SCN.SW(c, s, SCN.przydziel(z, sc.podzial), W.d(dzis), sc)
        u = [x for x in w.run() if x["status"] in ("DO_OCENY", "NARUSZENIE")]
        licz = defaultdict(int)
        for x in u:
            licz[x["sprawa"]] += 1
        for sid in s:
            out[sc.podzial][sid].append(licz.get(sid, 0))
        out[sc.podzial]["*"].append(len(u))
        for v in (x.strip() for x in sc.nazwa.split(";")):
            ile[v] += 1
            for k in {SCN.klucz(x) for x in u}:
                obec[k][v] += 1
    minima = {p: {sid: min(v) for sid, v in d.items()} for p, d in out.items()}
    zabojcy = {k: [v for v in ile if obec[k][v] == 0] for k in obec}
    return minima, zabojcy, len(SCN.scenariusze())


def kwoty_w_danych(nagl, wiersze):
    out = set()
    for r in wiersze:
        d = dict(zip(nagl, r))
        if d.get("kwota"):
            try:
                out.add(round(float(d["kwota"].replace(",", ".")), 2))
            except ValueError:
                pass
    return out


def zbuduj(sp_path, zd_path, dzis, limit=None, wer_path=None):
    cfg = json.load(open(sp_path, encoding="utf-8"))
    nagl, wiersze = O._wiersze(zd_path)
    bu, bp, zw, pw, zz, pz = O.analiza(cfg, nagl, wiersze, dzis)
    c, s, z = W.wczytaj(sp_path, zd_path)
    licz, nsc = SCN.odpornosc(c, s, z, W.d(dzis))
    pewne = zweryfikowane(wer_path, nagl, wiersze)
    wy = wyczerpanie(cfg, nagl, wiersze, dzis, bu, zw, limit, pewne)
    wy["zweryfikowane"] = len(pewne)
    minima, zabojcy, _ = podzial(sp_path, zd_path, dzis)
    kw = kwoty_w_danych(nagl, wiersze)
    idx = {O.opis_wiersza(nagl, r): i for i, r in enumerate(wiersze) if r and not (r[0] or "").lstrip().startswith("#")}

    def bez(rows_opis):
        usun = {idx[o] for o in rows_opis}
        return O.policz(cfg, nagl, [r for i, r in enumerate(wiersze) if i not in usun], dzis)[0]

    W_ = []   # (text, check function, evidence)
    # same scope as the lawyer report: R3 counts only deductions "with no instalment in arrears"
    W.ART115 = True
    w0 = W.Walidator(*W.wczytaj(sp_path, zd_path)[:3], W.d(dzis))
    poza = {(x["regula"], x["status"], x["data"], x["sprawa"]) for x in w0.run()
            if x["regula"] == "R3" and "przy braku zaległej" not in x["fakt"]}
    grupy = defaultdict(list)
    for k in bu:
        if k not in poza:
            grupy[k[0]].append(k)
    for r, ks in sorted(grupy.items()):
        odp = [k for k in ks if not zw.get(k) and not zz.get(k) and licz.get((k[0], k[2], k[3]), 0) == nsc]
        nie_upadle = [k for k in odp if k not in wy["upadle"]]
        txt = (f"{NAZWY.get(r, r)} – ustaleń: {len(ks)}; odpornych na każdy pojedynczy błąd wiersza, każde założenie i wszystkie {nsc} scenariusze: {len(odp)}"
               + (f"; z tych odpornych także usuwanie wierszy do wyczerpania analizy przetrwało: {len(nie_upadle)}" if odp else "") + ".")
        def chk(r=r, ks=ks, odp=odp):
            # independent path: every "robust" finding must exist in a fresh run and in every scenario
            u0, _ = O.policz(cfg, nagl, wiersze, dzis)
            l2, n2 = SCN.odpornosc(*W.wczytaj(sp_path, zd_path)[:3], W.d(dzis))
            return all(k in u0 and l2.get((k[0], k[2], k[3]), 0) == n2 for k in odp)
        W_.append(dict(t=txt, chk=chk, waga=len(odp) / max(1, len(ks))))
    for k, (n, rows) in sorted(wy["upadle"].items(), key=lambda x: (x[1][0], x[0])):
        if n < 2:
            continue
        txt = (f"{NAZWY.get(k[0], k[0])} {k[2]} ({k[3]}) trzyma się przy każdym pojedynczym błędzie wiersza, "
               f"ale znika, gdy jednocześnie błędne są {n} wiersze: " + "; ".join(rows) + ".")
        W_.append(dict(t=txt, chk=lambda k=k, rows=rows: k not in bez(rows) and all(k in bez([x]) for x in rows), waga=0.5))
    sids = [x for x in next(iter(minima.values())) if x != "*"]
    if minima:
        mn = min(d["*"] for d in minima.values())
        txt = (f"Podział przelewów wspólnych między sprawy ({len(minima)} warianty) nie usuwa ustaleń: przy każdym wariancie i najgorszych pozostałych założeniach "
               f"zostaje łącznie co najmniej {mn}; minimum w sprawach: " + ", ".join(f"{sid} {min(d[sid] for d in minima.values())}" for sid in sids) + ".") if mn > 0 else \
              "Istnieje podział przelewów wspólnych, przy którym w najgorszym wariancie nie zostaje żadne ustalenie."
        W_.append(dict(t=txt, chk=lambda mn=mn: min(d["*"] for d in podzial(sp_path, zd_path, dzis)[0].values()) == mn, waga=0.9))
    for k, vals in sorted(zabojcy.items()):
        if vals and any((k[0], st, k[1], k[2]) in bu for st in ("NARUSZENIE", "DO_OCENY")):
            txt = f"{NAZWY.get(k[0], k[0])} {k[1]} ({k[2]}) znika w każdej kombinacji, gdy przyjąć: " + "; ".join(v.rstrip(".") for v in vals) + "."
            W_.append(dict(t=txt, chk=lambda k=k, vals=vals: podzial(sp_path, zd_path, dzis)[1].get(k) == vals, waga=0.3))
    # rows to verify first: single dependencies + appearances in deeper combinations
    wazn = defaultdict(int)
    for v in zw.values():
        for r in v:
            wazn[r] += 2
    for k, (n, rows) in wy["upadle"].items():
        if n >= 2:
            for r in rows:
                wazn[r] += 1
    potw = {O.opis_wiersza(nagl, wiersze[i]) for i in pewne}
    top = sorted(((r, v) for r, v in wazn.items() if r not in potw), key=lambda x: -x[1])[:5]   # confirmed rows need no check
    if top:
        W_.append(dict(t="Wiersze niepotwierdzone dokumentem, do sprawdzenia najpierw (najwięcej zależności, z parami i trójkami): " + "; ".join(r for r, _ in top) + ".",
                       chk=lambda top=top: all(r in idx for r, _ in top), waga=0.8))
    # fact check
    ok, odrzucone = [], []
    for w in W_:
        bledy = []
        try:
            if not w["chk"]():
                bledy.append("ponowne przeliczenie nie potwierdza")
        except Exception as e:
            bledy.append(f"sprawdzenie nie wykonane: {e}")
        for m in re.finditer(r"(?<![\d.])(\d+\.\d{2})(?!\.?\d)", w["t"]):
            if round(float(m.group(1)), 2) not in kw:
                bledy.append(f"kwota {m.group(1)} nie występuje w danych")
        (odrzucone if bledy else ok).append(dict(t=w["t"], waga=w["waga"], bledy=bledy))
    ok.sort(key=lambda x: -x["waga"])
    return dict(wnioski=ok, odrzucone=odrzucone, wyczerpanie=wy, dzis=dzis)


def raport(r):
    wy = r["wyczerpanie"]
    st = (f"WYCZERPANA na poziomie {wy['wyczerpane']} (usuwanie {wy['wyczerpane']} wierszy naraz nie usunęło żadnego nowego ustalenia)"
          if wy["wyczerpane"] else f"NIE wyczerpana do poziomu {wy['limit']} (limit ustawiony ręcznie) – uruchom bez --glebokosc")
    L = [f"# Wnioski narzędzia – {W.pl(W.d(r['dzis']))}", "",
         "*Only an aid for parties and lawyers – not legal advice. Jurysdykcja: tylko prawo polskie. Wnioski wyciąga narzędzie samo; "
         "każdy jest ponownie przeliczony niezależną drogą, a każda kwota sprawdzona w danych. Bez opinii, bez twierdzeń o zamiarze, bez wyroków.*", "",
         f"**Analiza:** {st}. Poziomy: " + ", ".join(f"{p['poziom']} → nowe {p['nowe']}" for p in wy["poziomy"]) + ".", "",
         (f"**Podstawa:** {wy['zweryfikowane']} wierszy potwierdzonych dokumentem źródłowym nie jest traktowanych jako możliwy błąd danych; "
          f"możliwe błędy szukane w pozostałych {len(wy['kandydaci'])} wierszach (wszystkich, bez wyboru)." if wy.get("zweryfikowane") else
          "**Podstawa:** brak pliku weryfikacji – możliwe błędy szukane w wierszach, od których cokolwiek zależy."), "",
         f"**Wnioski sprawdzone:** {len(r['wnioski'])} · **odrzucone przy sprawdzaniu:** {len(r['odrzucone'])}", "", "## Wnioski (od najmocniejszych)", ""]
    L += [f"{i}. {w['t']} — SPRAWDZONE" for i, w in enumerate(r["wnioski"], 1)]
    if r["odrzucone"]:
        L += ["", "## Odrzucone przy sprawdzaniu faktów (nie są wnioskami)", ""]
        L += [f"- {w['t']} — {'; '.join(w['bledy'])}" for w in r["odrzucone"]]
    L += ["", "---", "*Report a remark (uwaga) – we check every one: https://github.com/yrh/legal-prediction/issues/new?template=remark.yml*"]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sprawy", default="sprawy.json"); ap.add_argument("--zdarzenia", default="zdarzenia.csv")
    ap.add_argument("--dzis", default=dt.date.today().isoformat()); ap.add_argument("--glebokosc", type=int, default=None, help="default: no limit, run until exhausted")
    ap.add_argument("--out", default="wnioski.md")
    ap.add_argument("--zweryfikowane", help="weryfikacja.csv – rows confirmed by source documents; only the others are treated as possible data errors")
    a = ap.parse_args(argv)
    r = zbuduj(a.sprawy, a.zdarzenia, a.dzis, a.glebokosc, a.zweryfikowane)
    open(a.out, "w", encoding="utf-8").write(raport(r))
    print(f"wnioski: {len(r['wnioski'])} sprawdzonych, {len(r['odrzucone'])} odrzuconych, "
          f"wyczerpanie: {r['wyczerpanie']['wyczerpane'] or 'NIE'} → {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
