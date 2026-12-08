#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
zaleznosci_dok.py – zależności wynikające z DOKUMENTÓW (dokumenty.csv) i ich styku z liczbami (zdarzenia.csv).
Wynik: „Widzę zależność” + przepis + kontrargument + co rozstrzyga. Poziom: główna / brzegowa / predykcja.
Bez opinii i bez wyroków. --brzegowe pokazuje także zależności najmniej prawdopodobne.

  python zaleznosci_dok.py [--brzegowe] [--dzis 2026-12-07] [--out zaleznosci.md]
"""
import argparse, csv, sys, datetime as dt
from decimal import Decimal as D
import walidator_egzekucji as W

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ADRES_OFICJALNY = ""      # ustawiany z sprawy.json: "adres_kancelarii_oficjalny"


def dok(path):
    out = []
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(l for l in f if not l.startswith("#")):
            r["d"] = W.d(r["data"])
            r["sprawy_dotyczy"] = [x.strip() for x in r["sprawy_dotyczy"].split(";") if x.strip()]
            r["sprawy_odpowiedz"] = [x.strip() for x in r["sprawy_odpowiedz"].split(";") if x.strip()]
            r["cechy"] = {x.strip() for x in r["cechy"].split(";") if x.strip()}
            out.append(r)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sprawy", default="sprawy.json"); ap.add_argument("--zdarzenia", default="zdarzenia.csv")
    ap.add_argument("--dokumenty", default="dokumenty.csv"); ap.add_argument("--dzis", default=dt.date.today().isoformat())
    ap.add_argument("--brzegowe", action="store_true"); ap.add_argument("--out", default="zaleznosci.md")
    a = ap.parse_args(argv)
    cfg, sprawy, zd = W.wczytaj(a.sprawy, a.zdarzenia)
    w = W.Walidator(cfg, sprawy, zd, W.d(a.dzis)); w.run()
    DK = dok(a.dokumenty)
    global ADRES_OFICJALNY
    ADRES_OFICJALNY = cfg.get("adres_kancelarii_oficjalny", "")
    Z = []

    def z(poziom, tytul, fakt, przepis, kontra, rozstrzyga):
        Z.append(dict(poziom=poziom, tytul=tytul, fakt=fakt, przepis=przepis, kontra=kontra, rozstrzyga=rozstrzyga))

    # D1 – odpowiedź w mniejszej liczbie spraw niż pismo
    for r in DK:
        if r["odpowiedz_na"]:
            org = next((x for x in DK if x["data"] == r["odpowiedz_na"] and x["nadawca"] != r["nadawca"]), None)
            if org:
                brak = [s for s in org["sprawy_dotyczy"] if s not in r["sprawy_odpowiedz"]]
                if brak:
                    z("główna", "Odpowiedź tylko w części spraw",
                      f"pismo z {W.pl(org['d'])} dotyczyło: {', '.join(org['sprawy_dotyczy'])}; odpowiedź z {W.pl(r['d'])} wydana tylko w: {', '.join(r['sprawy_odpowiedz'])}; bez odpowiedzi: {', '.join(brak)}",
                      "art. 763 § 1 KPC (zawiadamianie stron) – pośrednio; art. 222 UKomS (staranność, zwłoka)",
                      "komornik uznał całe pismo za nieskuteczne, więc w żadnej sprawie nie musiał odpowiadać",
                      "akta pominiętej sprawy – czy pismo dłużnika zostało tam zarejestrowane")
    # D2 – adres w dokumencie inny niż oficjalny
    for r in DK:
        if ADRES_OFICJALNY and r["nadawca"] == "komornik" and r["adres_kancelarii"] and ADRES_OFICJALNY not in r["adres_kancelarii"]:
            z("główna", "Nieaktualny adres kancelarii w piśmie organu",
              f"pismo z {W.pl(r['d'])}: „{r['adres_kancelarii']}”, a oficjalny adres kancelarii to {ADRES_OFICJALNY}",
              "art. 5 UKomS (tytuł z adresem kancelarii) – brzmienie potwierdzone w t.j. 2026 poz. 881",
              "błąd szablonu bez wpływu na czynności egzekucyjne", "zestawienie z innymi pismami kancelarii")
    # D3 – kanał: organ odpowiedział tym samym kanałem (PREDYKCJA, nie wyrok)
    for r in DK:
        if r["nadawca"] == "komornik" and r["odpowiedz_na"]:
            org = next((x for x in DK if x["data"] == r["odpowiedz_na"]), None)
            if org and org["kanal"] == r["kanal"]:
                z("predykcja", f"Organ używa kanału „{r['kanal']}” w tej samej korespondencji",
                  f"na pismo wysłane przez {org['kanal']} komornik odpowiedział przez {r['kanal']} ({W.pl(r['d'])})"
                  + (", treść: tylko forma" if "tylko_forma" in r["cechy"] else ""),
                  "rozp. MS z 1.12.2023 (Dz.U. 2023 poz. 2634) – doręczenia przez komornika; art. 155 ust. 7 ustawy o doręczeniach elektronicznych (obowiązek komorników od 1.10.2029)",
                  "rozporządzenie reguluje tylko doręczenia OD komornika; skuteczność pism DO komornika tą drogą przed 2029 – brak przepisu (komentator: forma tradycyjna)",
                  "sąd; niezależnie od tego odpowiedź dowodzi, że treść pisma była znana organowi")
    # D4 – wcześniejsza data wiedzy: organ powołuje się na wcześniejszą komunikację
    for r in DK:
        if r["nadawca"] == "komornik" and "powoluje_SMS" in r["cechy"]:
            sms = sorted(x["d"] for x in DK if x["kanal"] == "SMS" and x["d"] < r["d"])
            if sms:
                d0 = sms[0]
                n = sum(1 for x in w.u if x["regula"] == "R2" and x["status"] == "DO_OCENY" and W.d("-".join(reversed(x["data"].split(".")))) > d0)
                n_w = sum(1 for x in w.u if x["regula"] == "R7" and x["status"] == "DO_OCENY")
                z("brzegowa", "Wiedza organu wcześniejsza niż przyjęta data wiedzy (SMS-y w aktach)",
                  f"pismo z {W.pl(r['d'])} powołuje SMS-y; najwcześniejszy SMS dłużnika: {W.pl(d0)}. Licząc wiedzę od tej daty – {n} odczytów blokad z nadmiarem po niej (wobec {n_w} po dacie wiedzy z sprawy.json)",
                  "art. 222 UKomS (zawinione zaniechanie); art. 889 § 1 pkt 1 KPC",
                  "SMS nie jest pismem procesowym; treść SMS-ów mogła nie obejmować nadpłat", "treść SMS-ów i ich miejsce w aktach")
    # D5 – zajęcia w US ważne przy braku zaległości
    for r in DK:
        if "zajecie_US_wazne" in r["cechy"]:
            for s in r["sprawy_dotyczy"]:
                sal = w.saldo(s, r["d"])
                if sal <= 0:
                    z("główna", "Zajęcie nadpłat podatkowych utrzymane przy nadpłacie",
                      f"{s}: wg e-US z {W.pl(r['d'])} zajęcie „ważne” (wystawione 15.04.2026); saldo tego dnia: nadpłata {W.zl(-sal)}",
                      "art. 889 § 1 pkt 1 KPC (analogicznie – zajęcie do należności z kosztami); art. 799 § 1 i § 2 KPC",
                      "art. 1083 § 4 KPC – egzekucja co do rat przyszłych", "pismo komornika do US: zakres i kwota zajęcia")
    # D6 – art. 27 ust. 2 UKK: wpłaty dłużnika w miesiąc od zawiadomienia → 3%, nie 10%
    for r in DK:
        if "zawiadomienie_o_zajeciu" in r["cechy"]:
            for s in r["sprawy_dotyczy"]:
                okno = [x for x in zd if x.sprawa == s and x.typ == "WPLATA" and r["d"] <= x.data <= r["d"] + dt.timedelta(days=31)]
                if okno:
                    suma = sum((x.kwota for x in okno), D(0))
                    z("główna", "Stawka opłaty 3% zamiast 10% dla Twoich wpłat w pierwszym miesiącu",
                      f"{s}: zawiadomienie z {W.pl(r['d'])} (data dokumentu); Twoje wpłaty do kancelarii w ciągu miesiąca: {W.zl(suma)} "
                      f"({', '.join(W.pl(x.data) for x in okno)}). 3% = {W.zl((suma*D('0.03')).quantize(D('0.01')))}, 10% = {W.zl((suma/10).quantize(D('0.01')))}",
                      "art. 27 ust. 2 UKK (wpłata do rąk komornika w terminie miesiąca od doręczenia zawiadomienia o wszczęciu – 3%); art. 28 ust. 1 UKK (opłata minimalna 150 zł przy takim zaspokojeniu – sprawdzić zastosowanie)",
                      "termin liczy się od DORĘCZENIA, nie od daty pisma; opłata minimalna z art. 28 ust. 1 może przewyższyć 3%",
                      "data odbioru zawiadomienia i karta rozliczeniowa (stawka użyta przez kancelarię)")
    # D7 – zawiadomienie „alimenty zaległe” w dniu bez zaległości
    for r in DK:
        if "alimenty_zalegle" in r["cechy"]:
            for s in r["sprawy_dotyczy"]:
                sal = w.saldo_rano(s, r["d"])
                if sal <= 0:
                    z("główna", "Dokument wykazuje zaległość, której w tym dniu nie było",
                      f"{s}: zawiadomienie z {W.pl(r['d'])} – „alimenty zaległe”; wg tytułu rata płatna do {sprawy[s].dzien}. dnia, zaległość rano: 0,00 zł",
                      "tytuł wykonawczy (termin płatności); art. 7 Konstytucji",
                      "wykładnia „zaległa w dniu terminu” albo zaległość z innego tytułu/okresu", "treść tytułu i wniosku egzekucyjnego")
    # D8 – dopisanie raty do zajęcia przed jej terminem (z przyrostów blokad)
    snaps = {}
    for x in zd:
        if x.typ == "BLOKADA":
            snaps.setdefault(x.sprawa, {}).setdefault(x.data, D(0))
            snaps[x.sprawa][x.data] += x.kwota
    for s, byd in snaps.items():
        ds = sorted(byd)
        for d0, d1 in zip(ds, ds[1:]):
            pob = sum((x.kwota for x in zd if x.typ == "POBRANIE" and x.sprawa == s and d0 < x.data <= d1), D(0))
            dop = byd[d1] - byd[d0] + pob
            terminy = [t for t in sprawy[s].terminy(d1) if d0 < t <= d1]
            if dop > 0 and dop > sprawy[s].rata * D("1.1") * len(terminy):
                z("główna", "Do zajęcia dopisano więcej rat, niż stało się wymagalnych",
                  f"{s}: między {W.pl(d0)} a {W.pl(d1)} dopisano {W.zl(dop)}, a terminów płatności w tym okresie było {len(terminy)} ({', '.join(W.pl(t) for t in terminy) or 'żaden'})",
                  "tytuł wykonawczy; art. 889 § 1 pkt 1 KPC", "art. 1083 § 4 – raty przyszłe; koszty", "historia zmian w karcie rozliczeniowej")
    # D9 – brzegowa: obowiązek informacyjny wobec gminy
    tb = sum((v[max(v)] for v in snaps.values()), D(0))
    raty = sum((s.rata for s in sprawy.values()), D(0))
    if tb > 2 * raty:
        z("brzegowa", "Obraz dłużnika przekazywany gminie",
          f"blokady {W.zl(tb)} ≈ {(tb/raty).quantize(D('0.1'))} miesięcznych rat łącznie; jeśli kancelaria ewidencjonuje to jako zaległość, powstaje okoliczność „mająca wpływ na działania wobec dłużnika”",
          "art. 3 ust. 6 ustawy o pomocy osobom uprawnionym do alimentów (obowiązek informowania organu właściwego dłużnika – na wniosek i z własnej inicjatywy); art. 5 ust. 3a (wyłączenie przy wpłatach ≥ 50%)",
          "brak bezskuteczności egzekucji = brak informacji do przekazania", "wniosek do gminy: co wpłynęło od komornika w Twojej sprawie")
    # D10 – brzegowa: rozbicie na dwie sprawy a jeden budżet wierzyciela
    if len(sprawy) > 1:
        sal = {s: w.saldo(s, w.dzis) for s in sprawy}
        if any(v > 0 for v in sal.values()) and any(v < 0 for v in sal.values()):
            z("brzegowa", "Nadpłata w jednej sprawie, zaległość w drugiej",
              ", ".join(f"{s}: {'zaległość ' + W.zl(v) if v > 0 else 'nadpłata ' + W.zl(-v)}" for s, v in sal.items()),
              "art. 31 ust. 1 UKomS; art. 799 § 1 KPC", "odrębne tytuły – odrębne rozliczenia", "tytuły przelewów (wskazanie sprawy przez dłużnika)")

    rank = {"główna": 0, "predykcja": 1, "brzegowa": 2}
    Z.sort(key=lambda x: rank[x["poziom"]])
    L = [f"# Zależności z dokumentów – stan na {W.pl(w.dzis)}", "",
         "Każda pozycja: fakt → przepis → kontrargument → co rozstrzyga. Bez oceny prawnej. Poziom „predykcja” to wniosek z zachowania organu, nie stan prawny.", ""]
    for x in Z:
        if x["poziom"] == "brzegowa" and not a.brzegowe:
            continue
        L += [f"## [{x['poziom']}] {x['tytul']}", f"- **Widzę zależność:** {x['fakt']}", f"- **Przepis:** {x['przepis']}",
              f"- **Kontrargument:** {x['kontra']}", f"- **Rozstrzyga:** {x['rozstrzyga']}", ""]
    if not a.brzegowe:
        n = sum(1 for x in Z if x["poziom"] == "brzegowa")
        if n:
            L.append(f"_Pominięto {n} zależności brzegowych – uruchom z --brzegowe._")
    open(a.out, "w", encoding="utf-8").write("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
