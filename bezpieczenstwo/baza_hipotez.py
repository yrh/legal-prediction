#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
baza_hipotez.py – two-tier knowledge base with protection against poisoning.

Tier 1  GENERAL base (rag/dane/)            – trusted: official texts + promoted hypotheses
Tier 2  UNCONFIRMED base (spolecznosc/hipotezy/hipotezy.jsonl) – everything from the community starts here

A hypothesis (fact pattern -> provision) moves from UNCONFIRMED to GENERAL only if ONE of:
  A) it has at least PROG_ID (100) confirmations from DISTINCT, NOT BLOCKED participant IDs,
     with a weighted strength of at least PROG_SILA, where confirmation strength is:
        user = 1   (the user says it fits)
        document = 3  (a document confirms the fact)
        ruling = 10   (a court ruling confirms the legal effect; case number required)
     – one ID counts once per hypothesis (its strongest confirmation),
     – IDs on the blocklist (bezpieczenstwo/zablokowane_id.txt) are ignored entirely,
     – IDs whose confirmations were rejected before (reputation < 0) are ignored;
  B) the maintainer adds it by hand (field "autor": true) – the only path until signed IDs exist.

Honest limit: until participant IDs are signed (ALGORITHM.md 5a, not built), IDs can be faked, so path A is
counted and reported but NOT used for promotion: only path B promotes. Set PODPISY_AKTYWNE = True when signatures exist.

Usage:
  python bezpieczenstwo/baza_hipotez.py            # report: which hypotheses would qualify, which are promoted
"""
import json, os, sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HIPOTEZY = os.path.join(ROOT, "spolecznosc", "hipotezy", "hipotezy.jsonl")
BLOKADA = os.path.join(ROOT, "bezpieczenstwo", "zablokowane_id.txt")
PROG_ID = 100
PROG_SILA = 150
SILA = {"user": 1, "document": 3, "ruling": 10}
PODPISY_AKTYWNE = False      # signed participant IDs not built yet – community path cannot promote

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def zablokowane(path=None):
    path = path or BLOKADA
    if not os.path.exists(path):
        return set()
    return {l.strip() for l in open(path, encoding="utf-8") if l.strip() and not l.startswith("#")}


def ocen(h, blok, reputacja=None):
    """returns (distinct_ids, strength, qualifies_by_community, promoted, reason)"""
    reputacja = reputacja or {}
    najl = {}
    for p in h.get("potwierdzenia", []):
        i, poz = p.get("id"), p.get("poziom")
        if not i or i in blok or reputacja.get(i, 0) < 0 or poz not in SILA:
            continue
        if poz == "ruling" and not p.get("sygnatura"):
            poz = "document"            # a ruling without a case number counts as a document at most
        najl[i] = max(najl.get(i, 0), SILA[poz])
    n, sila = len(najl), sum(najl.values())
    spolecznosc = n >= PROG_ID and sila >= PROG_SILA
    if h.get("autor"):
        return n, sila, spolecznosc, True, "added by the maintainer"
    if spolecznosc and PODPISY_AKTYWNE:
        return n, sila, spolecznosc, True, f"{n} distinct IDs, strength {sila}"
    if spolecznosc:
        return n, sila, spolecznosc, False, "would qualify, but IDs are not signed yet – maintainer review required"
    return n, sila, spolecznosc, False, f"{n}/{PROG_ID} distinct IDs, strength {sila}/{PROG_SILA}"


def wczytaj(path=None):
    path = path or HIPOTEZY
    if not os.path.exists(path):
        return []
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def main():
    blok = zablokowane()
    hs = wczytaj()
    print(f"Hypotheses: {len(hs)} · blocked IDs: {len(blok)} · signed IDs active: {PODPISY_AKTYWNE}")
    for h in hs:
        n, sila, ok, prom, why = ocen(h, blok)
        print(f"- {'GENERAL' if prom else 'UNCONFIRMED':11} | {h.get('id')} | {why}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
