#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
walidacja_rag.py – jedna zasada: każdy może wgrać fragment do bazy RAG, ale do systemu wchodzi
wyłącznie to, co przejdzie walidację.

Ścieżka wkładu:
  1. Uczestnik dodaje plik JSONL do  spolecznosc/rag_kwarantanna/  (pull request).
     Jeden wiersz = {"akt": "KPC", "art": "1083", "eli": "DU/2024/1568", "tekst": "Art. 1083. § 1. ..."}
  2. Walidacja (automatycznie w GitHub Actions, także lokalnie):
       W1 schemat        – wymagane pola, format art i ELI, długość
       W2 bezpieczeństwo – reguły K1 (prywatność) i K2 (wstrzyknięcia) z kontrola.py
       W3 źródło         – tekst pobrany z API Sejmu (ELI) i porównany z nadesłanym: zgodność ≥ 97%
       W4 sprzeczność    – ten sam artykuł w bazie z innym brzmieniem → wygrywa tekst oficjalny, wkład odrzucony
       W5 pułapki        – po dodaniu wkładu trafność wyszukiwania na pytaniach kontrolnych nie może spaść
  3. Wynik dla każdego wiersza: PRZYJĘTY → rag/dane/korpus_spolecznosc.jsonl (z ELI, SHA-256, datą)
                               ODRZUCONY (powody) / OCZEKUJE (brak dostępu do źródła – nic nie wchodzi)
  4. Dodatkowo analiza przez Claude'a (komentarz w PR) – nie zastępuje walidacji: bez W1–W5 nic nie wchodzi.

Użycie:
  python bezpieczenstwo/walidacja_rag.py [pliki.jsonl ...] [--zapisz]   (domyślnie: cała kwarantanna, bez zapisu)
Kod wyjścia: 0 = wszystko przyjęte albo brak wkładów; 1 = coś odrzucone; 2 = coś oczekuje.
"""
import datetime as dt, difflib, glob, hashlib, json, os, re, sys

KORZEN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KORZEN, "rag")); sys.path.insert(0, os.path.join(KORZEN, "bezpieczenstwo"))
KWARANTANNA = os.path.join(KORZEN, "spolecznosc", "rag_kwarantanna")
WYJSCIE = os.path.join(KORZEN, "rag", "dane", "korpus_spolecznosc.jsonl")
PULAPKI = os.path.join(KORZEN, "bezpieczenstwo", "pulapki.jsonl")
PROG_ZGODNOSCI = 0.97

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def norm(t):
    t = t.translate(str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")).replace(" ", " ")
    return re.sub(r"\s+", " ", t).strip().lower()


def w1(o):
    p = []
    for k in ("akt", "art", "eli", "tekst"):
        if not isinstance(o.get(k), str) or not o[k].strip():
            p.append(f"W1 brak pola {k}")
    if p:
        return p
    if not re.fullmatch(r"[A-ZĄĆĘŁŃÓŚŹŻa-z0-9_]{1,12}", o["akt"]):
        p.append("W1 skrót aktu niepoprawny")
    if not re.fullmatch(r"\d{1,4}[a-z]?(\^\d+)?", o["art"]):
        p.append("W1 numer artykułu niepoprawny (np. 1083, 50a, 767^4)")
    if not re.fullmatch(r"DU/\d{4}/\d{1,5}", o["eli"]):
        p.append("W1 ELI niepoprawny (np. DU/2024/1568)")
    if not 15 <= len(o["tekst"]) <= 4000:
        p.append("W1 długość tekstu poza zakresem 15–4000 znaków")
    extra = set(o) - {"akt", "art", "eli", "tekst", "uwaga"}
    if extra:
        p.append(f"W1 niedozwolone pola: {sorted(extra)}")
    return p


def w2(o):
    import kontrola as K
    p = []
    for wz, co in K.PRYWATNOSC + K.WSTRZYKNIECIA:
        for pole in ("tekst", "uwaga"):
            if re.search(wz, o.get(pole) or ""):
                p.append(f"W2 {pole}: {co}")
    return p


_cache = {}


def oficjalny(eli, art):
    """tekst artykułu z najnowszego t.j. aktu wskazanego przez ELI; None + powód gdy brak dostępu"""
    import rag_prawo as R
    try:
        if eli not in _cache:
            tj, rec = R.najnowszy_tj(eli)
            pl = [t for t in rec.get("texts", []) if t.get("type") == "U"] or rec.get("texts", [])
            url = f"{R.ELI}/{tj}/text/{pl[0]['type']}/{pl[0]['fileName']}" if pl else f"{R.ELI}/{tj}/text.pdf"
            arts = R.tnij_na_artykuly(R.pdf_tekst(R.http(url, binary=True)), "X", tj, "")
            _cache[eli] = (tj, {a["art"]: a["tekst"] for a in arts})
        tj, arts = _cache[eli]
        return tj, arts.get(art), None
    except Exception as e:
        return None, None, f"brak dostępu do źródła ({str(e)[:80]})"


def w3(o):
    tj, t, blad = oficjalny(o["eli"], o["art"])
    if blad:
        return None, [f"W3 {blad}"], None
    if t is None:
        return tj, [f"W3 w akcie {tj} nie ma art. {o['art']}"], None
    zg = difflib.SequenceMatcher(None, norm(o["tekst"]), norm(t)).ratio()
    if zg < PROG_ZGODNOSCI:
        return tj, [f"W3 zgodność z tekstem oficjalnym {zg:.1%} < {PROG_ZGODNOSCI:.0%}"], t
    return tj, [], t


def baza():
    out = {}
    for p in (os.path.join(KORZEN, "rag", "dane", "korpus.jsonl"), WYJSCIE):
        if os.path.exists(p):
            for l in open(p, encoding="utf-8"):
                if l.strip():
                    x = json.loads(l); out[x["id"]] = x
    return out


def w4(o, oficjalny_tekst, B):
    x = B.get(f"{o['akt']}:{o['art']}")
    if not x or x.get("wersja") == "test":
        return []
    if difflib.SequenceMatcher(None, norm(x["tekst"]), norm(oficjalny_tekst or o["tekst"])).ratio() < PROG_ZGODNOSCI:
        return [f"W4 w bazie jest inne brzmienie {x['id']} (wersja {x.get('wersja')}) – wymaga przeglądu, wkład wstrzymany"]
    return []


def w5(nowe, B):
    """trafność top-5 na pytaniach kontrolnych przed i po dodaniu (wektory haszujące – deterministyczne, CPU)"""
    if not os.path.exists(PULAPKI):
        return []
    import rag_prawo as R
    test = [json.loads(l) for l in open(PULAPKI, encoding="utf-8") if l.strip()]
    M = R.Haszujacy()
    przed = R.recall_at_k(M, test, list(B.values()))
    po = R.recall_at_k(M, test, list(B.values()) + nowe)
    return [] if po >= przed else [f"W5 trafność na pytaniach kontrolnych spadła {przed:.0%} → {po:.0%}"]


def main(argv):
    zapisz = "--zapisz" in argv
    pliki = [a for a in argv if a.endswith(".jsonl")] or sorted(glob.glob(os.path.join(KWARANTANNA, "*.jsonl")))
    if not pliki:
        print("Brak wkładów w kwarantannie."); return 0
    B = baza()
    przyjete, odrz, czeka = [], 0, 0
    for plik in pliki:
        for i, l in enumerate(open(plik, encoding="utf-8"), start=1):
            if not l.strip():
                continue
            gdzie = f"{os.path.relpath(plik, KORZEN)}:{i}"
            try:
                o = json.loads(l)
                assert isinstance(o, dict)
            except Exception:
                print(f"ODRZUCONY {gdzie}: W1 wiersz nie jest obiektem JSON"); odrz += 1; continue
            p = w1(o) or w2(o)
            if p:
                print(f"ODRZUCONY {gdzie}: " + "; ".join(p)); odrz += 1; continue
            tj, p, t = w3(o)
            if p and p[0].startswith("W3 brak dostępu"):
                print(f"OCZEKUJE  {gdzie}: " + p[0]); czeka += 1; continue
            p += w4(o, t, B)
            if p:
                print(f"ODRZUCONY {gdzie}: " + "; ".join(p)); odrz += 1; continue
            rek = {"id": f"{o['akt']}:{o['art']}", "akt": o["akt"], "art": o["art"], "tekst": t, "wersja": tj,
                   "status": "wkład społeczności – zweryfikowany z ELI", "uchylony": "(uchylony)" in t[:80],
                   "sha256": hashlib.sha256(norm(t).encode()).hexdigest(), "zweryfikowano": dt.date.today().isoformat()}
            przyjete.append(rek)
            print(f"PRZYJĘTY  {gdzie}: {rek['id']} ({tj})")
    p = w5(przyjete, B) if przyjete else []
    if p:
        print("ODRZUCONE WSZYSTKIE PRZYJĘTE: " + "; ".join(p)); odrz += len(przyjete); przyjete = []
    if zapisz and przyjete:
        os.makedirs(os.path.dirname(WYJSCIE), exist_ok=True)
        with open(WYJSCIE, "a", encoding="utf-8") as f:
            for r in przyjete:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"Zapisano {len(przyjete)} → {os.path.relpath(WYJSCIE, KORZEN)}")
    print(f"Wynik: przyjęte {len(przyjete)}, odrzucone {odrz}, oczekuje {czeka}")
    return 1 if odrz else (2 if czeka else 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
