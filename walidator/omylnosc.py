#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
omylnosc.py – fallibility mechanism: we assume we make mistakes and measure what each mistake would change.

Three parts:
  1. Input sensitivity (leave-one-out): every event row is removed in turn and everything is recomputed.
     A finding that disappears or changes when one row is removed DEPENDS on that row – if that row is wrong,
     the finding is wrong too.
  2. Assumption sensitivity: cost buffer 0/20/50%, deadline shift (Art. 115 KC) on/off, knowledge date
     ±30 days, booking order within a day (payments first / deductions first), payment day of each case ±1
     (misreading of the title). Findings that change are DEPENDENT on the assumption.
  3. Error propagation: errors recorded in `bledy_analizy.json` (an input row or an assumption marked wrong)
     are applied, everything is recomputed, and the report lists exactly which findings and YES/NO answers
     change. Nothing is silently kept.

Every finding gets a fragility class:
  ROBUST         – survives every single-row removal and every assumption variant
  ROW-DEPENDENT  – hinges on OTHER rows (listed) – verify those rows against documents first
                   (a finding's own evidence row is not counted: every finding needs its own evidence)
  ASSUMPTION     – changes under at least one assumption variant (listed)

Usage:
  python omylnosc.py --sprawy sprawy.json --zdarzenia zdarzenia.csv [--dzis YYYY-MM-DD] [--bledy bledy_analizy.json] [--out omylnosc.md]
"""
import argparse, copy, csv, datetime as dt, io, json, os, re, sys, tempfile
from collections import defaultdict

import walidator_egzekucji as W

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def _wiersze(path):
    txt = open(path, encoding="utf-8-sig").read()
    r = list(csv.reader(io.StringIO(txt)))
    return r[0], r[1:]


def _zapisz(naglowek, wiersze):
    f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8", newline="")
    w = csv.writer(f); w.writerow(naglowek); w.writerows(wiersze); f.close()
    return f.name


def _cfg_plik(cfg):
    f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
    json.dump(cfg, f, ensure_ascii=False); f.close()
    return f.name


# which row types are a finding's OWN evidence – only those are excused in the leave-one-out test;
# any other row on the same day and case (e.g. a payment next to a deduction) is a real dependency
DOWOD = {"R1": {"WPLATA", "POBRANIE", "PRZEKAZANIE"}, "R2": {"BLOKADA"}, "R7": {"BLOKADA"}, "R3": {"POBRANIE"},
         "R4": {"ZAJECIE"}, "R6": {"ZAJECIE"}, "R5": {"ZAJECIE", "BLOKADA"}, "R8": {"WPLATA"}, "R9": {"BLOKADA"}}


def wlasny_dowod(k, data_pl, typ, sprawa):
    """True when a row (date dd.mm.yyyy, type, case) is the finding's own evidence"""
    return k[2] == data_pl and k[3] == sprawa and typ in DOWOD.get(k[0], set())


def klucze(u):
    """finding keys; two findings of the same rule, status, day and case get distinct keys
    (…, '#2', '#3'), otherwise one of them could vanish without the set noticing"""
    out, licz = set(), {}
    for x in u:
        if x["status"] not in ("NARUSZENIE", "DO_OCENY"):
            continue
        k = (x["regula"], x["status"], x["data"], x["sprawa"])
        licz[k] = licz.get(k, 0) + 1
        out.add(k if licz[k] == 1 else k + (f"#{licz[k]}",))
    return out


def kolejnosc(naglowek, wiersze, pierwszy):
    """same rows, but within each day rows of type 'pierwszy' come first (booking-order assumption)"""
    t = naglowek.index("typ")
    return sorted(wiersze, key=lambda r: (r[0] if r else "", 0 if r and len(r) > t and r[t].strip().upper() == pierwszy else 1))


def policz(cfg, naglowek, wiersze, dzis, art115=True):
    """returns (set of finding keys, dict question -> answer)"""
    W.ART115 = art115
    sp, zd = _cfg_plik(cfg), _zapisz(naglowek, wiersze)
    try:
        c, s, z = W.wczytaj(sp, zd)
        w = W.Walidator(c, s, z, W.d(dzis))
        u = w.run()
        ust = klucze(u)
        # amounts inside a question text are data, not the question – strip them so answers stay comparable
        pyt = {re.sub(r"\s*\([^)]*\d[^)]*\)", "", p[0]): p[1] for p in w.pytania()}
        return ust, pyt
    finally:
        W.ART115 = True
        os.unlink(sp); os.unlink(zd)


def opis_wiersza(naglowek, row):
    d = dict(zip(naglowek, row))
    return f"{d.get('data')} {d.get('typ')} {d.get('sprawa')} {d.get('kwota') or ''}".strip()


def etykiety(naglowek, wiersze):
    """one UNIQUE label per row (None for comment rows); identical rows get ' #2', ' #3' …
    – otherwise two identical payments collapse into one candidate and can never be removed together"""
    out, licz = [], {}
    for r in wiersze:
        if not r or (r[0] or "").lstrip().startswith("#"):
            out.append(None); continue
        o = opis_wiersza(naglowek, r)
        licz[o] = licz.get(o, 0) + 1
        out.append(o if licz[o] == 1 else f"{o} #{licz[o]}")
    return out


def warianty_zalozen(cfg, naglowek, wiersze, dzis):
    """every assumption variant -> (findings, answers)"""
    warianty = {}
    for proc in (0, 20, 50):
        c = copy.deepcopy(cfg); c["koszty_bufor_procent"] = proc
        warianty[f"cost buffer {proc}%"] = policz(c, naglowek, wiersze, dzis)
    warianty["Art. 115 KC shift off"] = policz(cfg, naglowek, wiersze, dzis, art115=False)
    # booking order within one day is not known from bank statements – both orders are tested
    for typ, nazwa in (("WPLATA", "same-day order: payments first"), ("POBRANIE", "same-day order: deductions first")):
        warianty[nazwa] = policz(cfg, naglowek, kolejnosc(naglowek, wiersze, typ), dzis)
    # the payment day is read from the enforcement title by a person – a one-day misreading is tested
    for sid in cfg.get("sprawy", {}):
        for dni in (-1, 1):
            c = copy.deepcopy(cfg)
            c["sprawy"][sid]["dzien_platnosci"] = min(31, max(1, int(c["sprawy"][sid]["dzien_platnosci"]) + dni))
            warianty[f"payment day {sid} {dni:+d} (title reading)"] = policz(c, naglowek, wiersze, dzis)
    if cfg.get("data_wiedzy"):
        for dni in (-30, 30):
            c = copy.deepcopy(cfg)
            c["data_wiedzy"] = (dt.date.fromisoformat(cfg["data_wiedzy"]) + dt.timedelta(days=dni)).isoformat()
            warianty[f"knowledge date {dni:+d} days"] = policz(c, naglowek, wiersze, dzis)
    return warianty


def analiza(cfg, naglowek, wiersze, dzis):
    baza_u, baza_p = policz(cfg, naglowek, wiersze, dzis)
    zal_wiersz = defaultdict(list)       # finding -> rows it depends on
    pyt_wiersz = defaultdict(list)       # question -> rows that flip it
    lab = etykiety(naglowek, wiersze)
    for i, row in enumerate(wiersze):
        if not row or (row[0] or "").lstrip().startswith("#"):
            continue
        u, p = policz(cfg, naglowek, wiersze[:i] + wiersze[i + 1:], dzis)
        d_ = dict(zip(naglowek, row))
        own_date = ".".join(reversed((d_.get("data") or "").split("-")))
        for k in baza_u - u:
            # a finding always depends on its own evidence row (same date, case and evidence type) – that is not
            # fragility; a different row type on the same day (payment next to a deduction) IS a dependency
            if wlasny_dowod(k, own_date, (d_.get("typ") or "").strip().upper(), d_.get("sprawa")):
                continue
            zal_wiersz[k].append(lab[i])
        for q, a in baza_p.items():
            if p.get(q) != a:
                pyt_wiersz[q].append(f"{lab[i]} → {p.get(q)}")
    warianty = warianty_zalozen(cfg, naglowek, wiersze, dzis)
    zal_zal = defaultdict(list)
    pyt_zal = defaultdict(list)
    for nazwa, (u, p) in warianty.items():
        for k in baza_u - u:
            zal_zal[k].append(nazwa)
        for q, a in baza_p.items():
            if p.get(q) != a:
                pyt_zal[q].append(f"{nazwa} → {p.get(q)}")
    return baza_u, baza_p, zal_wiersz, pyt_wiersz, zal_zal, pyt_zal


def pojawia_sie(cfg, naglowek, wiersze, dzis):
    """the other direction: findings that would APPEAR under an assumption variant (absent in the base run).
    Fragility counts only what disappears; this lists what the base assumptions may be hiding."""
    baza, _ = policz(cfg, naglowek, wiersze, dzis)
    out = defaultdict(list)
    for nazwa, (u, _) in warianty_zalozen(cfg, naglowek, wiersze, dzis).items():
        for k in sorted(u - baza):
            out[k].append(nazwa)
    return out


def zastosuj_bledy(cfg, naglowek, wiersze, bledy):
    """bledy_analizy.json: list of {"typ": "wiersz", "data":..., "typ_zdarzenia":..., "sprawa":..., "kwota":..., "poprawka": {...} | null}
                                   or {"typ": "zalozenie", "klucz": "koszty_bufor_procent", "wartosc": 20}"""
    cfg = copy.deepcopy(cfg); wiersze = [list(r) for r in wiersze]
    for b in bledy:
        if b.get("typ") == "zalozenie":
            cfg[b["klucz"]] = b["wartosc"]
        elif b.get("typ") == "wiersz":
            for i, r in enumerate(wiersze):
                d = dict(zip(naglowek, r))
                if d.get("data") == b["data"] and d.get("typ") == b["typ_zdarzenia"] and d.get("sprawa") == b["sprawa"] \
                        and (not b.get("kwota") or d.get("kwota") == b["kwota"]):
                    if b.get("poprawka"):
                        d.update(b["poprawka"]); wiersze[i] = [d.get(h, "") for h in naglowek]
                    else:
                        wiersze[i] = None
                    break
            wiersze = [r for r in wiersze if r is not None]
    return cfg, wiersze


def raport(baza_u, baza_p, zw, pw, zz, pz, wplyw=None, nowe=None):
    L = ["# Fallibility report – what each possible mistake would change", "",
         "We assume the analysis can be wrong. Each finding is tested against removal of every single input row "
         "and against every assumption variant. A finding is only as strong as the weakest row it depends on.", ""]
    rob = [k for k in baza_u if not zw.get(k) and not zz.get(k)]
    L += [f"**Findings:** {len(baza_u)} · ROBUST {len(rob)} · ROW-DEPENDENT {sum(1 for k in baza_u if zw.get(k))} · "
          f"ASSUMPTION {sum(1 for k in baza_u if zz.get(k))}", ""]
    L += ["## YES/NO questions", "", "| Question | Answer | Flips if a single row is wrong | Flips under an assumption |", "|---|---|---|---|"]
    for q, a in baza_p.items():
        L.append(f"| {q} | {a} | {'; '.join(pw.get(q, [])) or '— (robust)'} | {'; '.join(pz.get(q, [])) or '— (robust)'} |")
    L += ["", "## Findings that are not robust", "", "| Rule | Status | Date | Case | Depends on rows | Depends on assumptions |", "|---|---|---|---|---|---|"]
    for k in sorted(baza_u, key=lambda x: (x[0], x[3], x[2])):
        if zw.get(k) or zz.get(k):
            L.append(f"| {k[0]} | {k[1]} | {k[2]} | {k[3]} | {'; '.join(zw.get(k, [])) or '—'} | {'; '.join(zz.get(k, [])) or '—'} |")
    if nowe:
        L += ["", "## Findings that would APPEAR under an assumption (hidden by the base assumptions)", "",
              "| Rule | Status | Date | Case | Appears under |", "|---|---|---|---|---|"]
        for k in sorted(nowe, key=lambda x: (x[0], x[3], x[2])):
            L.append(f"| {k[0]} | {k[1]} | {k[2]} | {k[3]} | {'; '.join(nowe[k])} |")
    if wplyw:
        L += ["", "## Recorded analysis errors – propagated", ""] + wplyw
    L += ["", "Rule: before using a ROW-DEPENDENT finding, check the listed rows against the documents. "
          "Before using an ASSUMPTION finding, state the assumption."]
    L += ["", "---", "*Report a remark (uwaga) – we check every one: https://github.com/yrh/legal-prediction/issues/new?template=remark.yml*"]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sprawy", default="sprawy.json"); ap.add_argument("--zdarzenia", default="zdarzenia.csv")
    ap.add_argument("--dzis", default=dt.date.today().isoformat())
    ap.add_argument("--bledy", default="bledy_analizy.json"); ap.add_argument("--out")
    a = ap.parse_args(argv)
    cfg = json.load(open(a.sprawy, encoding="utf-8"))
    naglowek, wiersze = _wiersze(a.zdarzenia)
    wyn = analiza(cfg, naglowek, wiersze, a.dzis)
    wplyw = None
    if os.path.exists(a.bledy):
        bledy = json.load(open(a.bledy, encoding="utf-8"))
        if bledy:
            c2, w2 = zastosuj_bledy(cfg, naglowek, wiersze, bledy)
            u2, p2 = policz(c2, naglowek, w2, a.dzis)
            wplyw = [f"- {len(bledy)} recorded error(s) applied."]
            wplyw += [f"- finding REMOVED: {k}" for k in sorted(wyn[0] - u2)]
            wplyw += [f"- finding ADDED: {k}" for k in sorted(u2 - wyn[0])]
            wplyw += [f"- question CHANGED: {q}: {wyn[1][q]} → {p2.get(q)}" for q in wyn[1] if p2.get(q) != wyn[1][q]]
            if len(wplyw) == 1:
                wplyw.append("- no finding or answer changes")
    txt = raport(*wyn, wplyw=wplyw, nowe=pojawia_sie(cfg, naglowek, wiersze, a.dzis))
    if a.out:
        open(a.out, "w", encoding="utf-8").write(txt); print(f"written: {a.out}")
    else:
        print(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
