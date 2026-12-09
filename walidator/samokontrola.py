#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
samokontrola.py – daily self-check: dependency analysis + automatic error detection + status.

Runs once a day (scheduled task / GitHub Actions). No human verification is needed for what it records,
because of one rule:

    AN AUTOMATICALLY DETECTED ERROR CAN ONLY MAKE THE OUTPUT MORE CAUTIOUS – NEVER STRONGER.

While any auto-error is active, the lawyer report (raport_pelnomocnik.py --samokontrola) shows every
CONFIRMED point as PROBABLE and says why. An auto-error never adds a finding, never raises a status and
never changes input data. When the condition disappears the error is marked RESOLVED (kept in the register,
so the history shows what was learned).

Parts
  1. Dependency analysis – for every finding: the input rows, assumptions and scenarios it depends on;
     for every input row: how many findings hang on it (rows to verify first = single points of failure);
     deeper: pairs of rows that remove findings robust to any single error, scenario values that always
     remove a finding, and whether splitting shared transfers between cases removes findings or only moves them.
  2. Automatic checks S1–S8 (each PASS / FAIL):
     S1 determinism        – two identical runs give identical findings and answers
     S2 status guard       – no point is CONFIRMED without at least one finding robust in everything
     S3 errata lint        – no generated text contains a provision recorded as wrong (errata.json)
     S4 no intent claims   – no generated text claims intent (deliberately / celowo / umyślnie …)
     S5 disclaimer         – every generated report carries the "only an aid / Polish law only" notice
     S6 data integrity     – dates parse, cases exist, amounts > 0, no future dates, no duplicate rows
     S7 reproducibility    – same input data as the previous run ⇒ same findings (otherwise the code drifted)
     S8 conclusions        – the tool draws its own conclusions (wnioski.py), drives the row-removal analysis with no
                             limit until a level adds nothing new (a stop rule, not a proof that deeper levels are
                             empty), and recomputes every conclusion independently; a rejected conclusion or an
                             analysis that never reaches the stop rule is a FAIL
  3. Register  – bledy_auto.json: every FAIL becomes an entry (id, date, check, what, effect); resolved
     entries stay with the date they cleared. This is how the tool learns from its own errors.
  4. Status    – status_samokontroli.json + .md: date, data fingerprint, checks, findings, robust count,
     dependency hotspots, active auto-errors.

Usage
  python samokontrola.py --sprawy sprawy.json --zdarzenia zdarzenia.csv [--dzis YYYY-MM-DD]
                         [--rejestr bledy_auto.json] [--status status_samokontroli.json] [--out status_samokontroli.md]
Exit code 0 = all checks PASS, 1 = at least one FAIL (the status is written either way).
"""
import argparse, csv, datetime as dt, hashlib, io, json, os, re, sys
from collections import defaultdict

import walidator_egzekucji as W
import omylnosc as O
import scenariusze as SCN
import badanie as B
import raport_pelnomocnik as RP
import interwencja as I
import wnioski as WN

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

TU = os.path.dirname(os.path.abspath(__file__))
ZAMIAR = re.compile(r"\b(celowo|specjalnie|umyśln\w*|świadomie|deliberate\w*|intentional\w*|on purpose|wilfully|willfully)\b", re.I)
NOTA = re.compile(r"(only an aid|wyłącznie pomocnicze)", re.I)
JURYS = re.compile(r"(Polish law only|tylko prawo polskie)", re.I)
CHECKS = {
    "S1": "determinism", "S2": "status guard (no CONFIRMED without a finding robust in everything)",
    "S3": "errata lint (no provision recorded as wrong)", "S4": "no intent claims in output",
    "S5": "disclaimer in every report (only an aid + Polish law only)", "S6": "data integrity", "S7": "reproducibility vs previous run",
    "S8": "own conclusions fact-checked (recomputed independently, amounts exist in data); row-removal analysis reached its stop rule",
}


def odcisk(*paths):
    h = hashlib.sha256()
    for p in paths:
        h.update(open(p, "rb").read())
    return h.hexdigest()[:16]


def _teksty(cfg, nagl, wiersze, dzis, sp, zd):
    """all generated texts that a user may read"""
    W.ART115 = True
    c, s, z = W.wczytaj(sp, zd)
    w = W.Walidator(c, s, z, W.d(dzis)); u = w.run()
    b = B.Badanie(w); b.run()
    out = {"raport": W.raport(w, u, "data"), "badanie": B.raport(b),
           "pelnomocnik_en": RP.zbuduj(cfg, nagl, wiersze, dzis, "en"),
           "pelnomocnik_pl": RP.zbuduj(cfg, nagl, wiersze, dzis, "pl")}
    try:
        p = I.projekt(w, b)
        if p:
            out["interwencja"] = p
    except Exception as e:                      # a crash of one generator is itself recorded by the caller
        out["interwencja"] = f"__ERROR__ {e}"
    return w, u, out


def zaleznosci(cfg, nagl, wiersze, dzis, sp, zd):
    bu, bp, zw, pw, zz, pz = O.analiza(cfg, nagl, wiersze, dzis)
    c, s, z = W.wczytaj(sp, zd)
    licz, nsc = SCN.odpornosc(c, s, z, W.d(dzis))
    ustalenia = []
    na_wierszu = defaultdict(list)
    for k in sorted(bu, key=lambda x: (x[0], x[3], x[2])):
        sc = licz.get((k[0], k[2], k[3]), 0)
        ustalenia.append(dict(regula=k[0], status=k[1], data=k[2], sprawa=k[3], wiersze=zw.get(k, []),
                              zalozenia=zz.get(k, []), scenariusze=f"{sc}/{nsc}",
                              odporne=not zw.get(k) and not zz.get(k) and sc == nsc))
        for r in zw.get(k, []):
            na_wierszu[r].append(f"{k[0]} {k[2]} {k[3]}")
    hot = sorted(([r, v] for r, v in na_wierszu.items()), key=lambda x: -len(x[1]))
    pyt = [dict(pytanie=q, odp=a, wiersze=pw.get(q, []), zalozenia=pz.get(q, [])) for q, a in bp.items()]
    return ustalenia, hot, pyt, bp


def glebokie(cfg, nagl, wiersze, dzis, sp, zd, ustalenia, hot):
    """Dependencies a person would not list by hand:
    pary     – findings that survive every single-row error but fall when TWO rows are wrong together
               (rows taken from the dependency list; findings robust to single rows only)
    zabojcy  – for each non-robust finding: the scenario value under which it disappears in every combination
    podzial  – shared transfers split between cases: minimum number of findings per case and in total
               (shows whether moving money between cases removes findings or only moves them)"""
    import itertools
    kand = [r for r, _ in hot]
    idx = {l: i for i, l in enumerate(O.etykiety(nagl, wiersze)) if l}
    kand = [r for r in kand if r in idx][:14]
    jedno = {(x["regula"], x["status"], x["data"], x["sprawa"]) for x in ustalenia if not x["wiersze"]}
    pary = []
    for a_, b_ in itertools.combinations(kand, 2):
        rr = [r for i, r in enumerate(wiersze) if i not in (idx[a_], idx[b_])]
        u, _ = O.policz(cfg, nagl, rr, dzis)
        def _wlasny(k, opis):          # own evidence row (same day, case AND evidence type) – not a dependency
            cz = opis.split(" "); d_ = cz[0].split("-")
            return len(d_) == 3 and len(cz) > 1 and k[3] in opis and O.wlasny_dowod(k, f"{d_[2]}.{d_[1]}.{d_[0]}", cz[1], k[3])
        ubyt = sorted(k for k in jedno if k not in u and not _wlasny(k, a_) and not _wlasny(k, b_))
        if ubyt:
            pary.append([a_, b_, [f"{k[0]} {k[2]} {k[3]}" for k in ubyt]])
    c, s, z = W.wczytaj(sp, zd)
    obec = defaultdict(lambda: defaultdict(int)); ile = defaultdict(int)
    podz = defaultdict(lambda: defaultdict(list))
    for sc in SCN.scenariusze():
        w = SCN.SW(c, s, SCN.przydziel(z, sc.podzial), W.d(dzis), sc)
        u = [x for x in w.run() if x["status"] in ("DO_OCENY", "NARUSZENIE")]
        ks = {SCN.klucz(x) for x in u}
        wym = [x.strip() for x in sc.nazwa.split(";")]
        for v in wym:
            ile[v] += 1
            for k in ks:
                obec[k][v] += 1
        licz = defaultdict(int)
        for x in u:
            licz[x["sprawa"]] += 1
        for sid in s:
            podz[sc.podzial][sid].append(licz.get(sid, 0))
        podz[sc.podzial]["*"].append(sum(licz.values()))
    zab = []
    for x in ustalenia:
        if x["odporne"]:
            continue
        k = (x["regula"], x["data"], x["sprawa"])
        z_ = [v for v in ile if obec[k][v] == 0]
        if z_:
            zab.append([f"{k[0]} {k[1]} {k[2]}", z_])
    podzial = {p: {sid: min(v) for sid, v in d.items()} for p, d in podz.items()}
    return dict(pary=pary, zabojcy=zab, podzial=podzial)


def s6_dane(cfg, nagl, wiersze, dzis):
    bl = []
    sprawy = set(cfg.get("sprawy", {}))
    widziane = set()
    for i, r in enumerate(wiersze, 2):
        if not r or (r[0] or "").lstrip().startswith("#"):
            continue
        d = dict(zip(nagl, r))
        try:
            data = dt.date.fromisoformat(d.get("data", ""))
            if data > dt.date.fromisoformat(dzis):
                bl.append(f"line {i}: date {data} is after the analysis date")
        except ValueError:
            bl.append(f"line {i}: date not parseable")
        if d.get("sprawa") and d["sprawa"] not in sprawy and d.get("typ") not in ("PISMO", "UWAGA"):
            bl.append(f"line {i}: case not defined in sprawy.json")
        if d.get("kwota"):
            try:
                if float(d["kwota"].replace(",", ".")) <= 0:
                    bl.append(f"line {i}: amount ≤ 0")
            except ValueError:
                bl.append(f"line {i}: amount not a number")
        t = tuple(r)
        if t in widziane:
            bl.append(f"line {i}: duplicate row")
        widziane.add(t)
    return bl


def sprawdz(sp_path, zd_path, dzis, poprzedni=None, errata_path=None, wer_path=None):
    cfg = json.load(open(sp_path, encoding="utf-8"))
    nagl, wiersze = O._wiersze(zd_path)
    wyn = {}
    # S1 determinism
    a1 = O.policz(cfg, nagl, wiersze, dzis); a2 = O.policz(cfg, nagl, wiersze, dzis)
    wyn["S1"] = [] if a1 == a2 else ["two identical runs differ"]
    w, u, teksty = _teksty(cfg, nagl, wiersze, dzis, sp_path, zd_path)
    # S2 status guard – parse the lawyer report
    s2 = []
    for lang, key, conf in (("en", "pelnomocnik_en", "CONFIRMED IN DATA"), ("pl", "pelnomocnik_pl", "POTWIERDZONE W DANYCH")):
        for m in re.finditer(r"### \d+\. (.+?) — \*\*" + re.escape(conf) + r"\*\* \([^)]*?(\d+)\)", teksty[key]):
            if int(m.group(2)) == 0:
                s2.append(f"{lang}: '{m.group(1)}' CONFIRMED with 0 robust findings")
    wyn["S2"] = s2
    # S3 errata lint
    s3 = []
    ep = errata_path or os.path.join(TU, "errata.json")
    if os.path.exists(ep):
        for e in json.load(open(ep, encoding="utf-8")).get("bledy", []):
            for nazwa, txt in teksty.items():
                # an entry limited to the debtor's own letters applies only to the draft letter, not to analysis
                # reports that describe a discrepancy in documents (found by the first run on real data, 08.12.2026)
                if e.get("tylko_pisma_dluznika") and nazwa != "interwencja":
                    continue
                for linia in txt.splitlines():
                    if re.search(e["wzorzec"], linia, re.I) and not (e.get("wyjatek") and re.search(e["wyjatek"], linia, re.I)):
                        s3.append(f"{nazwa}: {e['id']} – {e['blad']}")
                        break
    wyn["S3"] = s3
    # S4 intent claims / S5 disclaimer
    wyn["S4"] = [f"{n}: '{m.group(0)}'" for n, t in teksty.items() for m in [ZAMIAR.search(t)] if m]
    wyn["S5"] = [f"{n}: 'only an aid' notice missing" for n, t in teksty.items() if not NOTA.search(t)]
    wyn["S5"] += [f"{n}: jurisdiction notice missing" for n, t in teksty.items() if not JURYS.search(t)]
    wyn["S5"] += [f"{n}: generator crashed" for n, t in teksty.items() if t.startswith("__ERROR__")]
    wyn["S6"] = s6_dane(cfg, nagl, wiersze, dzis)
    ustalenia, hot, pyt, bp = zaleznosci(cfg, nagl, wiersze, dzis, sp_path, zd_path)
    fp = odcisk(sp_path, zd_path)
    zbior = sorted(f"{x['regula']}|{x['status']}|{x['data']}|{x['sprawa']}" for x in ustalenia)
    s7 = []
    if poprzedni and poprzedni.get("odcisk_danych") == fp and poprzedni.get("dzis") == dzis:
        if poprzedni.get("ustalenia_klucze") != zbior:
            s7.append("same data and date as the previous run, different findings")
    wyn["S7"] = s7
    gl = glebokie(cfg, nagl, wiersze, dzis, sp_path, zd_path, ustalenia, hot)
    # S8 – the tool's own conclusions: every one recomputed by an independent path; analysis run with no limit
    wn = WN.zbuduj(sp_path, zd_path, dzis, wer_path=wer_path)
    wyn["S8"] = [f"conclusion rejected: {w['t'][:90]}… ({'; '.join(w['bledy'])})" for w in wn["odrzucone"]]
    if not wn["wyczerpanie"]["wyczerpane"]:
        wyn["S8"].append("analysis not exhausted")
    return dict(wyn=wyn, ustalenia=ustalenia, hot=hot, pyt=pyt, odcisk=fp, klucze=zbior, glebokie=gl, wnioski=wn)


def aktualizuj_rejestr(rejestr, wyn, dzis):
    """FAIL -> new or still-active entry; PASS -> active entries of that check become RESOLVED."""
    aktywne = {(e["check"], e["co"]): e for e in rejestr if e["stan"] == "ACTIVE"}
    nowe = []
    for ch, lista in wyn.items():
        for co in lista:
            if (ch, co) in aktywne:
                aktywne[(ch, co)]["ostatnio"] = dzis
                continue
            e = dict(id=f"A{len(rejestr) + len(nowe) + 1:03d}", wykryto=dzis, ostatnio=dzis, check=ch, co=co,
                     skutek="all CONFIRMED points shown as PROBABLE until resolved", stan="ACTIVE")
            nowe.append(e)
    rejestr += nowe
    for (ch, co), e in aktywne.items():
        if co not in wyn.get(ch, []):
            e["stan"] = "RESOLVED"; e["ustapil"] = dzis
    return rejestr, nowe


def status_md(st):
    L = [f"# Self-check status – {st['dzis']}", "",
         "*Runs once a day. Automatically detected errors can only make the output more cautious – never stronger.*", "",
         f"**Result:** {'ALL PASS' if st['wynik'] == 'PASS' else 'FAIL – ' + str(st['aktywne']) + ' active error(s); CONFIRMED is shown as PROBABLE'}  ",
         f"**Run at:** {st['czas']} · **data fingerprint:** `{st['odcisk_danych']}`  ",
         f"**Findings:** {st['ustalen']} · robust in everything: {st['odpornych']} · **active auto-errors:** {st['aktywne']} · "
         f"new today: {st['nowe']} · resolved so far: {st['rozwiazane']}", "",
         "## Checks", "", "| Check | What | Result |", "|---|---|---|"]
    for ch, opis in CHECKS.items():
        r = st["checks"].get(ch, [])
        L.append(f"| {ch} | {opis} | {'PASS' if not r else 'FAIL: ' + '; '.join(r[:3])} |")
    L += ["", "## Dependency analysis – rows the most findings depend on", "",
          "If one of these rows is wrong, every listed finding changes. Rows already confirmed by a source document "
          "(--zweryfikowane) need no further check – the list of rows still to verify is in the conclusions (wnioski).", ""]
    if st["hot"]:
        L += ["| Row | Findings depending on it |", "|---|---|"]
        L += [f"| {r} | {len(v)}: {', '.join(v[:4])}{' …' if len(v) > 4 else ''} |" for r, v in st["hot"][:10]]
    else:
        L.append("No finding depends on another single row.")
    gl = st.get("glebokie") or {}
    if gl.get("pary"):
        L += ["", "## Pairs of rows – findings robust to any single error that fall when two rows are wrong together", "",
              "| Row 1 | Row 2 | Findings that fall |", "|---|---|---|"]
        L += [f"| {a} | {b} | {', '.join(f)} |" for a, b, f in gl["pary"][:25]]
    if gl.get("zabojcy"):
        L += ["", "## Scenario values that remove a finding in every combination", "", "| Finding | Disappears whenever |", "|---|---|"]
        L += [f"| {k} | {'; '.join(v)} |" for k, v in gl["zabojcy"]]
    if gl.get("podzial"):
        L += ["", "## Split of shared transfers between cases – minimum findings over all other assumptions", "",
              "| Split | " + " | ".join(k for k in next(iter(gl["podzial"].values()))) + " |",
              "|---|" + "---|" * len(next(iter(gl["podzial"].values())))]
        L += [f"| {p} | " + " | ".join(str(v) for v in d.values()) + " |" for p, d in gl["podzial"].items()]
        L.append("")
        L.append("`*` = all cases together. If the total minimum stays above zero for every split, moving money between cases only moves findings, it does not remove them.")
    L += ["", "## Findings and what they depend on", "", "| Rule | Date | Case | Rows | Assumptions | Scenarios | Robust |", "|---|---|---|---|---|---|---|"]
    for x in st["ustalenia"]:
        L.append(f"| {x['regula']} | {x['data']} | {x['sprawa']} | {len(x['wiersze']) or '—'} | {'; '.join(x['zalozenia']) or '—'} | "
                 f"{x['scenariusze']} | {'yes' if x['odporne'] else 'no'} |")
    L += ["", "---", "*Report a remark (uwaga) – we check every one: https://github.com/yrh/legal-prediction/issues/new?template=remark.yml*"]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sprawy", default="sprawy.json"); ap.add_argument("--zdarzenia", default="zdarzenia.csv")
    ap.add_argument("--dzis", default=dt.date.today().isoformat())
    ap.add_argument("--rejestr", default="bledy_auto.json"); ap.add_argument("--status", default="status_samokontroli.json")
    ap.add_argument("--out", default="status_samokontroli.md")
    ap.add_argument("--wnioski", default="wnioski.md", help="the tool's own fact-checked conclusions")
    ap.add_argument("--zweryfikowane", help="weryfikacja.csv – rows confirmed by source documents")
    a = ap.parse_args(argv)
    poprz = json.load(open(a.status, encoding="utf-8")) if os.path.exists(a.status) else None
    r = sprawdz(a.sprawy, a.zdarzenia, a.dzis, poprz, wer_path=a.zweryfikowane)
    rej = json.load(open(a.rejestr, encoding="utf-8")) if os.path.exists(a.rejestr) else []
    rej, nowe = aktualizuj_rejestr(rej, r["wyn"], a.dzis)
    json.dump(rej, open(a.rejestr, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    akt = sum(1 for e in rej if e["stan"] == "ACTIVE")
    st = dict(dzis=a.dzis, czas=dt.datetime.now().isoformat(timespec="minutes"), odcisk_danych=r["odcisk"],
              wynik="PASS" if not akt else "FAIL", aktywne=akt, nowe=len(nowe),
              rozwiazane=sum(1 for e in rej if e["stan"] == "RESOLVED"), checks=r["wyn"],
              ustalen=len(r["ustalenia"]), odpornych=sum(1 for x in r["ustalenia"] if x["odporne"]),
              hot=r["hot"], ustalenia=r["ustalenia"], ustalenia_klucze=r["klucze"], glebokie=r["glebokie"])
    json.dump(st, open(a.status, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(a.out, "w", encoding="utf-8").write(status_md(st))
    if a.wnioski:
        open(a.wnioski, "w", encoding="utf-8").write(WN.raport(r["wnioski"]))
    print(f"self-check {st['wynik']}: active {akt}, new {len(nowe)}, findings {st['ustalen']}, robust {st['odpornych']} → {a.out}")
    return 0 if not akt else 1


if __name__ == "__main__":
    sys.exit(main())
