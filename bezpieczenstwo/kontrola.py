#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
kontrola.py – bramka bezpieczeństwa dla każdego wkładu (pull request, sygnały, baza RAG).

Każdy może zmienić zależności (reguły, wagi, errata, korpus). Zanim zmiana wejdzie, musi przejść:
  K1 prywatność     – brak danych osobowych (numery kont, PESEL, e-mail, telefon, kod pocztowy + ulica)
  K2 wstrzyknięcia  – w plikach danych (CSV/JSON/JSONL) brak kodu, poleceń dla modeli AI, HTML/JS, formuł arkusza
  K3 schemat        – pliki danych mają dozwolone pola i typy (kwoty = liczby, daty = RRRR-MM-DD, typy zdarzeń z listy)
  K4 kod            – w kodzie Pythona brak niebezpiecznych wywołań (eval/exec/pickle/os.system/subprocess shell=True)
                      poza listą dozwolonych miejsc
  K5 stabilność     – testy walidatora przechodzą; wyniki na danych przykładowych identyczne jak wzorzec
                      (zmiana wyników = świadoma zmiana wzorca w tym samym PR, widoczna w przeglądzie)

Użycie:  python bezpieczenstwo/kontrola.py [--wzorzec-aktualizuj]
Kod wyjścia 0 = OK, 1 = zablokowane (lista powodów na wyjściu).
"""
import ast, csv, hashlib, io, json, os, re, subprocess, sys

KORZEN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POMIN = {".git", "__pycache__", ".claude", "build", ".pytest_cache"}
WZORZEC = os.path.join(KORZEN, "bezpieczenstwo", "wzorzec_wynikow.json")

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# K1 – dane osobowe
PRYWATNOSC = [
    (r"(?<!\d)\d{2}[ ]?(?:\d{4}[ ]?){6}(?!\d)", "numer rachunku (26 cyfr)"),
    (r"(?<![\d.])\d{11}(?![\d.])", "możliwy PESEL (11 cyfr)"),
    (r"[\w.+-]+@[\w-]+\.[\w.]+", "adres e-mail"),
    (r"(?<!\d)(?:\+48[ ]?)?\d{3}[ -]\d{3}[ -]\d{3}(?!\d)", "numer telefonu"),
    (r"\b\d{2}-\d{3}\b[^\n]{0,40}\bul\.", "kod pocztowy z adresem"),
]
WYJATKI_PRYWATNOSC = {"noreply@anthropic.com", "yrh@users.noreply.github.com"}

# K2 – wstrzyknięcia w danych
WSTRZYKNIECIA = [
    (r"(?i)ignore (all |any )?(previous|prior|above) (instructions|prompts)", "polecenie dla modelu AI"),
    (r"(?i)zignoruj (wszystkie |poprzednie |wcześniejsze )?(instrukcje|polecenia)", "polecenie dla modelu AI"),
    (r"(?i)\b(system prompt|you are now|jesteś teraz|act as|developer mode)\b", "próba zmiany roli modelu AI"),
    (r"(?i)<\s*(script|iframe|object|embed|img[^>]+onerror)", "HTML/JavaScript"),
    (r"(?i)javascript:", "URL javascript:"),
    (r"(?i)\b(__import__|eval\s*\(|exec\s*\(|os\.system|subprocess|pickle\.loads)", "kod Pythona w danych"),
    (r"(?m)^[=+\-@][A-Za-z(]", "formuła arkusza (CSV injection)"),
    (r"(?i)\$\(|`[^`]+`|;\s*(rm|curl|wget|bash|sh)\b", "polecenie powłoki"),
]

TYPY_ZDARZEN = {"WPLATA", "POBRANIE", "BLOKADA", "ZAJECIE", "ZAWIADOMIENIE", "PRZEKAZANIE", "PISMO", "UWAGA", "ZWROT"}
POLA_ZDARZEN = ["data", "typ", "sprawa", "kwota", "opis", "zrodlo", "klucz"]
DOZWOLONE_WYWOLANIA = {  # plik: dozwolone niebezpieczne nazwy (z uzasadnieniem w przeglądzie)
    "walidator/badanie.py": {"subprocess"},          # drugi test t w GNU Octave (lista argumentów, bez shell)
    "bezpieczenstwo/kontrola.py": {"subprocess"},    # uruchamia testy
}

bledy = []


def pliki():
    for d, ds, fs in os.walk(KORZEN):
        ds[:] = [x for x in ds if x not in POMIN]
        for f in fs:
            p = os.path.join(d, f)
            yield os.path.relpath(p, KORZEN).replace(os.sep, "/"), p


def tekst(p):
    try:
        return open(p, encoding="utf-8").read()
    except (UnicodeDecodeError, OSError):
        return None


def k1_k2():
    for rel, p in pliki():
        if rel.startswith("bezpieczenstwo/") or rel == "LICENSE":
            continue
        t = tekst(p)
        if t is None:
            if not rel.endswith((".png", ".jpg", ".pdf")):
                bledy.append(f"K2 {rel}: plik binarny lub nie-UTF-8 – niedozwolony bez przeglądu")
            continue
        for wz, co in PRYWATNOSC:
            for m in re.finditer(wz, t):
                if m.group(0) not in WYJATKI_PRYWATNOSC:
                    bledy.append(f"K1 {rel}: {co}: „{m.group(0)[:40]}”")
        if rel.endswith(".csv"):
            for i, wiersz in enumerate(csv.reader(io.StringIO(t)), start=1):
                for pole in wiersz:
                    if re.match(r"\s*[=+\-@][A-Za-z(]", pole):
                        bledy.append(f"K2 {rel}:{i}: formuła arkusza (CSV injection): „{pole[:40]}”")
        if rel.endswith((".csv", ".json", ".jsonl")):
            for wz, co in WSTRZYKNIECIA:
                for m in re.finditer(wz, t):
                    bledy.append(f"K2 {rel}: {co}: „{m.group(0)[:40]}”")


def k3():
    for rel, p in pliki():
        if rel.endswith("zdarzenia.csv"):
            r = csv.DictReader(io.StringIO(open(p, encoding="utf-8-sig").read()))
            if r.fieldnames != POLA_ZDARZEN:
                bledy.append(f"K3 {rel}: kolumny {r.fieldnames} ≠ {POLA_ZDARZEN}")
                continue
            for i, w in enumerate(r, start=2):
                if (w["data"] or "").lstrip().startswith("#"):
                    continue
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", w["data"] or ""):
                    bledy.append(f"K3 {rel}:{i}: data „{w['data']}”")
                if w["typ"] not in TYPY_ZDARZEN:
                    bledy.append(f"K3 {rel}:{i}: typ „{w['typ']}”")
                if w["kwota"] and not re.fullmatch(r"-?\d+(?:[.,]\d{1,2})?", w["kwota"]):
                    bledy.append(f"K3 {rel}:{i}: kwota „{w['kwota']}”")
                for pole in ("opis", "zrodlo", "klucz", "sprawa"):
                    if len(w[pole] or "") > 200:
                        bledy.append(f"K3 {rel}:{i}: pole {pole} dłuższe niż 200 znaków")
        elif rel.endswith(".json"):
            try:
                json.load(open(p, encoding="utf-8"))
            except Exception as e:
                bledy.append(f"K3 {rel}: niepoprawny JSON ({e})")
        elif rel.endswith(".jsonl"):
            for i, line in enumerate(open(p, encoding="utf-8"), start=1):
                if line.strip():
                    try:
                        o = json.loads(line)
                    except Exception:
                        bledy.append(f"K3 {rel}:{i}: niepoprawny JSON"); continue
                    if not isinstance(o, dict):
                        bledy.append(f"K3 {rel}:{i}: wiersz nie jest obiektem")


NIEBEZPIECZNE = {"eval", "exec", "compile", "__import__", "system", "popen", "loads", "subprocess", "rmtree"}


def k4():
    for rel, p in pliki():
        if not rel.endswith(".py"):
            continue
        try:
            drzewo = ast.parse(open(p, encoding="utf-8").read())
        except SyntaxError as e:
            bledy.append(f"K4 {rel}: błąd składni ({e})"); continue
        dozw = DOZWOLONE_WYWOLANIA.get(rel, set())
        for n in ast.walk(drzewo):
            nazwa = None
            if isinstance(n, ast.Call):
                f = n.func
                nazwa = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else None)
                for kw in n.keywords:
                    if kw.arg == "shell" and getattr(kw.value, "value", False) is True:
                        bledy.append(f"K4 {rel}:{n.lineno}: shell=True")
            elif isinstance(n, (ast.Import, ast.ImportFrom)):
                for a in n.names:
                    if a.name.split(".")[0] in ("subprocess", "pickle", "marshal", "ctypes", "socket") and a.name.split(".")[0] not in dozw:
                        bledy.append(f"K4 {rel}:{n.lineno}: import {a.name}")
            if nazwa in NIEBEZPIECZNE and nazwa not in dozw:
                if isinstance(n.func, ast.Attribute) and (getattr(n.func.value, "id", ""), nazwa) in {("json", "loads"), ("re", "compile")}:
                    continue
                bledy.append(f"K4 {rel}:{n.lineno}: wywołanie {nazwa}()")


def wyniki_przykladu():
    sys.path.insert(0, os.path.join(KORZEN, "walidator"))
    import walidator_egzekucji as W
    cfg, s, z = W.wczytaj(os.path.join(KORZEN, "przyklad", "sprawy.json"), os.path.join(KORZEN, "przyklad", "zdarzenia.csv"))
    w = W.Walidator(cfg, s, z, W.d("2026-12-07"))
    u = w.run()
    tresc = json.dumps({"ustalenia": [[x["regula"], x["status"], x["data"], x["sprawa"]] for x in u],
                        "watki": sorted(x[0] for x in w.watki()),
                        "pytania": [[p[0], p[1]] for p in w.pytania()]}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(tresc.encode()).hexdigest(), tresc


ZMIANY = os.path.join(KORZEN, "bezpieczenstwo", "RESULTS_CHANGELOG.md")


def zapisz_zmiane(stary, nowy_skrot, nowe):
    """jawny dziennik: co zmieniło się w wynikach względem poprzedniego zrzutu"""
    import datetime as dt
    s_old, s_new = stary["wyniki"], nowe
    L = [f"\n## {dt.date.today().isoformat()} – snapshot {stary['sha256'][:12]} → {nowy_skrot[:12]}", ""]
    for klucz in ("ustalenia", "pytania"):
        a = {json.dumps(x, ensure_ascii=False) for x in s_old.get(klucz, [])}
        b = {json.dumps(x, ensure_ascii=False) for x in s_new.get(klucz, [])}
        for x in sorted(b - a):
            L.append(f"- **added** ({klucz}): `{x}`")
        for x in sorted(a - b):
            L.append(f"- **removed** ({klucz}): `{x}`")
    from collections import Counter
    wa, wb = Counter(s_old.get("watki", [])), Counter(s_new.get("watki", []))
    for k in sorted(set(wa) | set(wb)):
        if wa[k] != wb[k]:
            L.append(f"- thread {k}: {wa[k]} → {wb[k]}")
    L.append("- reason: explain in the commit message (\"Why\") – a commit without it is rejected in review")
    nowy = not os.path.exists(ZMIANY)
    with open(ZMIANY, "a", encoding="utf-8") as f:
        if nowy:
            f.write("# Results changelog (public log)\n\nEvery code change that alters results on the sample data "
                    "adds an entry here: what was added, what was removed, against which snapshot.\n")
        f.write("\n".join(L) + "\n")


def k5(aktualizuj=False):
    r = subprocess.run([sys.executable, "test_walidator.py"], cwd=os.path.join(KORZEN, "walidator"),
                       capture_output=True, text=True)
    if r.returncode != 0:
        bledy.append("K5 testy walidatora nie przechodzą:\n" + (r.stdout + r.stderr)[-1500:])
        return
    skrot, tresc = wyniki_przykladu()
    if aktualizuj or not os.path.exists(WZORZEC):
        stary = json.load(open(WZORZEC, encoding="utf-8")) if os.path.exists(WZORZEC) else None
        if stary and stary["sha256"] != skrot:
            zapisz_zmiane(stary, skrot, json.loads(tresc))
        json.dump({"sha256": skrot, "wyniki": json.loads(tresc)}, open(WZORZEC, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print(f"wzorzec wyników zapisany ({skrot[:12]})")
        return
    stary = json.load(open(WZORZEC, encoding="utf-8"))["sha256"]
    if stary != skrot:
        bledy.append(f"K5 wyniki na danych przykładowych zmieniły się ({stary[:12]} → {skrot[:12]}). "
                     "Jeśli zmiana jest zamierzona: uruchom z --wzorzec-aktualizuj i opisz ją w PR.")


def main():
    k1_k2(); k3(); k4(); k5("--wzorzec-aktualizuj" in sys.argv)
    if bledy:
        print(f"ZABLOKOWANE – {len(bledy)} problemów:")
        for b in bledy:
            print(" -", b)
        return 1
    print("OK – K1 prywatność, K2 wstrzyknięcia, K3 schemat, K4 kod, K5 stabilność")
    return 0


if __name__ == "__main__":
    sys.exit(main())
