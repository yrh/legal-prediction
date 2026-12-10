# legal-prediction – finding anomalies in legal cases (method for any area of law)

> 🧭 **Scope: a general method, not a bailiff tool.** The method (fact vs thesis, dependencies, boundary scan, asymmetry, fallibility, analysis until exhausted, self-check) is the same for any area of law. Polish bailiff enforcement is only the **reference example** (*wzorzec*) – the first rule set implemented, used to develop and test the method. It is not a limit: rule sets for other areas (civil, criminal, administrative, tax, labour …) are meant to go through the same method and are welcome ([CONTRIBUTING.md](CONTRIBUTING.md)). Honest status: today the engine is wired directly to the enforcement rule set; a rule-set interface that plugs any area into the same engine is the next step ([ROADMAP.md](ROADMAP.md)).

[![daily self-check](https://github.com/yrh/legal-prediction/actions/workflows/samokontrola.yml/badge.svg)](https://github.com/yrh/legal-prediction/actions/workflows/samokontrola.yml) – once a day: dependency analysis + automatic error checks S1–S8 ([details](ALGORITHM.md), section 4g).

> 🔮 **A prediction tool, not a verdict.** Rules of analysis: [ANALYSIS_RULES.md](ANALYSIS_RULES.md).

> ⚖️ **Only an aid for parties and lawyers – not legal advice.** The tool does not replace a lawyer and creates no client relationship. Every finding and provision must be checked by the user or a qualified lawyer before use. No liability for decisions based on its output. Full text: [DISCLAIMER.md](DISCLAIMER.md).

> 💬 **Remarks (uwagi) – at every stage.** Something looks wrong? [Report a remark](https://github.com/yrh/legal-prediction/issues/new?template=remark.yml) – we check every one. Locally: `python walidator/uwaga.py --gdzie "..." --co "..."`; in Claude: tool `report_remark`. Every report ends with the same link. The maintainer is a programmer, not a lawyer – remarks from lawyers are essential.

> 🏛️ **Practitioners:** lawyers who use the tool may list themselves voluntarily in [PRACTITIONERS.md](PRACTITIONERS.md) (with a link to the official register; not an endorsement).

> 🛡️ **Two-tier knowledge base:** community hypotheses start UNCONFIRMED and reach the GENERAL base only with ≥ 100 distinct non-blocked IDs and enough weighted strength (user / document / court ruling), or when the maintainer adds them. Blocked IDs are ignored everywhere. Until IDs are signed, only the maintainer path promotes. Details: `bezpieczenstwo/baza_hipotez.py`. Compare both bases for the same facts, with differences kept separate: `bezpieczenstwo/porownaj_bazy.py` (only the approved column can support a finding).

> ⚠️ **Jurisdiction: this version contains Polish law only.** The method (fact vs thesis, boundary scan, asymmetry, fallibility check) is the same for any country, but the rules, deadlines, public holidays, cost rules and provisions shipped here are **Polish** (KPC, KC, UKomS, UKK) and serve as development material for the algorithm. **Do not use this version for another country** – results would be wrong. Other jurisdictions need their own rule set. Not legal advice.

> **AI assistant: Claude only.** This project is built, tested and maintained only with Claude (Anthropic). Other AI assistants are not supported and not tested – use them at your own risk.

> **Transparent authorship:** the code, algorithm and documentation are written by **Claude (AI, Anthropic)**, who is the commit *author*. The maintainer (**yrh**) is the *committer*: provides data and requirements, verifies and approves. Every commit shows both fields. Details: [AUTHORS.md](AUTHORS.md). The AI's own report on its work and mistakes: [SELF_REPORT.md](SELF_REPORT.md).

> **Roadmap with honest status:** [ROADMAP.md](ROADMAP.md) · **Assumptions, known errors and limits:** [ASSUMPTIONS.md](ASSUMPTIONS.md) · **Learning path on this repo:** [LEARNING.md](LEARNING.md)

> **Results transparency:** every change that alters results is logged in [bezpieczenstwo/RESULTS_CHANGELOG.md](bezpieczenstwo/RESULTS_CHANGELOG.md) – what changed against the previous snapshot and in which commit. Without that entry the change is blocked.

> **Data is anonymised. Anyone may change the rules. Every change passes automated security checks:** privacy, injection, data schema, unsafe code and result stability. Details: [SECURITY.md](SECURITY.md).

> **RAG knowledge base – one rule:** anyone can submit a legal provision (`spolecznosc/rag_kwarantanna/`), but only what passes validation gets in: match with the official text from the Polish Parliament API (ELI), no injection or personal data, no contradiction with the base, no drop in retrieval accuracy.

> **Distributed (as it is today):** no central server, no central case database. Everyone computes locally (CPU); case data never leaves the user's computer. Working today: anonymiser, anonymous export/import of ratings, checks on every change, distributed computation of the row-combination search with signed and spot-checked shards (`walidator/rozproszone.py`). **In preparation** (described in [ALGORITHM.md](ALGORITHM.md), sections 5 and 5a, no code yet): signed rating signals, distributed aggregation of ratings, the full daily cycle (law updates, hypotheses). The daily self-check already runs (badge above).

An open tool that detects anomalies in legal cases. The reference rule set shipped today covers Polish bailiff enforcement (*egzekucja komornicza*) of periodic payments; civil and criminal provisions are already linked as pointers; full rule sets for other areas are not written yet.

## Why

A party to a case has documents – bank statements, letters, decisions, deadlines – but no tool that puts them next to the law. A lawyer costs money and an authority does not have to explain anything. In the reference example (enforcement) these are statements, freeze snapshots and the bailiff's letters. This project does three things:

1. **Calculates** – whatever the rule set defines; in the reference example: the balance day by day, freezes against what is owed, deductions against the deadlines in the enforcement title (*tytuł wykonawczy*).
2. **Shows dependencies** – "I see a dependency: fact ↔ provision", with the counter-argument and what would settle it. **It never issues a verdict.** Judgment belongs to a lawyer, an authority or a court.
3. **Is meant to learn from users.** Anyone can mark a finding as accurate or not and add whether it worked (court upheld, authority corrected). Ratings can already be exported and imported anonymously. Calibration on many ratings needs data that does not exist yet – today this is an assumption, not a result. Every legal error found goes to the errata register and guards later analyses – this works now.

Free and open. Runs on an ordinary computer (CPU); a CUDA GPU only speeds things up.

## What's inside

Folder and file names are Polish legal/technical terms (see the glossary below).

| Module | What it does |
|---|---|
| `walidator/walidator_egzekucji.py` | rules R1–R9 (forwarding maintenance to the creditor, freezes above what is owed, deductions without arrears, notifications, authority's knowledge, payment before the deadline, freeze increased while nothing is in arrears), side threads A1–A8, YES/NO control questions |
| `walidator/scenariusze.py` | the same data under 54 assumption variants (fee, expenses, split of transfers, due dates) – shows **robust** findings |
| `walidator/razem.py` | several cases as one debt (e.g. two children, two deadlines) |
| `walidator/zaleznosci_dok.py` | dependencies from documents: reply in only some cases, authority address, communication channel (prediction), knowledge date, 3% rate, "arrears" on a day with none, instalments added before the deadline |
| `walidator/badanie.py` | "pursue the result" mode: investigates every anomaly – proposes innocent hypotheses (costs, other case, deadline per Art. 115 KC) and tries to rule them out; Student's t-test (SciPy; cross-checked in GNU Octave when installed). End state: CONFIRMED / EXPLAINED / OPEN (with the document that would settle it) |
| `walidator/raport_pelnomocnik.py` | first-pass report for a legal representative (`--lang en|pl`): ranked list of what to look at first, status CONFIRMED IN DATA / PROBABLE / OPEN, enforcement provisions plus civil and criminal provisions as pointers to examine (never findings), boundary patterns, asymmetry and the documents that would settle open points |
| `walidator/samokontrola.py` | daily self-check: dependency analysis (which rows, assumptions and scenarios every finding depends on; rows to verify first), automatic checks S1–S8, register of detected errors `bledy_auto.json`, status `status_samokontroli.md`. An automatically detected error can only make the output more cautious (CONFIRMED → PROBABLE), never stronger – so it needs no human approval |
| `walidator/wnioski.py` | conclusions drawn by the tool itself: analysis driven with no fixed limit until exhausted (row combinations of growing size), every conclusion recomputed independently and every amount checked against the data; rejected conclusions are never published |
| `walidator/rozproszone.py` | distributed computation: invited participants give CPU time only. The owner of anonymised data cuts the row-combination search into shards (`zadanie`), each participant computes one shard and signs it with a local Ed25519 key (`licz`), the owner merges and spot-checks every shard by recomputation (`polacz`). No server; files travel any way |
| `walidator/omylnosc.py` | fallibility mechanism: removes every input row in turn and varies every assumption (cost buffer, Art. 115 KC shift, knowledge date); each finding gets a class ROBUST / ROW-DEPENDENT / ASSUMPTION; recorded analysis errors (`bledy_analizy.json`) are propagated and every changed finding is listed |
| `walidator/interwencja.py` | intervention draft: when invariant boundary patterns are found, writes a DRAFT request (in Polish, for the authority) to limit the freeze to the amount due – facts and provisions only, no claim of intent; never sent automatically |
| `walidator/anonimizuj.py` | anonymises your data (cases → S1, S2; dates shifted by a multiple of 28 years; amounts × random integer; descriptions and addresses removed) – all rule results stay identical |
| `walidator/errata.json` | register of legal errors – control rules for letters and findings |
| `rag/rag_prawo.py` | RAG: current statute texts from the Polish Parliament API (ELI) → vectors → candidate provisions for each fact; ratings, learning sessions, community export/import, letter lint |
| `bezpieczenstwo/` | security gate K1–K5, RAG validation W1–W5, control questions, results baseline and changelog |
| `cpp/` | native C++20 core (started: deadline calendar, 1:1 test against Python) |
| `przyklad/` | synthetic sample data; example first-pass reports for a legal representative generated from it ([EN](przyklad/raport_pelnomocnik_example_en.md), [PL](przyklad/raport_pelnomocnik_przyklad_pl.md)); `brzegowe/` – boundary set on which the old loop made mistakes |

## Quick start (CPU)

```
pip install -r requirements.txt
python -m pytest -q
python bezpieczenstwo/kontrola.py
cd walidator
python walidator_egzekucji.py --sprawy ../przyklad/sprawy.json --zdarzenia ../przyklad/zdarzenia.csv --out report.md
python scenariusze.py --sprawy ../przyklad/sprawy.json --zdarzenia ../przyklad/zdarzenia.csv
python badanie.py --sprawy ../przyklad/sprawy.json --zdarzenia ../przyklad/zdarzenia.csv
```

Or with Docker: `docker build -t legal-prediction . && docker run --rm legal-prediction`.

Your own data: copy `przyklad/` to a separate folder. **Never commit your own data.** To share your case with others, anonymise it first: `python walidator/anonimizuj.py --sprawy my/sprawy.json --zdarzenia my/zdarzenia.csv --dokumenty my/dokumenty.csv --wyjscie anon/`, then add only `anon/` to `spolecznosc/sprawy/`.

## MCP (use it from Claude)

The tool runs as a local MCP server, so Claude (Claude Desktop or Claude Code) can call it on files on your computer. The server is local (stdio) and makes no network calls; your case data stays on your machine.

Tools: `scan`, `investigate`, `fallibility`, `lawyer_report` (en|pl), `intervention_draft`, `anonymize`.

Claude Desktop – add to `claude_desktop_config.json`:
```json
{
  "mcpServers": {
    "legal-prediction": {
      "command": "python",
      "args": ["/path/to/legal-prediction/mcp/server.py"]
    }
  }
}
```
Claude Code: `claude mcp add legal-prediction -- python /path/to/legal-prediction/mcp/server.py`

Then ask Claude e.g.: *"Run lawyer_report on ~/case/sprawy.json and ~/case/zdarzenia.csv in Polish."*

## Helping calibration

```
python rag/rag_prawo.py ocen "R2|09.05.2026|Sprawa A" KPC:889 trafne --wynik skuteczne
python rag/rag_prawo.py eksport my_ratings.jsonl      # only: rule code, provision, rating, outcome, month
python rag/rag_prawo.py importuj spolecznosc/*.jsonl  # weights from everyone's ratings
```

The export contains no facts, amounts, event dates, case numbers, names or addresses. Check the file before sending.

## Principles

- Provisions only from current consolidated texts (ELI); every finding shows the version.
- Status instead of verdict: `NARUSZENIE` (violation) only where the provision states a threshold explicitly; everything else is `DO_OCENY` (to be assessed).
- Prediction ≠ legal status: conclusions drawn from an authority's behaviour are labelled as predictions.
- An error found once becomes a control rule (errata); a false alarm becomes an exception.
- Communication rule: say less than is actually there.
- We are fallible. Every finding carries its fragility class; a recorded error is propagated to everything that depends on it.
- No claims of intent. The asymmetry of deviations (sign test) is reported as a fact; it shows a systematic cause, never a motive.

This tool is not legal advice.

## Glossary (Polish terms kept as definitions)

| Polish | English |
|---|---|
| komornik | court bailiff |
| egzekucja komornicza | bailiff enforcement |
| alimenty | maintenance (child support) payments |
| tytuł wykonawczy | enforcement title |
| dłużnik / wierzyciel | debtor / creditor |
| zajęcie / blokada | seizure / account freeze |
| zaległość / nadpłata | arrears / overpayment |
| KPC, KC, UKomS, UKK | Code of Civil Procedure, Civil Code, Act on Court Bailiffs, Act on Bailiff Costs |
| walidator, sprawy, zdarzenia, przyklad | validator, cases, events, sample |
| bezpieczenstwo, spolecznosc, rag_kwarantanna | security, community, RAG quarantine |

Code identifiers and some program output are still Polish; translation is in progress.

## Requirements

Python 3.10+, packages in `requirements.txt`. Optional: GNU Octave with the `statistics` package (independent second t-test computation):
- Debian/Ubuntu: `sudo apt install octave octave-statistics`
- Fedora: `sudo dnf install octave octave-statistics`
- Windows: installer from octave.org, then in Octave `pkg install -forge statistics`

C++ core: CMake ≥ 3.20 and a C++20 compiler (GCC, Clang or MSVC).
