#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
porownaj_bazy.py – the same query against the APPROVED (general) base and the UNAPPROVED base, differences separated.

For every fact (from a findings CSV of the validator, or given with --fakt), the tool retrieves the top-k
provisions from:
  APPROVED    – rag/dane/korpus*.jsonl (official texts and promoted hypotheses)
  UNAPPROVED  – spolecznosc/hipotezy/hipotezy.jsonl (community hypotheses not promoted yet)
and reports three groups, never mixed:
  BOTH             – the provision appears in both bases (unapproved base agrees)
  APPROVED ONLY    – trusted result the community has not (yet) linked
  UNAPPROVED ONLY  – shown separately and marked UNVERIFIED; never used as a finding

Retrieval uses the deterministic CPU hashing encoder from rag_prawo.py (same result on every machine).

Usage:
  python bezpieczenstwo/porownaj_bazy.py --fakt "freeze while arrears are zero" [--fakt ...] [--k 3]
  python bezpieczenstwo/porownaj_bazy.py --ustalenia walidator/ustalenia.csv [--k 3] [--out porownanie.md]
"""
import argparse, csv, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "rag")); sys.path.insert(0, os.path.join(ROOT, "bezpieczenstwo"))
import baza_hipotez as H  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def baza_zatwierdzona():
    import rag_prawo as R
    out = []
    for x in R.korpus():
        if x.get("akt") == "RISK":
            continue                      # attack-vector notes are not provisions
        out.append({"klucz": x["id"], "tekst": f"{x['id']} {x['tekst']}"})
    blok = H.zablokowane()
    for h in H.wczytaj():
        if H.ocen(h, blok)[3]:            # promoted hypotheses belong to the approved base
            out.append({"klucz": h.get("przepis", h.get("id")), "tekst": f"{h.get('wzorzec','')} {h.get('przepis','')}"})
    return out


def baza_niezatwierdzona():
    blok = H.zablokowane()
    return [{"klucz": h.get("przepis", h.get("id")), "tekst": f"{h.get('wzorzec','')} {h.get('przepis','')}", "hid": h.get("id")}
            for h in H.wczytaj() if not H.ocen(h, blok)[3]]


def szukaj(M, baza, fakt, k):
    import numpy as np
    if not baza:
        return []
    E = M.encode([b["tekst"] for b in baza]); q = M.encode([fakt])[0]
    s = E @ q
    return [baza[i]["klucz"] for i in np.argsort(-s)[:k] if s[i] > 0]


def norm(k):
    return re.sub(r"\s+", "", (k or "").lower()).replace("art.", "").replace("§", "")


def porownaj(fakty, k=3):
    import rag_prawo as R
    M = R.Haszujacy()
    A, U = baza_zatwierdzona(), baza_niezatwierdzona()
    wyniki = []
    for f in fakty:
        a, u = szukaj(M, A, f, k), szukaj(M, U, f, k)
        na, nu = {norm(x): x for x in a}, {norm(x): x for x in u}
        wyniki.append(dict(fakt=f, oba=[na[x] for x in na if x in nu], tylko_a=[na[x] for x in na if x not in nu],
                           tylko_u=[nu[x] for x in nu if x not in na]))
    return wyniki, len(A), len(U)


def raport(wyniki, na, nu):
    L = ["# Approved vs unapproved base – differences separated", "",
         f"Approved base: {na} entries · Unapproved base: {nu} entries.", "",
         "Only the APPROVED column may support a finding. UNAPPROVED ONLY is shown for transparency and is UNVERIFIED.", "",
         "| Fact | BOTH | APPROVED ONLY | UNAPPROVED ONLY (unverified) |", "|---|---|---|---|"]
    for w in wyniki:
        L.append(f"| {w['fakt'][:80]} | {', '.join(w['oba']) or '—'} | {', '.join(w['tylko_a']) or '—'} | {', '.join(w['tylko_u']) or '—'} |")
    zgodne = sum(1 for w in wyniki if w["oba"])
    sporne = sum(1 for w in wyniki if w["tylko_u"])
    L += ["", f"Facts where the bases agree: {zgodne}/{len(wyniki)} · facts with unverified-only suggestions: {sporne}/{len(wyniki)}.",
          "", "---", "*Report a remark (uwaga) – we check every one: https://github.com/yrh/legal-prediction/issues/new?template=remark.yml*"]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--fakt", action="append", default=[]); ap.add_argument("--ustalenia")
    ap.add_argument("--k", type=int, default=3); ap.add_argument("--out")
    a = ap.parse_args(argv)
    fakty = list(a.fakt)
    if a.ustalenia:
        txt = open(a.ustalenia, encoding="utf-8-sig").read()
        delim = ";" if txt.count(";") > txt.count(",") else ","
        for r in csv.DictReader(txt.splitlines(), delimiter=delim):
            if r.get("status") in ("NARUSZENIE", "DO_OCENY") and r.get("fakt"):
                fakty.append(r["fakt"])
    if not fakty:
        print("No facts given."); return 1
    txt = raport(*porownaj(fakty, a.k))
    if a.out:
        open(a.out, "w", encoding="utf-8").write(txt); print(f"written: {a.out}")
    else:
        print(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
