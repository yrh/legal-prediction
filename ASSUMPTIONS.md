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
| Signed signals, participant IDs, aggregation | Design only. No code. |
| Provision verification | The corpus in the repository holds **test excerpts**. Full texts are fetched by `rag_prawo.py ingest` from the Polish Parliament API. Results read from the API may need checking against the Journal of Laws (*Dziennik Ustaw*). |
| Bailiff costs | The tool assumes a 10% buffer (Art. 27 UKK). Actual costs are known only from the bailiff's settlement statement (*karta rozliczeniowa*). |
| Input data | Results are only as good as the data the user enters. An error in a bank statement means an error in the result. |
| Scope | The method is general. The only rule set implemented today is the reference example: Polish bailiff enforcement of periodic payments. Civil and criminal provisions appear only as pointers; full rule sets for other areas are not written yet. |
| C++ program | Started: only the deadline calendar is ported, with a 1:1 test against Python over 5,844 days, built on Linux and Windows in CI. Rules and installers are still a plan. |
| Docker | Image is defined but not yet built in CI. |
| Language | Documentation is in English; code identifiers and some program output are still Polish. |

## Typical attack vectors (unverified)
The RAG base holds seven typical attack vectors (`rag/dane/korpus_ryzyka.jsonl`): known weak points the other side may use against a finding (manual data entry, split payments, cost buffer, deadline shift under Art. 115 KC, outliers, knowledge date, missing transfers). They are **unverified**: added as vectors only, they change no rule and no result. They are open for AI investigation; the maintainer's position will be added later.

## Limits that stay (and why)
- **No personal data in the repository**: protection of people, GDPR.
- **K1–K5 checks on every change**: protection against injection and silent result changes.
- **Publications under the maintainer's name require his confirmation**: it is his name.
- **The tool issues no verdicts**: it is neither a court nor a legal representative.

Otherwise no limits: code, rules, sample data, results changelog and errors are all public.
