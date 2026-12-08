#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
anonimizuj.py – zamienia Twoje dane na wersję anonimową, którą można bezpiecznie wgrać do narzędzia
albo udostępnić społeczności. Wszystkie reguły walidatora dają na niej te same wyniki (proporcje i odstępy
czasu zostają), ale nie da się z niej odczytać, kim jesteś ani o jaką sprawę chodzi.

Co się zmienia:
  - nazwy spraw → S1, S2, …            - opisy, źródła, klucze z tekstem → usunięte / zastąpione kodami
  - daty → przesunięte o 28, 56 albo 84 lata wstecz. Kalendarz powtarza się co 28 lat: ten sam dzień miesiąca
    wypada w ten sam dzień tygodnia, a lata przestępne są w tych samych miejscach. Święta ruchome (Wielkanoc)
    się nie powtarzają, więc dni wolne zapisywane są osobno w sprawy.json ("dni_wolne").
  - kwoty → pomnożone przez losową liczbę całkowitą 2–9 (relacje kwot do raty i grosze zostają dokładne)
  - dokumenty: adresy i treści → usunięte; zostają tylko cechy (np. alimenty_zalegle, tylko_forma)

Użycie:
  python anonimizuj.py --sprawy moje/sprawy.json --zdarzenia moje/zdarzenia.csv [--dokumenty moje/dokumenty.csv] --wyjscie anon/
"""
import argparse, csv, json, os, random, re, sys, datetime as dt
from decimal import Decimal as D, ROUND_HALF_UP

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sprawy", required=True); ap.add_argument("--zdarzenia", required=True)
    ap.add_argument("--dokumenty"); ap.add_argument("--wyjscie", default="anon")
    a = ap.parse_args(argv)
    os.makedirs(a.wyjscie, exist_ok=True)
    rnd = random.SystemRandom()
    lata = -28 * rnd.randint(1, 3)          # cykl 28 lat: ten sam dzień miesiąca I ten sam dzień tygodnia
    mnoz = D(rnd.randint(2, 9))             # całkowity mnożnik: kwoty zostają dokładne co do grosza
    q = lambda x: (D(x.replace(",", ".")) * mnoz).quantize(D("0.01"), ROUND_HALF_UP) if x.strip() else ""
    def data(s):
        if not s.strip():
            return ""
        d = dt.date.fromisoformat(s.strip())
        return d.replace(year=d.year + lata).isoformat()

    cfg = json.load(open(a.sprawy, encoding="utf-8"))
    mapa = {n: f"S{i + 1}" for i, n in enumerate(cfg["sprawy"])}
    nowe = {"sprawy": {}, "koszty_bufor_procent": cfg.get("koszty_bufor_procent", 10)}
    for n, s in cfg["sprawy"].items():
        nowe["sprawy"][mapa[n]] = {"rata": str(q(str(s["rata"]))), "dzien_platnosci": s["dzien_platnosci"],
                                   "pierwsza_rata": data(s["pierwsza_rata"]), "opis": "anonimizowane"}
    # święta ruchome (Wielkanoc, Boże Ciało) nie powtarzają się co 28 lat – zapisujemy kalendarz dni wolnych
    # z oryginalnych lat, przesunięty razem z datami (art. 115 KC liczy się tak samo)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import walidator_egzekucji as W
    y0 = min(dt.date.fromisoformat(s["pierwsza_rata"]).year for s in cfg["sprawy"].values())
    nowe["dni_wolne"] = sorted(data(x.isoformat()) for y in range(y0 - 1, y0 + 4) for x in W.swieta(y))
    if cfg.get("data_wiedzy"):
        nowe["data_wiedzy"] = data(cfg["data_wiedzy"]); nowe["data_wiedzy_dowod"] = "dokument organu"
    if cfg.get("adres_kancelarii_oficjalny"):
        nowe["adres_kancelarii_oficjalny"] = "ADRES_A"
    json.dump(nowe, open(os.path.join(a.wyjscie, "sprawy.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    kody = {}
    def kod(t, pref):
        t = (t or "").strip()
        if not t:
            return ""
        return kody.setdefault((pref, t), f"{pref}{len([k for k in kody if k[0] == pref]) + 1}")

    with open(a.zdarzenia, encoding="utf-8-sig") as f, open(os.path.join(a.wyjscie, "zdarzenia.csv"), "w", encoding="utf-8", newline="") as g:
        w = csv.writer(g); w.writerow(["data", "typ", "sprawa", "kwota", "opis", "zrodlo", "klucz"])
        for r in csv.DictReader(l for l in f if not l.lstrip().startswith("#")):
            if not (r.get("data") or "").strip() or r["data"].lstrip().startswith("#"):
                continue
            typ = r["typ"].strip().upper()
            kl = (r.get("klucz") or "").strip()
            if kl.upper() not in ("INFO", "DATA_DOKUMENTU"):
                kl = kod(kl, "K")
            zr = r.get("zrodlo", "")
            zr_an = "wspólny" if ("wspólny" in zr or "połowa" in zr) else kod(zr, "Z")
            opis = "" if typ != "UWAGA" else "rozbieżność w dokumencie (treść usunięta)"
            w.writerow([data(r["data"]), typ, mapa.get(r.get("sprawa", "").strip(), ""), q(r.get("kwota", "")), opis, zr_an, kl])

    if a.dokumenty:
        with open(a.dokumenty, encoding="utf-8") as f, open(os.path.join(a.wyjscie, "dokumenty.csv"), "w", encoding="utf-8", newline="") as g:
            w = csv.writer(g)
            w.writerow(["data", "nadawca", "kanal", "sprawy_dotyczy", "sprawy_odpowiedz", "odpowiedz_na", "adres_kancelarii", "cechy", "zrodlo"])
            for r in csv.DictReader(l for l in f if not l.startswith("#")):
                sp = lambda v: ";".join(mapa.get(x.strip(), "") for x in v.split(";") if x.strip())
                adr = "" if not r["adres_kancelarii"].strip() else ("ADRES_A" if cfg.get("adres_kancelarii_oficjalny", "") in r["adres_kancelarii"] else "ADRES_B")
                w.writerow([data(r["data"]), r["nadawca"], r["kanal"], sp(r["sprawy_dotyczy"]), sp(r["sprawy_odpowiedz"]),
                            data(r["odpowiedz_na"]), adr, r["cechy"], "dokument"])

    # kontrola: w wyniku nie może zostać żaden fragment oryginalnych nazw spraw
    for p in os.listdir(a.wyjscie):
        t = open(os.path.join(a.wyjscie, p), encoding="utf-8").read()
        for n in cfg["sprawy"]:
            if n in t:
                sys.exit(f"STOP: w {p} została nazwa sprawy „{n}” – plik nie jest anonimowy")
    print(f"Gotowe → {a.wyjscie}/  (spraw: {len(mapa)}; daty przesunięte o wielokrotność 28 lat; kwoty × wspólny mnożnik)")
    print("Sprawdź pliki przed udostępnieniem. Mnożnik i przesunięcie nie są nigdzie zapisywane.")


if __name__ == "__main__":
    main()
