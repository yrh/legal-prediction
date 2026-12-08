# Roadmap – phases (status as it is)

Legend: ✅ done (in code, tested) · 🟡 partly done · ⬜ design only / not started

## Phase 1 – Enforcement core (bailiff enforcement, maintenance payments)
- ✅ Day-by-day balance per case (instalments, payments, deductions, freezes)
- ✅ Deadlines per Polish Civil Code (Art. 111 § 1, Art. 115 – Saturdays/holidays)
- ✅ Rules R1–R8, side threads A1–A8, YES/NO questions
- ✅ Boundary scan (day before / day of / day after deadline)
- ✅ Anomaly investigation ("pursue the result"): innocent hypotheses, Student's t-test, GNU Octave cross-check
- ✅ Anonymiser (verified: identical results on anonymised data)
- 🟡 Scenario engine for unknowns (54 variants; in the maintainer's local toolkit, not yet generic in the repo)
- ⬜ More real cases from other people (validation beyond one case)

## Phase 2 – Security and transparency
- ✅ K1–K5 checks on every change in CI (privacy, injection, schema, unsafe code, result stability)
- ✅ Public log of every change in results vs previous snapshot
- ✅ RAG knowledge base: quarantine + validation W1–W5 against the official ELI text
- ✅ Transparent authorship (author: Claude, committer: maintainer)
- ⬜ Signed contributions

## Phase 3 – Community and distribution
- 🟡 Anonymous export/import of ratings
- ⬜ Unique participant ID (Ed25519), offline queue, account linking
- ⬜ Distributed aggregation of signals, reputation, Sybil protection
- ⬜ Daily cycle: law updates, re-scan, hypotheses, predictions checked by later data

## Phase 4 – Native application
- ⬜ C++20 core (CMake), 1:1 tests against the Python prototype
- ⬜ Windows: MSI installer · Linux: sources + .deb/.rpm (no WSL, no snap)

## Phase 5 – Further law areas (each only after the previous one is exhausted)
- ⬜ Civil law (outside enforcement)
- ⬜ Criminal law
- ⬜ Dependencies between areas

Updated with every change. Known errors and limits: [ZALOZENIA.md](ZALOZENIA.md).
