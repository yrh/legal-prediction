#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
raport_pelnomocnik.py – first-pass report for a legal representative ("what to look at first").

One page, ranked. For every point:
  WHAT       – the anomaly, in one line
  STATUS     – CONFIRMED IN DATA (robust: survives removal of any single row and every assumption variant)
               PROBABLE (depends on a listed row or assumption – verify it first)
               OPEN (needs a document that is not in the data)
  WHERE      – dates and cases
  PROVISIONS – enforcement law first; then, by the same pattern, civil-law and criminal-law provisions
               the representative may want to check. Cross-domain provisions are POINTERS to examine,
               never findings: civil and criminal liability need elements (damage, fault, intent) that
               numbers alone cannot establish.

The method is jurisdiction-independent; this version ships Polish law only.
Not legal advice. The representative checks every provision by hand.

Usage:
  python raport_pelnomocnik.py --sprawy sprawy.json --zdarzenia zdarzenia.csv [--dzis YYYY-MM-DD] [--lang en|pl] [--out raport.md]
"""
import argparse, datetime as dt, json, os, re, sys
from collections import defaultdict

import walidator_egzekucji as W
import badanie as B
import omylnosc as O
import scenariusze as SCN

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# provisions per anomaly type; "ok" = text checked in this project (ELI or a published consolidated text), "check" = verify before use
PRZEPISY = {
    "R4": {"enf": [("art. 111 § 1 KC", "ok"), ("art. 115 KC", "ok"), ("art. 799 § 1 KPC", "ok"), ("art. 1083 § 4 KPC (counter-provision)", "ok")],
           "civ": [("art. 36 UKomS – bailiff's liability for damage", "ok"), ("art. 415 KC – tort (fault-based liability)", "ok")],
           "crim": [("art. 231 § 1 KK – public official exceeding powers / failing duties (bailiff = public official, art. 115 § 13 pkt 3 KK)", "ok")]},
    "R2": {"enf": [("art. 889 § 1 KPC – seizure up to the amount due with costs", "ok"), ("art. 799 § 1 KPC", "ok"), ("art. 1083 § 4 KPC (counter-provision)", "ok")],
           "civ": [("art. 36 UKomS", "ok"), ("art. 405 KC – unjust enrichment (of the party that received the money)", "ok")],
           "crim": [("art. 231 § 1 KK", "ok")]},
    "R3": {"enf": [("enforcement title – instalment due date", "ok"), ("art. 799 § 1 KPC", "ok")],
           "civ": [("art. 36 UKomS", "ok"), ("art. 405 KC", "ok")],
           "crim": [("art. 231 § 1 KK", "ok")]},
    "R8": {"enf": [("art. 457 KC – payment before the due date", "ok"), ("art. 799 § 1 KPC", "ok")],
           "civ": [("art. 405 KC", "ok")], "crim": []},
    "R5": {"enf": [("art. 763 § 1 KPC – notice of every enforcement act", "ok"), ("art. 889 § 1 pkt 2 KPC", "ok"), ("art. 767 § 4 KPC – complaint deadline runs from notice", "ok")],
           "civ": [("art. 36 UKomS", "ok")], "crim": []},
    "R7": {"enf": [("art. 222 UKomS – disciplinary liability", "ok")],
           "civ": [("art. 36 UKomS", "ok")], "crim": [("art. 231 § 1 KK (only if the elements are present – not shown by numbers)", "ok")]},
    "R9": {"enf": [("art. 799 § 1 KPC – least burdensome way", "ok"), ("art. 889 § 1 KPC – seizure up to the amount due with costs", "ok"), ("art. 1083 § 4 KPC (counter-provision)", "ok")],
           "civ": [("art. 36 UKomS", "ok")], "crim": [("art. 231 § 1 KK (only if the elements are present – not shown by numbers)", "ok")]},
    "R1": {"enf": [("art. 31 ust. 1–2 UKomS – forwarding maintenance without delay", "ok")],
           "civ": [("art. 36 UKomS", "ok")], "crim": []},
}
NAZWY = {
    "en": {"R4": "Seizure before the instalment was due", "R2": "Freeze above arrears + costs",
           "R3": "Deduction with no instalment in arrears", "R8": "Instalment covered by a payment, still deducted",
           "R5": "Enforcement act without notice in the data", "R7": "No limitation after the authority's knowledge date",
           "R9": "Freeze increased while nothing was in arrears", "R1": "Forwarding to the creditor – timing"},
    "pl": {"R4": "Zajęcie przed wymagalnością raty", "R2": "Blokada ponad zaległość z kosztami",
           "R3": "Pobranie przy braku zaległej raty", "R8": "Rata pokryta wpłatą, mimo to pobrana",
           "R5": "Czynność bez zawiadomienia w danych", "R7": "Brak ograniczenia po dacie wiedzy organu",
           "R9": "Blokada zwiększona, choć żadna rata nie była zaległa", "R1": "Przekazanie wierzycielowi – terminy"},
}
T = {
    "en": dict(title="First-pass report for the legal representative", juris="Only an aid for parties and lawyers – not legal advice, does not replace a lawyer. Jurisdiction: Polish law only. Check every provision by hand.",
               legend="Status: CONFIRMED IN DATA = at least one finding survives removal of any single input row, every assumption variant and all scenarios · PROBABLE = depends on a listed row or assumption · OPEN = needs a missing document.",
               look="Look at first", n="#", what="What", status="Status", where="Where", count="Count", prov="Provisions",
               enf="Enforcement", civ="Civil (pointer)", crim="Criminal (pointer)", depends="Depends on", missing="Documents that would settle the OPEN points",
               cross="Civil and criminal provisions are pointers to examine, not findings: they need damage, fault or intent, which numbers alone cannot establish.",
               conf="CONFIRMED IN DATA", prob="PROBABLE", open="OPEN", check="(to verify)", asym="Asymmetry", bound="Boundary patterns"),
    "pl": dict(title="Raport wstępny dla pełnomocnika", juris="Narzędzie wyłącznie pomocnicze dla stron i prawników – nie jest poradą prawną i nie zastępuje prawnika. Jurysdykcja: tylko prawo polskie. Każdy przepis sprawdzić ręcznie.",
               legend="Status: POTWIERDZONE W DANYCH = co najmniej jedno ustalenie odporne na usunięcie dowolnego wiersza, każdy wariant założeń i wszystkie scenariusze · PRAWDOPODOBNE = zależy od wskazanego wiersza lub założenia · OTWARTE = brak dokumentu.",
               look="Na co zwrócić uwagę najpierw", n="#", what="Co", status="Status", where="Gdzie", count="Liczba", prov="Przepisy",
               enf="Egzekucja", civ="Cywilne (wskazówka)", crim="Karne (wskazówka)", depends="Zależy od", missing="Dokumenty, które rozstrzygną punkty OTWARTE",
               cross="Przepisy cywilne i karne to wskazówki do zbadania, nie ustalenia: wymagają szkody, winy lub zamiaru, których same liczby nie wykazują.",
               conf="POTWIERDZONE W DANYCH", prob="PRAWDOPODOBNE", open="OTWARTE", check="(do weryfikacji)", asym="Asymetria", bound="Wzorce graniczne"),
}


def zbuduj(cfg, naglowek, wiersze, dzis, lang="en", auto_bledy=0):
    """auto_bledy = number of ACTIVE errors from the daily self-check (samokontrola.py); if > 0 nothing is CONFIRMED"""
    t, nz = T[lang], NAZWY[lang]
    bu, bp, zw, pw, zz, pz = O.analiza(cfg, naglowek, wiersze, dzis)
    W.ART115 = True
    sp, zd = O._cfg_plik(cfg), O._zapisz(naglowek, wiersze)
    c, s, z = W.wczytaj(sp, zd)
    w = W.Walidator(c, s, z, W.d(dzis)); u = w.run()
    b = B.Badanie(w); b.run(); asym = b.asymetria(); gran = b.granice()
    # scenario robustness (fee variants, expenses, split of shared transfers, due-date reading) – found missing in the
    # production validation of 08.12.2026: fallibility alone did not cover these assumptions
    c2, s2, z2 = W.wczytaj(sp, zd)
    licz, nsc = SCN.odpornosc(c2, s2, z2, W.d(dzis))
    grupy = defaultdict(list)
    for x in u:
        if x["regula"] == "R3" and "przy braku zaległej" not in x["fakt"]:
            continue
        if x["regula"] in NAZWY["en"] and (x["status"] in ("NARUSZENIE", "DO_OCENY") or (x["regula"] == "R1" and x["status"] == "BRAK_DANYCH")):
            grupy[x["regula"]].append(x)
    punkty = []
    for r, lst in grupy.items():
        klucze = [(x["regula"], x["status"], x["data"], x["sprawa"]) for x in lst]
        if all(x["status"] == "BRAK_DANYCH" for x in lst):
            st, zal = "open", []
        else:
            krucha = [k for k in klucze if zw.get(k) or zz.get(k)]
            sc_ok = [k for k in klucze if licz.get((k[0], k[2], k[3]), 0) == nsc]
            mocne = [k for k in klucze if k not in krucha and k in sc_ok]
            # CONFIRMED only if at least one finding survives every single-row error, every assumption variant
            # AND all scenarios; the count of such findings is shown
            st = "conf" if mocne and not auto_bledy else "prob"
            zal = sorted({d for k in krucha for d in (zw.get(k, []) + zz.get(k, []))})[:4]
            if len(sc_ok) < len(klucze):
                zal.append(f"{len(klucze) - len(sc_ok)}/{len(klucze)} not in all {nsc} scenarios (fee, expenses, transfer split, due-date reading)" if lang == "en"
                           else f"{len(klucze) - len(sc_ok)}/{len(klucze)} nie we wszystkich {nsc} scenariuszach (opłata, wydatki, podział przelewów, wykładnia wymagalności)")
        def _klucz(v):
            m = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", v)
            return (m.group(3), m.group(2), m.group(1)) if m else ("9999", "", v)
        gdzie = sorted({f"{x['data']} ({x['sprawa']})" for x in lst}, key=_klucz)
        punkty.append(dict(r=r, st=st, n=len(lst), gdzie=gdzie, zal=zal,
                           mocne=len(mocne) if st != "open" else 0))
    kolej = {"conf": 0, "prob": 1, "open": 2}
    waga = {"R4": 0, "R9": 1, "R2": 2, "R3": 3, "R8": 4, "R5": 5, "R7": 6, "R1": 7}
    punkty.sort(key=lambda p: (kolej[p["st"]], waga.get(p["r"], 9)))
    L = [f"# {t['title']} – {W.pl(W.d(dzis))}", "", f"*{t['juris']}*", "", t["legend"], ""]
    if auto_bledy:
        L += [(f"**Self-check: {auto_bledy} active automatically detected error(s) – every CONFIRMED point is shown as PROBABLE until resolved.**"
               if lang == "en" else f"**Samokontrola: {auto_bledy} aktywnych błędów wykrytych automatycznie – każdy punkt POTWIERDZONY jest pokazany jako PRAWDOPODOBNY, dopóki błąd nie ustąpi.**"), ""]
    L += [f"## {t['look']}", ""]
    for i, p in enumerate(punkty, 1):
        pr = PRZEPISY.get(p["r"], {})
        def _pl(a):
            if lang != "pl":
                return a
            a = a.replace("(only if the elements are present – not shown by numbers)", "(tylko przy spełnieniu znamion, liczby ich nie wykazują)")
            a = a.replace("(counter-provision)", "(kontrprzepis)").replace("enforcement title – instalment due date", "tytuł wykonawczy – termin raty")
            return a.split(" – ")[0]
        fmt = lambda xs: "; ".join(_pl(a) + ("" if v == "ok" else f" {t['check']}") for a, v in xs) or "—"
        mocne_txt = (f"; robust in everything: {p['mocne']}" if lang == "en" else f"; odporne na wszystko: {p['mocne']}") if p["st"] != "open" else ""
        L += [f"### {i}. {nz[p['r']]} — **{t[p['st']]}** ({t['count']}: {p['n']}{mocne_txt})",
              f"- **{t['where']}:** {', '.join(p['gdzie'][:6])}{' …' if len(p['gdzie']) > 6 else ''}",
              f"- **{t['enf']}:** {fmt(pr.get('enf', []))}",
              f"- **{t['civ']}:** {fmt(pr.get('civ', []))}",
              f"- **{t['crim']}:** {fmt(pr.get('crim', []))}"]
        if p["zal"]:
            L.append(f"- **{t['depends']}:** {'; '.join(p['zal'])}")
        L.append("")
    inv = [g for g in gran if g["niezmiennik"]]
    if inv:
        L += [f"## {t['bound']}", "", f"{len(inv)}/{len(gran)} freeze states cannot be explained by any cost assumption (arrears = 0 or margin > 100%)." if lang == "en"
              else f"{len(inv)}/{len(gran)} stanów blokady nie da się wyjaśnić żadnym założeniem kosztowym (zaległość = 0 lub margines > 100%).", ""]
    tot = [a for a in asym if a["sprawa"] == "ALL CASES"] or asym[-1:] if asym else []
    if tot:
        a = tot[0]
        L += [f"## {t['asym']}", "", (f"{a['powyzej']}/{a['stany']} deviations in one direction ({a['kierunek']}), sign test p = {a['p']:.4f}. Systematic cause, not intent."
              if lang == "en" else f"{a['powyzej']}/{a['stany']} odchyleń w jednym kierunku, test znaków p = {a['p']:.4f}. Przyczyna systemowa, nie zamiar."), ""]
    L += [f"## {t['missing']}", ""]
    brak = ["enforcement request and title (instalments before the first enforced one?)", "bailiff's settlement statement (costs, booking of payments)",
            "creditor's statement (forwarding dates)", "case file: proof of sending notices", "freeze snapshots after the last one in the data"] if lang == "en" else \
           ["wniosek egzekucyjny i tytuł (raty sprzed pierwszej egzekwowanej?)", "karta rozliczeniowa (koszty, księgowanie wpłat)",
            "wyciąg wierzyciela (daty przekazań)", "akta: dowody wysyłki zawiadomień", "zrzuty blokad po ostatnim w danych"]
    L += [f"- {x}" for x in brak] + ["", f"*{t['cross']}*"]
    L += ["", "---", "*Report a remark (uwaga) – we check every one: https://github.com/yrh/legal-prediction/issues/new?template=remark.yml*"]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sprawy", default="sprawy.json"); ap.add_argument("--zdarzenia", default="zdarzenia.csv")
    ap.add_argument("--dzis", default=dt.date.today().isoformat()); ap.add_argument("--lang", default="en", choices=["en", "pl"])
    ap.add_argument("--out"); ap.add_argument("--samokontrola", help="status_samokontroli.json from the daily self-check")
    a = ap.parse_args(argv)
    cfg = json.load(open(a.sprawy, encoding="utf-8"))
    nag, rows = O._wiersze(a.zdarzenia)
    akt = 0
    if a.samokontrola and os.path.exists(a.samokontrola):
        akt = json.load(open(a.samokontrola, encoding="utf-8")).get("aktywne", 0)
    txt = zbuduj(cfg, nag, rows, a.dzis, a.lang, auto_bledy=akt)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(txt); print(f"written: {a.out}")
    else:
        print(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
