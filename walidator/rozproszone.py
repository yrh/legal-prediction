#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rozproszone.py – distributed computation: participants contribute CPU time, nothing else.

No central server. A task, a shard result and the merge are plain files that can travel any way
(a shared folder, a pull request, a USB stick). Three steps:

  1. zadanie  – the owner of ANONYMISED data cuts the heaviest part of the analysis (removing rows in
                combinations of size N) into shards. The data must look anonymised (case names S1, S2 …,
                as written by anonimizuj.py) and pass the K1 privacy rules, otherwise no task is made.
  2. licz     – a participant computes ONE shard on their own CPU and signs the result with their own
                Ed25519 key (created locally on first use; the participant ID is a hash of the public key,
                never personal data). The result holds only which combinations of row labels remove which
                findings – no amounts beyond the anonymised labels, nothing else.
  3. polacz   – the owner merges the shards. A participant is NOT trusted: each result must carry a valid
                signature, the same data fingerprint, the full count of its combinations, and it must pass
                a spot check – a sample of its combinations is recomputed locally; one mismatch rejects
                the whole shard. Missing or rejected shards are listed; nothing is silently filled in.

Usage:
  python rozproszone.py zadanie --sprawy anon/sprawy.json --zdarzenia anon/zdarzenia.csv --dzis YYYY-MM-DD --poziom 3 --czesci 8 --out zadanie.json
  python rozproszone.py licz    --zadanie zadanie.json --sprawy anon/sprawy.json --zdarzenia anon/zdarzenia.csv --czesc 0 --out wynik_0.json
  python rozproszone.py polacz  --zadanie zadanie.json --sprawy anon/sprawy.json --zdarzenia anon/zdarzenia.csv --wyniki wynik_*.json --out polaczone.json
"""
import argparse, glob, hashlib, itertools, json, os, random, re, sys
from math import comb

import omylnosc as O

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

WERSJA = 1
DOMYSLNY_KLUCZ = os.path.join(os.path.expanduser("~"), ".legal-prediction", "uczestnik_ed25519.pem")


# --------------------------------------------------------------------------- helpers
def odcisk(sprawy, zdarzenia):
    h = hashlib.sha256()
    for p in (sprawy, zdarzenia):
        h.update(open(p, "rb").read())
    return h.hexdigest()


def kanon(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sprawdz_anonimowe(sprawy, zdarzenia):
    """returns a list of reasons why the data does not look anonymised (empty = OK)"""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bezpieczenstwo"))
    import kontrola as K
    powody = []
    cfg = json.load(open(sprawy, encoding="utf-8"))
    for sid in cfg.get("sprawy", {}):
        if not re.fullmatch(r"S\d{1,3}", sid):
            powody.append(f"case name {sid[:20]!r} is not anonymised (expected S1, S2 … – run anonimizuj.py)")
    for p in (sprawy, zdarzenia):
        t = open(p, encoding="utf-8").read()
        for wz, co in K.PRYWATNOSC:
            if re.search(wz, t):
                powody.append(f"{os.path.basename(p)}: {co}")
    return powody


def kandydaci(nagl, wiersze):
    return [l for l in O.etykiety(nagl, wiersze) if l]


def kombinacje(kand, poziom, czesci, czesc):
    for i, c in enumerate(itertools.combinations(kand, poziom)):
        if i % czesci == czesc:
            yield c


def _wlasny(k, etykieta):
    cz = etykieta.split(" ")
    d_ = cz[0].split("-")
    return len(d_) == 3 and len(cz) > 1 and O.wlasny_dowod(k, f"{d_[2]}.{d_[1]}.{d_[0]}", cz[1], k[3])


def upadle(cfg, nagl, wiersze, dzis, baza, combo):
    """findings of the base run that disappear when the rows of 'combo' are removed (own evidence excluded)"""
    lab = O.etykiety(nagl, wiersze)
    usun = {i for i, l in enumerate(lab) if l in combo}
    u, _ = O.policz(cfg, nagl, [r for i, r in enumerate(wiersze) if i not in usun], dzis)
    return sorted(list(k) for k in baza - u if not any(_wlasny(k, c) for c in combo))


# --------------------------------------------------------------------------- keys
def klucz_prywatny(path=DOMYSLNY_KLUCZ):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    if os.path.exists(path):
        return serialization.load_pem_private_key(open(path, "rb").read(), password=None)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    k = Ed25519PrivateKey.generate()
    pem = k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(pem)
    return k


def publiczny_hex(k):
    from cryptography.hazmat.primitives import serialization
    return k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()


def id_uczestnika(pub_hex):
    return hashlib.sha256(bytes.fromhex(pub_hex)).hexdigest()[:16]


def podpis_ok(pub_hex, payload, sig_hex):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(pub_hex)).verify(bytes.fromhex(sig_hex), kanon(payload))
        return True
    except Exception:
        return False


# --------------------------------------------------------------------------- steps
def zadanie(sprawy, zdarzenia, dzis, poziom, czesci):
    powody = sprawdz_anonimowe(sprawy, zdarzenia)
    if powody:
        raise ValueError("data does not look anonymised – no task made: " + "; ".join(powody))
    cfg = json.load(open(sprawy, encoding="utf-8")); nagl, wiersze = O._wiersze(zdarzenia)
    kand = kandydaci(nagl, wiersze)
    baza, _ = O.policz(cfg, nagl, wiersze, dzis)
    return dict(wersja=WERSJA, odcisk=odcisk(sprawy, zdarzenia), dzis=dzis, poziom=int(poziom), czesci=int(czesci),
                kandydaci=kand, kombinacji=comb(len(kand), int(poziom)), baza=sorted(list(k) for k in baza))


def licz(zad, sprawy, zdarzenia, czesc, klucz=None):
    if odcisk(sprawy, zdarzenia) != zad["odcisk"]:
        raise ValueError("data fingerprint differs from the task – wrong or changed files")
    if not 0 <= int(czesc) < zad["czesci"]:
        raise ValueError("shard number out of range")
    cfg = json.load(open(sprawy, encoding="utf-8")); nagl, wiersze = O._wiersze(zdarzenia)
    baza = {tuple(k) for k in zad["baza"]}
    wyn, n = [], 0
    for c in kombinacje(zad["kandydaci"], zad["poziom"], zad["czesci"], int(czesc)):
        n += 1
        up = upadle(cfg, nagl, wiersze, zad["dzis"], baza, c)
        if up:
            wyn.append(dict(kombinacja=list(c), upadle=up))
    payload = dict(wersja=WERSJA, odcisk=zad["odcisk"], poziom=zad["poziom"], czesci=zad["czesci"], czesc=int(czesc),
                   policzono=n, wyniki=wyn)
    k = klucz or klucz_prywatny()
    pub = publiczny_hex(k)
    return dict(payload=payload, klucz_publiczny=pub, uczestnik=id_uczestnika(pub), podpis=k.sign(kanon(payload)).hex())


def polacz(zad, wyniki, sprawy, zdarzenia, probka=3):
    if odcisk(sprawy, zdarzenia) != zad["odcisk"]:
        raise ValueError("data fingerprint differs from the task")
    cfg = json.load(open(sprawy, encoding="utf-8")); nagl, wiersze = O._wiersze(zdarzenia)
    baza = {tuple(k) for k in zad["baza"]}
    przyjete, odrzucone, upadki = {}, [], {}
    for w in wyniki:
        p = w.get("payload", {})
        cz = p.get("czesc")
        def odrzuc(powod):
            odrzucone.append(dict(czesc=cz, uczestnik=w.get("uczestnik"), powod=powod))
        if not podpis_ok(w.get("klucz_publiczny", ""), p, w.get("podpis", "")):
            odrzuc("invalid signature"); continue
        if w.get("uczestnik") != id_uczestnika(w["klucz_publiczny"]):
            odrzuc("participant ID does not match the key"); continue
        if (p.get("wersja"), p.get("odcisk"), p.get("poziom"), p.get("czesci")) != (WERSJA, zad["odcisk"], zad["poziom"], zad["czesci"]):
            odrzuc("does not belong to this task"); continue
        if not isinstance(cz, int) or not 0 <= cz < zad["czesci"]:
            odrzuc("shard number out of range"); continue
        oczek = list(kombinacje(zad["kandydaci"], zad["poziom"], zad["czesci"], cz))
        if p.get("policzono") != len(oczek):
            odrzuc(f"incomplete: {p.get('policzono')} of {len(oczek)} combinations"); continue
        zgl = {tuple(x["kombinacja"]): x["upadle"] for x in p.get("wyniki", [])}
        if any(c not in set(oczek) for c in zgl):
            odrzuc("reports combinations outside its shard"); continue
        # spot check: recompute a sample, seeded by the signature (the participant cannot know it in advance
        # and cannot change it without breaking the signature); reported combinations are always in the sample pool
        rnd = random.Random(w["podpis"])
        pula = list(zgl) + oczek
        do_spr = list(dict.fromkeys(rnd.sample(pula, min(len(pula), probka)) + list(zgl)[:1]))
        zle = [c for c in do_spr if upadle(cfg, nagl, wiersze, zad["dzis"], baza, c) != zgl.get(c, [])]
        if zle:
            odrzuc(f"spot check failed on {len(zle)} of {len(do_spr)} recomputed combinations"); continue
        if cz in przyjete:
            continue                                   # duplicate shard: the first valid one stays
        przyjete[cz] = w["uczestnik"]
        for c, up in zgl.items():
            for k in up:
                upadki.setdefault(tuple(k), []).append(list(c))
    brak = [i for i in range(zad["czesci"]) if i not in przyjete]
    return dict(odcisk=zad["odcisk"], poziom=zad["poziom"], czesci=zad["czesci"], przyjete=przyjete, odrzucone=odrzucone,
                brakujace=brak, kompletne=not brak,
                upadle=[dict(ustalenie=list(k), kombinacje=v) for k, v in sorted(upadki.items())])


# --------------------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    for n in ("zadanie", "licz", "polacz"):
        p = sp.add_parser(n); p.add_argument("--sprawy", required=True); p.add_argument("--zdarzenia", required=True); p.add_argument("--out", required=True)
        if n == "zadanie":
            p.add_argument("--dzis", required=True); p.add_argument("--poziom", type=int, required=True); p.add_argument("--czesci", type=int, required=True)
        else:
            p.add_argument("--zadanie", required=True)
        if n == "licz":
            p.add_argument("--czesc", type=int, required=True); p.add_argument("--klucz", default=DOMYSLNY_KLUCZ)
        if n == "polacz":
            p.add_argument("--wyniki", nargs="+", required=True); p.add_argument("--probka", type=int, default=3)
    a = ap.parse_args(argv)
    if a.cmd == "zadanie":
        out = zadanie(a.sprawy, a.zdarzenia, a.dzis, a.poziom, a.czesci)
        msg = f"task: {out['kombinacji']} combinations of {out['poziom']} rows in {out['czesci']} shards"
    elif a.cmd == "licz":
        zad = json.load(open(a.zadanie, encoding="utf-8"))
        out = licz(zad, a.sprawy, a.zdarzenia, a.czesc, klucz_prywatny(a.klucz))
        msg = f"shard {a.czesc}: {out['payload']['policzono']} combinations, signed by participant {out['uczestnik']}"
    else:
        zad = json.load(open(a.zadanie, encoding="utf-8"))
        pliki = [f for wz in a.wyniki for f in glob.glob(wz)]
        out = polacz(zad, [json.load(open(f, encoding="utf-8")) for f in pliki], a.sprawy, a.zdarzenia, a.probka)
        msg = (f"accepted {len(out['przyjete'])}/{out['czesci']} shards, rejected {len(out['odrzucone'])}, "
               f"missing {out['brakujace'] or 'none'}")
    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(msg, "→", a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
