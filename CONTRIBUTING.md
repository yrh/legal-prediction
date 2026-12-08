# Contributing

Scope: **Polish law only.** Rules and provisions must come from Polish statutes (ELI / Dziennik Ustaw) or Polish case law.

Anyone may change the rules, but every change goes in through a pull request and must pass `python bezpieczenstwo/kontrola.py` (it runs automatically in GitHub Actions). Rules: [SECURITY.md](SECURITY.md).

## 0. Remarks (uwagi) – the simplest contribution
Use the issue form [Remark](https://github.com/yrh/legal-prediction/issues/new?template=remark.yml), `python walidator/uwaga.py`, or the MCP tool `report_remark`. Every remark is checked; an accepted remark becomes an erratum, a test or an entry in ASSUMPTIONS.md.

## 1. Ratings
Run `rag/rag_prawo.py szukaj`, rate the findings (`ocen … trafne|nietrafne --wynik skuteczne|nieskuteczne|nieznany`), export them (`eksport`) and add the file to `spolecznosc/` via a pull request. File name: `YYYY-MM_random-id.jsonl`.

## 2. Legal errors (errata)
Found a provision used wrongly or one that does not exist? Add an entry:
```
python rag/rag_prawo.py dodaj-blad "regular expression" --blad "what is wrong" --poprawka "what is right" --zrodlo "act, article, date checked"
```
Every entry needs a source: a consolidated text from ELI/ISAP or a court ruling with its case number.

## 3. New rules and detectors
A rule = a fact from the data + a provision + a counter-argument + what would settle it. Add a test in `walidator/test_walidator.py`. No test, no rule.

## 4. RAG provisions
Add a `.jsonl` file to `spolecznosc/rag_kwarantanna/` (format in that folder's README). It enters the base only after validation W1–W5.

## 5. Privacy
No personal data and no case data goes into the repository: names, case numbers, addresses, account numbers, amounts and dates of real events. Sample data is synthetic.

## Language
Documentation is written in English; Polish appears only as legal terms (definitions), see the glossary in README. Code identifiers and some program output are still Polish – translation is in progress.
