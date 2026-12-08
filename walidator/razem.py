#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""razem.py – widok łączny: obie sprawy jako jeden dług (raty do 10. i do 15. tworzą jeden harmonogram),
wszystkie wpływy i blokady razem. Użycie: python razem.py --dzis 2026-12-07 --out raport_razem.md"""
import argparse, copy, sys, datetime as dt
import walidator_egzekucji as W
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass

class Laczna:
    def __init__(self, sprawy):
        self.cz = list(sprawy.values()); self.id = "RAZEM"
        self.rata = min(s.rata for s in self.cz); self.start = sum((s.start for s in self.cz), W.D(0))
        self.od = min(s.od for s in self.cz); self.dzien = min(s.dzien for s in self.cz)
    def terminy(self, do):
        return sorted(t for s in self.cz for t in s.terminy(do))
    def zalegle_raty(self, dzien):
        return sum((s.zalegle_raty(dzien) for s in self.cz), W.D(0))
    def nastepny_termin(self, dzien):
        return min(s.nastepny_termin(dzien) for s in self.cz)

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--sprawy", default="sprawy.json"); ap.add_argument("--zdarzenia", default="zdarzenia.csv")
    ap.add_argument("--dzis", default=dt.date.today().isoformat()); ap.add_argument("--out", default="raport_razem.md")
    a = ap.parse_args(argv)
    cfg, sprawy, zd = W.wczytaj(a.sprawy, a.zdarzenia)
    L = Laczna(sprawy)
    zd2 = []
    for z in zd:
        z2 = copy.copy(z)
        if z2.typ == "BLOKADA": z2.klucz = f"{z.sprawa} {z.klucz}"
        if z2.sprawa: z2.sprawa = "RAZEM"
        zd2.append(z2)
    w = W.Walidator(cfg, {"RAZEM": L}, zd2, W.d(a.dzis)); u = w.run()
    txt = W.raport(w, u, a.zdarzenia + " (widok łączny: obie sprawy jako jeden dług)")
    open(a.out, "w", encoding="utf-8").write(txt); print(txt[:3000])

if __name__ == "__main__":
    main()
