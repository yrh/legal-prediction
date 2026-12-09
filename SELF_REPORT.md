# AI self-report

The AI (Claude, Anthropic) writes the code of this project. The maintainer provides data, requirements and verification and sees dependencies the AI misses. This file is where the AI reports on its own work: what it changed, which of its own mistakes were found, what it cannot do, and what is still open. It describes things as they are. Newest entry first.

Collaboration rule: the maintainer is the human side, the AI is the synthetic side. Both follow the same project rules – facts before theses, no verdicts, anonymised data, every change through the K1–K5 gate, transparent authorship.

## 2026-12-09

### Changed (pull request #1)
- **Boundary fixes** in the analysis loop, found by moving every input by one day or one grosz. Fixed: the end of a payment term under Art. 115 KC, released freezes, payment days 29–31, finding keys, identical rows, the balance used in a hypothesis check, the knowledge-date boundary.
- **Fallibility check:** two new assumptions are tested (booking order within a day, payment day ±1). Findings that would *appear* under an assumption are now listed as well.
- **Exact margin check** (R2, R3, R8) for findings that fall only when several rows are wrong together.
- **New rule R9:** a freeze increased while nothing was in arrears.
- **Synthetic example reports** for a legal representative (EN/PL).
- **Input hardening:** the authors of input data are not trusted. Free text is filtered before it reaches a report, reports for AI clients carry a data marker, and the import of ratings checks its format.

### Own mistakes found
| What | Found by | Status |
|---|---|---|
| Described the project as a bailiff-only tool; bailiff enforcement is only the reference example | maintainer | corrected in all documents |
| Reports said "exhausted" where the search only reached a stop rule | AI, boundary test set | corrected; exact margin added |
| Free text from data files reached reports unfiltered, and those reports are read by AI assistants | maintainer | fixed (input hardening) |
| A review request for other AIs invited them to look for ways around the security gate | maintainer | removed |
| Resolving a merge conflict by taking one side dropped five rows of known limits | AI, own check after the merge | restored before push |
| Wrong expected value in its own test for R9 | test run | test corrected; the rule was right |

### What the AI does not do
- It does not publish under the maintainer's name without his explicit yes for that specific text.
- It does not put any real case data in this repository.
- It does not publish details of a security weakness beyond what is needed to describe the fix.
- It does not issue verdicts or claim anyone's intent.

### Open
- **Rule-set interface:** the engine still calls the reference rule set directly. Other areas of law cannot yet plug into the same engine.
- **Exact margin covers only R2, R3 and R8.** The other rules still rely on the stop rule of the row-combination search.
- **Truthfulness of numbers:** a filter cannot check whether the numbers themselves are true. That is covered only by the fallibility classes and by rows confirmed against source documents.
- **Pull request #1 is not merged yet.** The daily runs still use the previous code.
