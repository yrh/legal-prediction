#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rag_prawo.py – RAG do wyszukiwania zależności fakt ↔ przepis (polskie prawo), z sesjami nauki.

POLECENIA
  ingest   pobiera teksty jednolite aktów z API Sejmu (ELI), tnie na artykuły, zapisuje korpus (JSONL)
  index    liczy wektory artykułów (CUDA, gdy dostępna) i buduje indeks FAISS
  szukaj   dla faktów (z walidatora albo pliku) zwraca kandydatów: „widzę zależność” + przepis + podobieństwo
  ocen     zapisuje Twoją ocenę kandydata (trafne / nietrafne) – materiał do nauki
  nauka    sesja nauki: douczenie modelu wektorowego na ocenach i erracie; nowa wersja zostaje
           TYLKO jeśli poprawia trafność na odłożonym zbiorze testowym (inaczej wraca poprzednia)
  lint     sprawdza pisma rejestrem błędów (errata.json)

Narzędzie nie wydaje opinii. Pokazuje zależność, przepis, stan weryfikacji przepisu i kontrargument z erraty.

Wymagania: Python 3.9+. Działa na zwykłym procesorze (CPU); karta NVIDIA z CUDA tylko przyspiesza.
  pip install torch sentence-transformers faiss-cpu pypdf
  (GPU: pip install torch --index-url https://download.pytorch.org/whl/cu121)
Bez tych pakietów działa tryb zapasowy (wektory haszujące) – do testów, słabszy.
"""
import argparse, json, os, re, sys, hashlib, random, time, datetime as dt, urllib.request
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DIR = Path(__file__).resolve().parent
DANE = DIR / "dane"
DANE.mkdir(exist_ok=True)
KORPUS = DANE / "korpus.jsonl"
OCENY = DANE / "oceny.jsonl"
HIST = DANE / "historia_nauki.jsonl"
ERRATA = DIR.parent / "walidator" / "errata.json"
PRZYKLAD = Path(os.environ.get("AUDYT_DANE", DIR.parent / "przyklad"))       # katalog z sprawy.json i zdarzenia.csv
WAGI = DANE / "wagi_spolecznosci.json"


def _domyslny_model():
    """GPU: większy polski model; CPU: mały model wielojęzyczny – działa na każdym laptopie"""
    if os.environ.get("RAG_MODEL"):
        return os.environ["RAG_MODEL"]
    try:
        import torch
        if torch.cuda.is_available():
            return "sdadas/mmlw-retrieval-roberta-base"
    except ImportError:
        pass
    return "intfloat/multilingual-e5-small"


MODEL_BAZOWY = _domyslny_model()
MODEL_DIR = DANE / "model"          # douczone wersje: model/v001, v002 …
ELI = "https://api.sejm.gov.pl/eli/acts"

AKTY = {   # skrót: (rok, poz. pierwotnego aktu, oczekiwany fragment tytułu)
    "KPC": ("DU/1964/296", "Kodeks postępowania cywilnego"),
    "KC": ("DU/1964/93", "Kodeks cywilny"),
    "UKomS": ("DU/2018/771", "o komornikach sądowych"),
    "UKK": ("DU/2018/770", "o kosztach komorniczych"),
    "UKSC": ("DU/2005/1398", "o kosztach sądowych w sprawach cywilnych"),
    "PB": ("DU/1997/939", "Prawo bankowe"),
    "EDOR": ("DU/2020/2320", "o doręczeniach elektronicznych"),
    "KONST": ("DU/1997/483", "Konstytucja"),
    "UPOUA": ("DU/2007/1378", "o pomocy osobom uprawnionym do alimentów"),
}


# ----------------------------------------------------------------------------- pobieranie i cięcie
def http(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": "rag-prawo/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        b = r.read()
    return b if binary else b.decode("utf-8", "replace")


def najnowszy_tj(eli):
    """zwraca (eli tekstu jednolitego, rekord) – najnowszy obwieszczony t.j. albo akt pierwotny"""
    rec = json.loads(http(f"{ELI}/{eli}"))
    tj = [r for r in rec.get("references", {}).get("Inf. o tekście jednolitym", [])]
    best = eli
    if tj:
        best = sorted(tj, key=lambda r: r.get("date", ""))[-1]["id"].replace("DU/", "DU/", 1)
    rec2 = json.loads(http(f"{ELI}/{best}"))
    return best, rec2


def pdf_tekst(data):
    import io
    try:
        from pypdf import PdfReader
    except ImportError:
        sys.exit("Brak pypdf: pip install pypdf")
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)


SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
ART = re.compile(r"(?m)^\s*Art\.\s*(\d+)\s*([a-z]?)\s*(\^?\d*)\s*\.")


def tnij_na_artykuly(tekst, skrot, wersja, status):
    t = tekst.replace(" ", " ")
    t = re.sub(r"(?m)^\s*©Kancelaria Sejmu.*$|^\s*\d{2}\.\d{2}\.\d{4}\s*$|^\s*s\.\s*\d+/\d+\s*$", "", t)
    poz = [(m.start(), m.group(1) + m.group(2) + (("^" + m.group(3).lstrip("^")) if m.group(3).strip("^") else ""))
           for m in ART.finditer(t)]
    out = []
    for i, (p, nr) in enumerate(poz):
        k = poz[i + 1][0] if i + 1 < len(poz) else len(t)
        body = re.sub(r"\s+", " ", t[p:k]).strip()
        if len(body) < 15:
            continue
        out.append({"id": f"{skrot}:{nr}", "akt": skrot, "art": nr, "tekst": body[:4000],
                    "wersja": wersja, "status": status, "uchylony": "(uchylony)" in body[:80]})
    return out


def cmd_ingest(a):
    nowe = []
    for skrot, (eli, tytul) in AKTY.items():
        if a.akty and skrot not in a.akty:
            continue
        try:
            tj, rec = najnowszy_tj(eli)
            if tytul.lower() not in rec.get("title", "").lower():
                print(f"! {skrot}: tytuł nie pasuje ({rec.get('title','')[:60]}) – pomijam"); continue
            pliki = [t for t in rec.get("texts", []) if t.get("type") == "U"] or rec.get("texts", [])
            url = f"{ELI}/{tj}/text/{pliki[0]['type']}/{pliki[0]['fileName']}" if pliki else f"{ELI}/{tj}/text.pdf"
            txt = pdf_tekst(http(url, binary=True))
            zm = [r for r in rec.get("references", {}).get("Akty zmieniające", []) if r.get("date", "") > rec.get("announcementDate", "")]
            status = f"{rec.get('status','?')}; t.j. {tj}; zmian po t.j.: {len(zm)}"
            arts = tnij_na_artykuly(txt, skrot, tj, status)
            nowe += arts
            print(f"✔ {skrot}: {len(arts)} artykułów ({status})")
        except Exception as e:
            print(f"✖ {skrot}: {e}")
    if not nowe:
        sys.exit("Nic nie pobrano.")
    stare = [json.loads(l) for l in KORPUS.open(encoding="utf-8")] if KORPUS.exists() else []
    akty = {x["akt"] for x in nowe}
    razem = [x for x in stare if x["akt"] not in akty] + nowe
    with KORPUS.open("w", encoding="utf-8") as f:
        for x in razem:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    print(f"Korpus: {len(razem)} artykułów → {KORPUS}")


# ----------------------------------------------------------------------------- wektory
class Haszujacy:
    """tryb zapasowy bez modelu: n-gramy znakowe haszowane do 2048 wymiarów"""
    nazwa = "haszujacy-cpu"

    def encode(self, teksty, **_):
        import numpy as np
        V = np.zeros((len(teksty), 2048), dtype="float32")
        for i, t in enumerate(teksty):
            t = " " + re.sub(r"\s+", " ", t.lower()) + " "
            for n in (3, 4, 5):
                for j in range(len(t) - n + 1):
                    h = int(hashlib.md5(t[j:j + n].encode()).hexdigest()[:8], 16)
                    V[i, h % 2048] += 1
        V /= (np.linalg.norm(V, axis=1, keepdims=True) + 1e-9)
        return V


def urzadzenie():
    try:
        import torch
        return "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"


def ostatni_model():
    w = sorted(MODEL_DIR.glob("v*")) if MODEL_DIR.exists() else []
    return str(w[-1]) if w else MODEL_BAZOWY


def model(sciezka=None, zapasowy=False):
    if zapasowy:
        return Haszujacy()
    try:
        from sentence_transformers import SentenceTransformer
        m = SentenceTransformer(sciezka or ostatni_model(), device=urzadzenie())
        m.nazwa = (sciezka or ostatni_model()) + "@" + urzadzenie()
        return m
    except Exception as e:
        print(f"(tryb zapasowy – brak modelu wektorowego: {str(e)[:80]})")
        return Haszujacy()


def pref(M, teksty, rodzaj):
    """modele e5 oczekują prefiksów „query: ” / „passage: ”; mmlw – „zapytanie: ” dla zapytań"""
    n = getattr(M, "nazwa", "")
    if "e5" in n:
        return [("query: " if rodzaj == "q" else "passage: ") + t for t in teksty]
    if "mmlw" in n and rodzaj == "q":
        return ["zapytanie: " + t for t in teksty]
    return teksty


def korpus():
    if not KORPUS.exists():
        sys.exit("Brak korpusu – uruchom: python rag_prawo.py ingest")
    out = [json.loads(l) for l in KORPUS.open(encoding="utf-8")]
    # extra vector-only files (community provisions, error-risk notes) – data only, no rules
    for extra in sorted(DANE.glob("korpus_*.jsonl")):
        out += [json.loads(l) for l in extra.open(encoding="utf-8") if l.strip()]
    return out


def cmd_index(a, M=None):
    import numpy as np, faiss
    K = korpus()
    M = M or model(zapasowy=a.zapasowy)
    E = np.asarray(M.encode(pref(M, [f"{x['akt']} art. {x['art']}: {x['tekst']}" for x in K], "p"), batch_size=32,
                            normalize_embeddings=True, show_progress_bar=False), dtype="float32")
    ix = faiss.IndexFlatIP(E.shape[1]); ix.add(E)
    faiss.write_index(ix, str(DANE / "index.faiss"))
    json.dump({"model": M.nazwa, "n": len(K), "data": dt.datetime.now().isoformat(timespec="seconds")},
              open(DANE / "index.json", "w", encoding="utf-8"))
    print(f"Indeks: {len(K)} artykułów, model {M.nazwa}")
    return ix


# ----------------------------------------------------------------------------- erratum / kontrargumenty
def errata():
    if not ERRATA.exists():
        return []
    return json.load(open(ERRATA, encoding="utf-8"))["bledy"]


def kontra_z_erraty(art_id, tekst_faktu):
    """jeśli kandydat albo fakt trafia we wzorzec znanego błędu – zwróć ostrzeżenie"""
    out = []
    for e in errata():
        if re.search(e["wzorzec"], f"{art_id.replace(':', ' art. ')} {tekst_faktu}", re.I):
            out.append(f"{e['id']}: {e['poprawka']}")
    return out


# ----------------------------------------------------------------------------- szukanie
def fakty_z_walidatora():
    """ustalenia walidatora (DO_OCENY/NARUSZENIE) jako fakty-zapytania"""
    sys.path.insert(0, str(DIR.parent / "walidator"))
    import walidator_egzekucji as W
    cfg, s, z = W.wczytaj(str(PRZYKLAD / "sprawy.json"), str(PRZYKLAD / "zdarzenia.csv"))
    w = W.Walidator(cfg, s, z, dt.date.today()); u = w.run()
    seen, out = set(), []
    for x in u:
        if x["status"] in ("DO_OCENY", "NARUSZENIE") and x["regula"] not in seen:
            seen.add(x["regula"])
            out.append({"id": f"{x['regula']}|{x['data']}|{x['sprawa']}", "tekst": f"{W.REGULY[x['regula']]['nazwa']}: {x['fakt']}"})
    for a_ in w.watki():
        k = a_[0]
        if k not in seen:
            seen.add(k); out.append({"id": f"{k}|{a_[2]}|{a_[1]}", "tekst": a_[3]})
    return out


def cmd_szukaj(a):
    import numpy as np, faiss
    K = korpus()
    if not (DANE / "index.faiss").exists():
        cmd_index(a)
    ix = faiss.read_index(str(DANE / "index.faiss"))
    meta = json.load(open(DANE / "index.json", encoding="utf-8"))
    M = model(zapasowy=a.zapasowy or meta["model"].startswith("haszujacy"))
    F = [{"id": "zapytanie", "tekst": a.pytanie}] if a.pytanie else fakty_z_walidatora()
    Q = np.asarray(M.encode(pref(M, [f["tekst"] for f in F], "q"), normalize_embeddings=True, show_progress_bar=False), dtype="float32")
    S, I = ix.search(Q, a.k * (3 if a.brzegowe else 1))
    L = [f"# Zależności fakt ↔ przepis ({dt.date.today():%d.%m.%Y}) – model {meta['model']}", "",
         "Kandydaci z wyszukiwania wektorowego. To NIE są oceny prawne – to przepisy podobne treścią do faktu. "
         "Oceń je (python rag_prawo.py ocen …), a sesja nauki poprawi kolejne wyniki.", ""]
    for f, s_, i_ in zip(F, S, I):
        L.append(f"## {f['id']}")
        L.append(f"Fakt: {f['tekst']}")
        pary = [(float(sc), K[j]) for sc, j in zip(s_, i_) if j >= 0]
        glowne, brzeg = pary[:a.k], pary[a.k:] if a.brzegowe else []
        for nazwa, lst in (("Widzę zależność", glowne), ("Brzegowe (mniej prawdopodobne)", brzeg)):
            if not lst:
                continue
            L.append(f"**{nazwa}:**")
            for sc, art in lst:
                if art.get("uchylony"):
                    continue
                k_ = kontra_z_erraty(art["id"], f["tekst"])
                kal = waga_spolecznosci(f["id"].split("|")[0], art["id"])
                L.append(f"- {art['akt']} art. {art['art']} (podobieństwo {sc:.2f}{kal}; {art['status']}) – "
                         f"{art['tekst'][:220]}…" + (f"  ⚠ {' | '.join(k_)}" if k_ else ""))
        L.append("")
    txt = "\n".join(L)
    (DANE / "ostatnie_szukanie.md").write_text(txt, encoding="utf-8")
    json.dump([{"fakt": f["tekst"], "fakt_id": f["id"], "kandydaci": [K[j]["id"] for j in i_ if j >= 0]} for f, i_ in zip(F, I)],
              open(DANE / "ostatnie_szukanie.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(txt)


# ----------------------------------------------------------------------------- oceny i nauka
def cmd_ocen(a):
    ost = json.load(open(DANE / "ostatnie_szukanie.json", encoding="utf-8"))
    fakt = next((x for x in ost if x["fakt_id"] == a.fakt_id), None)
    if not fakt:
        sys.exit("Nie ma takiego faktu w ostatnim wyszukiwaniu (podaj fakt_id z nagłówka ##).")
    with OCENY.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"fakt": fakt["fakt"], "fakt_id": a.fakt_id, "art": a.art, "ocena": a.ocena,
                            "wynik": a.wynik or "nieznany", "uwaga": a.uwaga or "",
                            "kiedy": dt.datetime.now().isoformat(timespec="seconds")}, ensure_ascii=False) + "\n")
    print(f"Zapisano: {a.fakt_id} ↔ {a.art} = {a.ocena}")


def recall_at_k(M, testowe, K, k=5):
    import numpy as np
    if not testowe:
        return None
    E = np.asarray(M.encode(pref(M, [f"{x['akt']} art. {x['art']}: {x['tekst']}" for x in K], "p"), normalize_embeddings=True,
                            show_progress_bar=False), dtype="float32")
    ids = [x["id"] for x in K]
    traf = 0
    for o in testowe:
        q = np.asarray(M.encode(pref(M, [o["fakt"]], "q"), normalize_embeddings=True, show_progress_bar=False), dtype="float32")[0]
        top = [ids[j] for j in np.argsort(-E @ q)[:k]]
        traf += o["art"] in top
    return traf / len(testowe)


def cmd_nauka(a):
    K = korpus(); po_id = {x["id"]: x for x in K}
    oc = [json.loads(l) for l in OCENY.open(encoding="utf-8")] if OCENY.exists() else []
    poz = [o for o in oc if o["ocena"] == "trafne" and o["art"] in po_id]
    neg = [o for o in oc if o["ocena"] == "nietrafne" and o["art"] in po_id]
    if len(poz) < 8:
        sys.exit(f"Za mało ocen trafnych do nauki ({len(poz)}; potrzeba co najmniej 8).")
    random.seed(7); random.shuffle(poz)
    nt = max(2, len(poz) // 5); test, uczace = poz[:nt], poz[nt:]
    stary = model()
    r0 = recall_at_k(stary, test, K)
    try:
        from sentence_transformers import InputExample, losses
        from torch.utils.data import DataLoader
    except ImportError:
        sys.exit("Sesja nauki wymaga sentence-transformers i torch (najlepiej z CUDA).")
    ex = [InputExample(texts=[o["fakt"], f"{po_id[o['art']]['akt']} art. {o['art']}: {po_id[o['art']]['tekst']}"]) for o in uczace]
    # przykłady negatywne: oceny „nietrafne” + wzorce błędów z erraty (fakt ↔ przepis, który okazał się zły)
    neg_ex = [InputExample(texts=[o["fakt"], po_id[o["art"]]["tekst"]], label=0.0) for o in neg]
    m = model()
    dl = DataLoader(ex, shuffle=True, batch_size=min(16, len(ex)))
    m.fit(train_objectives=[(dl, losses.MultipleNegativesRankingLoss(m))], epochs=a.epoki, warmup_steps=5, show_progress_bar=False)
    if neg_ex:
        dl2 = DataLoader(neg_ex + [InputExample(texts=e.texts, label=1.0) for e in ex], shuffle=True, batch_size=16)
        m.fit(train_objectives=[(dl2, losses.CosineSimilarityLoss(m))], epochs=1, show_progress_bar=False)
    r1 = recall_at_k(m, test, K)
    wpis = {"kiedy": dt.datetime.now().isoformat(timespec="seconds"), "uczace": len(uczace), "test": len(test),
            "negatywne": len(neg), "recall@5_przed": r0, "recall@5_po": r1, "urzadzenie": urzadzenie()}
    if r1 is not None and r0 is not None and r1 > r0:
        MODEL_DIR.mkdir(exist_ok=True)
        v = MODEL_DIR / f"v{len(list(MODEL_DIR.glob('v*'))) + 1:03d}"
        m.save(str(v)); wpis["zapisano"] = str(v)
        cmd_index(a, M=model(str(v)))
        print(f"Nowa wersja {v.name}: recall@5 {r0:.2f} → {r1:.2f}")
    else:
        wpis["zapisano"] = None
        print(f"Bez zmian: recall@5 {r0} → {r1} – zostaje poprzednia wersja.")
    with HIST.open("a", encoding="utf-8") as f:
        f.write(json.dumps(wpis, ensure_ascii=False) + "\n")


# ----------------------------------------------------------------------------- lint pism
def cmd_lint(a):
    E = errata()
    for p in a.pliki:
        t = Path(p).read_text(encoding="utf-8", errors="replace") if not p.endswith(".pdf") else pdf_tekst(Path(p).read_bytes())
        t1 = re.sub(r"\s+", " ", t)
        traf = []
        for e in E:
            for m_ in re.finditer(e["wzorzec"], t1, re.I):
                if e.get("tylko_pisma_dluznika") and "komornik" in Path(p).name.lower():
                    continue
                ctx = t1[max(0, m_.start() - 80):m_.end() + 80]
                if e.get("wyjatek") and re.search(e["wyjatek"], ctx, re.I):
                    continue          # wyjątek dopisany po fałszywym alarmie
                traf.append((e, ctx))
        print(f"\n== {p}: {len(traf)} trafień")
        for e, ctx in traf:
            print(f"  [{e['id']}] {e['blad']}\n     …{ctx}…\n     → {e['poprawka']}")


# ----------------------------------------------------------------------------- społeczność
def waga_spolecznosci(regula, art_id):
    """kalibracja z tysięcy ocen: (trafne+1)/(wszystkie+2) dla pary reguła ↔ przepis"""
    if not WAGI.exists():
        return ""
    w = json.load(open(WAGI, encoding="utf-8")).get(f"{regula}|{art_id}")
    if not w:
        return ""
    return f"; społeczność: {(w['t'] + 1) / (w['t'] + w['n'] + 2):.2f} przy n={w['t'] + w['n']}, skuteczne w sądzie/u organu: {w.get('s', 0)}"


def cmd_eksport(a):
    """ANONIMOWY eksport ocen do wspólnego zbioru: tylko kod reguły, przepis, ocena, wynik.
    Bez treści faktów, kwot, dat, sygnatur, nazwisk i adresów."""
    if not OCENY.exists():
        sys.exit("Brak ocen.")
    out = []
    for l in OCENY.open(encoding="utf-8"):
        o = json.loads(l)
        regula = (o.get("fakt_id") or "?").split("|")[0]
        if not re.fullmatch(r"[A-Z]\d{1,2}|zapytanie", regula):
            continue
        out.append({"regula": regula, "art": o["art"], "ocena": o["ocena"], "wynik": o.get("wynik", "nieznany"),
                    "miesiac": o.get("kiedy", "")[:7]})
    Path(a.plik).write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n", encoding="utf-8")
    print(f"Zapisano {len(out)} anonimowych ocen → {a.plik} (sprawdź plik przed wysłaniem)")


POLA_OCEN = {"regula", "art", "ocena", "wynik", "miesiac"}


def cmd_importuj(a):
    """łączy wspólne zbiory ocen (od wielu użytkowników) w wagi kalibracji"""
    W_ = json.load(open(WAGI, encoding="utf-8")) if WAGI.exists() else {}
    n = odrzucone = 0
    for p in a.pliki:
        for l in Path(p).read_text(encoding="utf-8").splitlines():
            if not l.strip():
                continue
            # ratings come from other people: only the documented fields and formats are accepted
            try:
                o = json.loads(l)
            except ValueError:
                odrzucone += 1; continue
            if not (isinstance(o, dict) and set(o) <= POLA_OCEN
                    and re.fullmatch(r"[A-Z]\d{1,2}|zapytanie", str(o.get("regula", "")))
                    and re.fullmatch(r"[A-ZĄĆĘŁŃÓŚŹŻa-ząćęłńóśźż]{2,12}:\d{1,5}[a-z¹²³⁴⁵⁶⁷⁸⁹]{0,3}", str(o.get("art", "")))
                    and o.get("ocena") in ("trafne", "nietrafne")
                    and o.get("wynik") in (None, "", "skuteczne", "nieskuteczne", "nieznany")
                    and re.fullmatch(r"(\d{4}-\d{2})?", str(o.get("miesiac") or ""))):
                odrzucone += 1; continue
            k = f"{o['regula']}|{o['art']}"
            w = W_.setdefault(k, {"t": 0, "n": 0, "s": 0})
            w["t" if o["ocena"] == "trafne" else "n"] += 1
            w["s"] += o.get("wynik") == "skuteczne"
            n += 1
    json.dump(W_, open(WAGI, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Zaimportowano {n} ocen; odrzucono {odrzucone} (pola lub format spoza wzoru); par reguła↔przepis: {len(W_)}")


def cmd_dodaj_blad(a):
    """pętla zwrotna: nowy błąd → nowa reguła kontrolna; fałszywy alarm → wyjątek do istniejącej"""
    d = json.load(open(ERRATA, encoding="utf-8"))
    if a.wyjatek_dla:
        e = next((x for x in d["bledy"] if x["id"] == a.wyjatek_dla), None)
        if not e:
            sys.exit("Nie ma takiego id.")
        e["wyjatek"] = (e.get("wyjatek", "") + "|" if e.get("wyjatek") else "") + a.wzorzec
        print(f"{e['id']}: dodano wyjątek „{a.wzorzec}”")
    else:
        re.compile(a.wzorzec)
        nid = f"E{len(d['bledy']) + 1:02d}"
        d["bledy"].append({"id": nid, "wzorzec": a.wzorzec, "blad": a.blad, "poprawka": a.poprawka,
                           "zrodlo": a.zrodlo or "", "wykryto": dt.date.today().isoformat()})
        print(f"Dodano {nid}")
    open(ERRATA, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=2))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--zapasowy", action="store_true", help="wymuś tryb bez modelu (wektory haszujące, CPU)")
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("ingest"); p.add_argument("--akty", nargs="*")
    sp.add_parser("index")
    p = sp.add_parser("szukaj"); p.add_argument("--pytanie"); p.add_argument("-k", type=int, default=5); p.add_argument("--brzegowe", action="store_true")
    p = sp.add_parser("ocen"); p.add_argument("fakt_id"); p.add_argument("art", help="np. KPC:889"); p.add_argument("ocena", choices=["trafne", "nietrafne"]); p.add_argument("--uwaga")
    p.add_argument("--wynik", choices=["skuteczne", "nieskuteczne", "nieznany"], help="co się stało po użyciu tego przepisu (sąd, organ)")
    p = sp.add_parser("eksport", help="anonimowy eksport ocen do wspólnego zbioru"); p.add_argument("plik")
    p = sp.add_parser("importuj", help="wczytaj wspólne zbiory ocen → kalibracja"); p.add_argument("pliki", nargs="+")
    p = sp.add_parser("nauka"); p.add_argument("--epoki", type=int, default=2)
    p = sp.add_parser("lint"); p.add_argument("pliki", nargs="+")
    p = sp.add_parser("dodaj-blad", help="nowa reguła kontrolna albo wyjątek (--wyjatek-dla E13)")
    p.add_argument("wzorzec"); p.add_argument("--blad", default=""); p.add_argument("--poprawka", default="")
    p.add_argument("--zrodlo"); p.add_argument("--wyjatek-dla")
    a = ap.parse_args(argv)
    {"ingest": cmd_ingest, "index": cmd_index, "szukaj": cmd_szukaj, "ocen": cmd_ocen, "nauka": cmd_nauka, "lint": cmd_lint,
     "dodaj-blad": cmd_dodaj_blad, "eksport": cmd_eksport, "importuj": cmd_importuj}[a.cmd](a)


if __name__ == "__main__":
    main()
