# Roadmap – phases (status as it is)

Legend: ✅ done (in code, tested) · 🟡 partly done · ⬜ design only / not started

## Phase 1 – Method + reference rule set (Polish bailiff enforcement)

The method below is general; enforcement is the reference example it was built on, not the scope.

- ⬜ Rule-set interface: plug any area of law into the same engine (facts vs theses, fallibility, exhaustion, self-check). Today the engine calls the enforcement rule set directly.

- ✅ Day-by-day balance per case (instalments, payments, deductions, freezes)
- ✅ Deadlines per Polish Civil Code (Art. 111 § 1, Art. 115 – Saturdays/holidays)
- ✅ Rules R1–R8, side threads A1–A8, YES/NO questions
- ✅ Boundary scan (day before / day of / day after deadline)
- ✅ Anomaly investigation ("pursue the result"): innocent hypotheses, Student's t-test, GNU Octave cross-check
- ✅ First-pass report for a legal representative (EN/PL): what to look at first, status, provisions; civil and criminal law as pointers
- ✅ Fallibility mechanism: leave-one-out on inputs, assumption variants, propagation of recorded errors
- ✅ Own conclusions with fact check, analysis run until exhausted (no fixed limit)
- ✅ Daily self-check: dependency analysis, automatic checks S1–S8, self-recorded error register (errors only lower confidence), daily status
- ✅ Intervention draft: a detected boundary pattern is never ignored – a draft request to limit the freeze is generated for the user
- ✅ Boundary patterns: margin the other side would need; invariance to the cost assumption
- ✅ Asymmetry rule: direction of deviations with a sign test (fact, not intent)
- ✅ Anonymiser (verified: identical results on anonymised data)
- ✅ Scenario engine for unknowns (54 variants, `walidator/scenariusze.py`)
- ⬜ More real cases from other people (validation beyond one case)

## Phase 2 – Security and transparency
- ✅ pytest, pyproject, Docker definition (image not yet built in CI)
- ✅ K1–K5 checks on every change in CI (privacy, injection, schema, unsafe code, result stability)
- ✅ Public log of every change in results vs previous snapshot
- ✅ RAG knowledge base: quarantine + validation W1–W5 against the official ELI text
- ✅ Transparent authorship (author: Claude, committer: maintainer)
- ✅ All documentation in English (Polish only as legal terms)
- ⬜ Signed contributions
- ⬜ Code identifiers and program output in English

## Phase 3 – Community and distribution
- 🟡 Anonymous export/import of ratings
- 🟡 Unique participant ID (Ed25519): done for distributed computation (`walidator/rozproszone.py`); offline queue and account linking not built
- 🟡 Distributed computation: participants give CPU time only – signed shard results, spot-check recomputation, merge without a server (`walidator/rozproszone.py`). Aggregation of rating signals, reputation and Sybil protection not built
- ⬜ Rest of the daily cycle: law updates, hypotheses, predictions checked by later data (the daily self-check already runs)

## Phase 3a – Integration
- ✅ Remark module (uwagi): issue form, `uwaga.py`, MCP `report_remark`, link at the end of every report
- ✅ Local MCP server (stdio): scan, investigate, fallibility, lawyer_report, intervention_draft, anonymize

## Phase 3b – Shared base (design, not built)
- ⬜ Modes: clean base / full analysis / accelerated / in context – everything re-checked by weight
- ✅ Two-tier base: UNCONFIRMED → GENERAL only with ≥ 100 distinct non-blocked IDs + weighted strength, or by the maintainer; ID blocklist (community path inactive until IDs are signed)
- ✅ Approved vs unapproved base comparison: same query, differences separated (BOTH / APPROVED ONLY / UNAPPROVED ONLY – unverified)
- ✅ Voluntary practitioner list (PRACTITIONERS.md) with register-link check
- ⬜ k-threshold for patterns entering the shared base (anti re-identification)
- ⬜ Three confirmation levels: user / document / court ruling
- ⬜ Provision version on every pair, re-check after ELI changes
- ⬜ K2/W2 checks on MCP output returned to the model

## Phase 4 – Native application
- 🟡 C++20 core (CMake): calendar ported (Art. 111 § 1, Art. 115 KC), 1:1 test against Python on 5,844 days; built in CI on Linux and Windows (MSVC). Rules engine not ported yet
- ⬜ Windows: MSI installer · Linux: sources + .deb/.rpm (no WSL, no snap)

## Phase 5 – Further law areas (each only after the previous one is exhausted)
- ⬜ Civil law (outside enforcement)
- ⬜ Criminal law
- ⬜ Dependencies between areas

Updated with every change. Known errors and limits: [ASSUMPTIONS.md](ASSUMPTIONS.md).
