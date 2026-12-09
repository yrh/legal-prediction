# Contributing

Scope: **any area of law – this version Polish law only.** Bailiff enforcement is the reference example, not a limit; rule sets for other areas are welcome. Rules and provisions must come from Polish statutes (ELI / Dziennik Ustaw) or Polish case law.

Anyone may change the rules, but every change goes in through a pull request and must pass `python bezpieczenstwo/kontrola.py` (it runs automatically in GitHub Actions). Rules: [SECURITY.md](SECURITY.md).

## Before anything: GDPR (RODO) check comes first
Every change – code, rules, data, documentation, a case for `spolecznosc/` – is checked against GDPR (RODO, Regulation (EU) 2016/679) and the Polish Personal Data Protection Act of 10 May 2018 **before** anything else, and before its legal or technical content is reviewed. If in doubt, the change does not go in.

1. **Is there personal data?** Names, case numbers (*sygnatury*), addresses, PESEL, account numbers, phone numbers, e-mail addresses, real dates and amounts. Data that can still be traced back to a person (pseudonymised data, recital 26 GDPR) is still personal data.
2. **Whose data is it?** Including the other party – in maintenance (*alimenty*) cases this is often a child. A party may publish its own data, not the other party's.
3. **Can it be undone?** Everything merged stays in git history and in the Software Heritage archive; the right to erasure (Art. 17 GDPR) cannot be exercised afterwards. Scans and images (PDF/JPG/PNG) always need manual review.
4. **Does a feature collect, send or store data?** Case data stays on the user's computer (Art. 25 GDPR – data protection by design and by default).

The automated check K1 helps, but it does not replace this step.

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
