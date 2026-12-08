#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
uwaga.py – remark module: anyone can report a remark at any stage; the maintainer and Claude check it.

Builds a remark, checks it for personal data and injection (same rules as bezpieczenstwo/kontrola.py),
and prints a prefilled GitHub issue link. Nothing is sent automatically – the user opens the link.
Every accepted remark ends up as an erratum, a test or an entry in ASSUMPTIONS.md.

Usage:
  python uwaga.py --gdzie "lawyer_report R4" --co "what is wrong / what it should be" [--rodzaj legal|calc|data|bug|rule|wording|other] [--zrodlo "art. ..."]
"""
import argparse, os, re, sys, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "bezpieczenstwo"))
REPO = "https://github.com/yrh/legal-prediction"
LINK = f"{REPO}/issues/new?template=remark.yml"
STOPKA = f"Report a remark (uwaga) – we check every one: {LINK}"
RODZAJE = {"legal": "Legal error", "calc": "Calculation error", "data": "Data / input handling", "bug": "Tool bug",
           "rule": "Missing rule or scenario", "wording": "Wording / disclaimer", "other": "Other"}

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def sprawdz(tekst):
    """returns list of problems (personal data / injection) – empty list = OK"""
    import kontrola as K
    p = []
    for wz, co in K.PRYWATNOSC + K.WSTRZYKNIECIA:
        if re.search(wz, tekst or ""):
            p.append(co)
    return p


def link(gdzie, co, rodzaj="other", zrodlo=""):
    tekst = f"{gdzie}\n{co}\n{zrodlo}"
    problemy = sprawdz(tekst)
    if problemy:
        return None, problemy
    body = f"**Kind:** {RODZAJE.get(rodzaj, 'Other')}\n\n**Where:** {gdzie}\n\n**What is wrong / what it should be:**\n{co}\n\n**Source:** {zrodlo or '—'}\n"
    q = urllib.parse.urlencode({"title": f"[Remark] {gdzie[:60]}", "body": body, "labels": "remark"})
    return f"{REPO}/issues/new?{q}", []


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--gdzie", required=True); ap.add_argument("--co", required=True)
    ap.add_argument("--rodzaj", default="other", choices=list(RODZAJE)); ap.add_argument("--zrodlo", default="")
    a = ap.parse_args(argv)
    url, problemy = link(a.gdzie, a.co, a.rodzaj, a.zrodlo)
    if problemy:
        print("Remark NOT prepared – remove: " + ", ".join(sorted(set(problemy))))
        return 1
    print("Open this link to submit the remark (nothing is sent automatically):\n" + url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
