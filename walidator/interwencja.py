#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
interwencja.py – intervention draft: a detected boundary pattern is never ignored.

When the scan finds invariant boundary patterns (freeze while arrears = 0, seizure before the due date,
deduction without arrears), this module produces a DRAFT letter to the bailiff requesting the freeze to be
limited to the amount actually due, with a facts table and the provisions. The letter text is in Polish,
because it is filed with a Polish authority. It is a draft for the user: never sent automatically, and it
contains no claim of intent – only facts and provisions.

Usage:
  python interwencja.py --sprawy sprawy.json --zdarzenia zdarzenia.csv [--dzis YYYY-MM-DD] [--out wniosek.md]
"""
import argparse, datetime as dt, sys

import walidator_egzekucji as W
import badanie as B

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PODSTAWY = [
    "art. 799 § 1 KPC – egzekucja w granicach tytułu wykonawczego",
    "art. 889 § 1 KPC – zajęcie rachunku do wysokości egzekwowanej należności z kosztami; zawiadomienie dłużnika",
    "art. 763 § 1 KPC – zawiadomienie strony o dokonanej czynności",
    "art. 111 § 1 i art. 115 KC – koniec terminu płatności raty",
    "art. 1083 § 4 KPC – (kontrprzepis) egzekucja co do rat przyszłych",
]


def projekt(w, b):
    g = [x for x in b.granice() if x["niezmiennik"]]
    r4 = [x for x in w.u if x["regula"] == "R4" and x["status"] in ("DO_OCENY", "NARUSZENIE")]
    r3 = [x for x in w.u if x["regula"] == "R3" and "przy braku zaległej" in x["fakt"]]
    asym = [a for a in (b.asymetria() or []) if a["sprawa"] == "ALL CASES"] or (b.asym if getattr(b, "asym", None) else [])
    if not (g or r4 or r3):
        return None
    sprawy = sorted({x["sprawa"] for x in g} | {x["sprawa"] for x in r4} | {x["sprawa"] for x in r3})
    L = [f"# PROJEKT – wniosek o ograniczenie zajęcia do kwoty należnej ({', '.join(sprawy)})", "",
         "*Projekt wygenerowany automatycznie z wzorców granicznych. Do sprawdzenia i podpisania przez dłużnika. "
         "Nie zawiera twierdzeń o zamiarze – wyłącznie fakty z dokumentów i przepisy. Narzędzie wyłącznie pomocnicze, nie porada prawna – przed użyciem skonsultować z prawnikiem. Jurysdykcja: tylko prawo polskie.*", "",
         "**Do:** Komornik Sądowy (adres kancelarii – wpisać aktualny)  ", f"**Sygn. akt:** {', '.join(sprawy)}  ",
         "**Dłużnik:** (imię, nazwisko, adres)  ", f"**Data:** ……………… ", "",
         "## Wnioski", "",
         "1. Ograniczenie zajęć rachunków bankowych do kwoty egzekwowanej należności wraz z kosztami, ustalonej na dzień rozpoznania wniosku.",
         "2. Zwolnienie spod zajęcia kwot przekraczających tę należność.",
         "3. Doręczenie aktualnego rozliczenia (karty rozliczeniowej) w każdej ze spraw.", "",
         "## Uzasadnienie – fakty", ""]
    if g:
        L += ["### Blokady przy braku zaległości", "", "| Sprawa | Od dnia | Kwota blokady | Zaległość w tym dniu |", "|---|---|---|---|"]
        for x in g:
            L.append(f"| {x['sprawa']} | {x['data']} | {W.zl(x['blokada'])} | {W.zl(x['zaleglosc'])} |")
        L += ["", "W żadnym z powyższych stanów nie istniała zaległa rata; kwoty blokad nie wynikają z należności wymagalnej "
              "ani z kosztów liczonych od zaległości."]
        if asym:
            a = asym[-1]
            L.append(f"Wszystkie odchylenia blokad od należności ({a['powyzej']} z {a['stany']} różnych stanów) mają ten sam kierunek.")
        L.append("")
    if r4:
        L += ["### Zajęcie przed wymagalnością raty", ""] + [f"- {x['data']} ({x['sprawa']}): {x['fakt']}" for x in r4] + [""]
    if r3:
        L += [f"### Pobrania przy braku zaległej raty ({len(r3)})", ""] + [f"- {x['data']} ({x['sprawa']}): {x['fakt']}" for x in r3] + [""]
    if w.wiedza:
        L += [f"Od {W.pl(w.wiedza)} organ dysponuje pisemną wiedzą o stanie rozliczeń ({w.wiedza_dowod}); "
              "stan blokad po tej dacie nie uległ zmianie.", ""]
    L += ["## Podstawa prawna", ""] + [f"- {p}" for p in PODSTAWY] + [
        "", "## Załączniki", "", "- wyciągi bankowe (wpłaty i pobrania)", "- zrzuty stanu blokad", "- korespondencja z kancelarią", "",
        "*(podpis dłużnika)*", "", "---", "*Uwaga do narzędzia (zgłoś – sprawdzimy): https://github.com/yrh/legal-prediction/issues/new?template=remark.yml*"]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sprawy", default="sprawy.json"); ap.add_argument("--zdarzenia", default="zdarzenia.csv")
    ap.add_argument("--dzis", default=dt.date.today().isoformat()); ap.add_argument("--out")
    a = ap.parse_args(argv)
    cfg, s, z = W.wczytaj(a.sprawy, a.zdarzenia)
    w = W.Walidator(cfg, s, z, W.d(a.dzis)); w.run()
    b = B.Badanie(w)
    txt = projekt(w, b)
    if txt is None:
        print("No invariant boundary patterns – no intervention draft.")
        return 0
    if a.out:
        open(a.out, "w", encoding="utf-8").write(txt)
        print(f"Intervention draft written: {a.out}")
    else:
        print(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
