# Assumptions, known errors and limits (as they are)

The project is open, so the only limits are those that can be justified. This document describes how things are, not how they should be.

## How the project is built
- The code, tests and documentation are written by **Claude (AI, Anthropic)** across many separate sessions started by the maintainer. No session remembers the previous one; the repository carries the continuity (code, tests, results changelog).
- Nothing runs in the background. Nothing learns on its own between sessions.
- The maintainer (**yrh**) provides data from one real case (anonymised), requirements and verification, and approves every publication.
- Every commit has an author (Claude) and a committer (yrh).

## Project assumptions
- **AI assistant:** built and tested only with Claude (Anthropic). Other assistants are not supported.
0. **Jurisdiction.** The method is jurisdiction-independent. This version ships only Polish law (rules, deadlines, holidays, costs, provisions) as development material; it must not be used for enforcement in any other country until a rule set for that country exists.
1. Fact (data and arithmetic) is separated from thesis (fact + provision + counter-provision). The tool issues no verdicts.
2. Deadlines follow Art. 111 § 1 and Art. 115 of the Civil Code (KC): an instalment due "by X" is in arrears from X+1; a Saturday or public holiday moves the end of the deadline.
3. User data stays on the user's computer and is shared only after anonymisation.
4. Anyone may change rules and dependencies. Every change passes checks K1–K5, and any change in results must be logged publicly.
5. The legal knowledge base accepts only text that matches the official source (Polish Parliament API, ELI).
6. The target model is distributed: no central server, anonymous signals.
7. Communication rule: say less than is actually there.

## Where the project is wrong or cannot do things today
| Area | As it is |
|---|---|
| Data | Rules tested on **one** real case (maintenance payments, two enforcement titles) and synthetic data. Accuracy on other cases is unknown. |
| Community calibration | Designed and partly coded (export/import of ratings). No data yet. Votes do not decide what the law says – statutes and courts do. Votes will be skewed, because mostly people unhappy with their enforcement will upload data. |
| Statistics | Student's t-test with 3–6 observations has little power. The strongest evidence is arithmetic (amounts constant to the cent), not p-values. |
| Asymmetry (sign test) | Counts distinct freeze states only, because one freeze persisting across snapshots is not an independent observation. With 4 states per case the test cannot be significant on its own (minimum two-sided p = 0.125); only several cases together can reach p < 0.05. Shows a systematic cause, never intent. |
| Shared RAG base | Access, four modes and threats are designed (ALGORITHM.md 4f). Not built. A Claude subscription cannot gate access; the base is open to anyone who connects the MCP server. |
| Self-learning, brainstorming | Design only (ALGORITHM.md). No code. |
| Signed signals, participant IDs, aggregation | Distributed **computation** is built (`walidator/rozproszone.py`): only anonymised data (case names S1, S2 …, K1 rules) becomes a task; participants give CPU time and sign shard results with Ed25519; the owner rejects any shard with a bad signature, a different data fingerprint, a missing combination or a failed spot check (a random sample, seeded by the signature, is recomputed). A spot check catches a falsified shard only with some probability unless the sample covers the whole shard (`--probka`). Signed rating signals, reputation and Sybil protection are still design only. |
| Provision verification | The corpus in the repository holds **test excerpts**. Full texts are fetched by `rag_prawo.py ingest` from the Polish Parliament API. Results read from the API may need checking against the Journal of Laws (*Dziennik Ustaw*). |
| Bailiff costs | The tool assumes a 10% buffer (Art. 27 UKK). Actual costs are known only from the bailiff's settlement statement (*karta rozliczeniowa*). |
| Input data | Results are only as good as the data the user enters. An error in a bank statement means an error in the result. |
| Scope | The method is general. The only rule set implemented today is the reference example: Polish bailiff enforcement of periodic payments. Civil and criminal provisions appear only as pointers; full rule sets for other areas are not written yet. Two parts of the fallibility check are still specific to the reference rule set (payment day ±1 variant, exact margin for R2/R3/R8); every new rule set needs its own equivalent. |
| C++ program | Started: only the deadline calendar is ported, with a 1:1 test against Python over 5,844 days, built on Linux and Windows in CI. Rules and installers are still a plan. |
| Docker | Image is defined but not yet built in CI. |
| Row-removal search (wnioski) | Combinations of wrong rows are searched level by level and the search **stops at the first level that adds nothing**. That is a stop rule, not a proof: a finding that needs 3 wrong rows can hide behind an empty level 2 (example: `przyklad/brzegowe`). Since 2026-12-09 an exact margin check covers R2, R3 and R8 without any search; the other rules still rely on the stop rule. |
| Booking order within a day | Bank statements do not show in which order the bailiff booked a payment and a deduction from the same day. Both orders are tested as an assumption; findings that depend on the order are marked ASSUMPTION, and findings that would appear under the other order are listed separately. |
| Allocation of payments | Every payment and deduction is credited to the instalments of its own case, in full. The legal order of allocation (costs first, Art. 1025 KPC; Art. 451 KC) is modelled only in the scenario engine (fee and expense variants), not in the base rules. |
| Notification window (R5) | A notification counts only if it is dated on the day of the act or within 30 days after it; a notification dated before the act is not matched. |
| Badanie (H0 loop) | The "pursue the result" rounds recompute the same data; they do not feed results back, so they stop after round 2. It is a determinism check. R3 and R4 can never reach CONFIRMED there, because one innocent hypothesis (arrears from before the enforcement / content of the title) always needs a document. |
| Language | Documentation is in English; code identifiers and some program output are still Polish. |

## Typical attack vectors (unverified)
The RAG base holds seven typical attack vectors (`rag/dane/korpus_ryzyka.jsonl`): known weak points the other side may use against a finding (manual data entry, split payments, cost buffer, deadline shift under Art. 115 KC, outliers, knowledge date, missing transfers). They are **unverified**: added as vectors only, they change no rule and no result. They are open for AI investigation; the maintainer's position will be added later.

## Limits that stay (and why)
- **No personal data in the repository**: protection of people, GDPR.
- **K1–K5 checks on every change**: protection against injection and silent result changes.
- **Publications under the maintainer's name require his confirmation**: it is his name.
- **The tool issues no verdicts**: it is neither a court nor a legal representative.

Otherwise no limits: code, rules, sample data, results changelog and errors are all public.
