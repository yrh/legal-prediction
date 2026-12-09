# Algorithm – design

Status: design, 2026-12-08. Parts already implemented are marked in [ROADMAP.md](ROADMAP.md); everything else here is a plan.

## 0. Core principles

1. **Fact and thesis are separated.** Every result carries one of two labels:
   - **FACT**: something that follows directly from data and arithmetic, with evidence (a data row or a document). Example: seizure on 15 April, instalment due by 15 April.
   - **THESIS**: a legal conclusion linking a fact to a provision. Example: seizure before the instalment was due, Art. 111 § 1 KC. A thesis carries the provision, its verification status and a counter-provision if one exists (e.g. Art. 1083 § 4 KPC).
   The tool never issues a verdict. It shows "I see a dependency" and attaches the provision.
2. **Provision first.** A thesis is built only on a provision whose text was checked against the official source (Polish Parliament API ELI, Journal of Laws) or a published consolidated text, and for amendments as of the date of the event. Provisions not yet checked are marked "to verify". (Today the check is done by hand when a provision is added; automatic re-checking against ELI is part of the daily cycle, which is design only.)
3. **User data never leaves the user's computer.** Only data after `anonimizuj` and anonymous signals (rule, provision, rating, outcome, month) go out.
4. **One method for every area of law.** Bailiff enforcement is the reference example (*wzorzec*): the first rule set, used to build and test the method. It is not a limit and not the prediction itself. Every area (civil, criminal, administrative, …) is meant to be added as a rule set and go through the same method (today the engine is wired to the enforcement rule set; the rule-set interface is on the roadmap): fact vs thesis, dependencies, fallibility, analysis until exhausted, self-check. The planned order of new rule sets (civil → criminal → dependencies between areas, section 6) is a work plan, not a gate. Where no rule set exists yet, the tool still links facts to provisions as pointers for a legal representative, marked "to verify", without verdicts.

## 1. Data model

- **Event**: date, type, case, amount, source, evidence.
- **Title** (*tytuł wykonawczy*): instalment, payment day, first instalment, kind (judgment / settlement), where the deadline comes from.
- **Calendar**: public holidays and Saturdays, giving the end of a deadline per Art. 111 and Art. 115 KC.
- **Provision**: act, article, paragraph, text, version (from–to), source, SHA-256 of the text, verification date.
- **Rule**: condition on events (fact), provision (thesis), counter-provisions, time and amount boundaries.
- **Erratum**: a known reasoning error, the pattern to detect it, exceptions.

## 2. Scan engine (deterministic)

1. Load data and build a timeline with each case's balance for every day (morning and evening).
2. Run rules R1…Rn, which produce FACTS and THESES.
3. **Boundary scan.** For every rule that depends on a date or an amount, the engine checks boundary points itself:
   - dates: d−1, d, d+1 around every deadline, with the end of the deadline shifted per Art. 115 KC,
   - amounts: instalment, instalment + costs, multiples of the instalment, 3/5 (Art. 1083 § 1 KPC), exempt amount.
   Every event on a boundary or on the wrong side of it is a signal. This is the step that detects "seizure on the 15th instead of the 16th".
4. **Inverted weights.** Each signal gets a probability P of being random, from the distribution in community data. The report sorts signals from least probable, because that is where anomalies are. Typical signals stay in the report, lower down.
   - A signal with **P ≤ 0.35** goes to "anomalies", higher P to "typical".
   - The **15% rarest** signals go to the top of the report.
   - Both thresholds are starting values, to be calibrated by the community.
4a. **Boundaries by Student's t-test.**
   - Every numeric boundary (days from deadline, freeze surplus over arrears, constant C in A8, time to forward funds) is tested with Student's t-test (Gosset, 1908) at α = 0.05.
   - One-sample test: mean deviation from the value the law requires, e.g. 0 days from the due date.
   - Two-sample (Welch) test: the period before vs after an event, e.g. before vs after the date the bailiff learned a fact.
   - The report includes a 95% confidence interval from the t distribution.
   - The t distribution handles small samples; one case usually has 5–20 observations, and with 3–6 the test has little power.
   - A test result is a statistical FACT. It becomes a legal thesis only together with a provision.
   - Implementation: SciPy in the prototype (`scipy.stats.ttest_1samp`, `ttest_ind(equal_var=False)`), Boost.Math (`students_t`) in C++. Both must give the same result in tests.
4b. **Asymmetry rule (implemented in `walidator/badanie.py`).**
   - For every case the engine counts in which direction the freezes deviate from arrears + costs, using distinct states only (a freeze that persists across snapshots counts once).
   - Random errors go both ways; one-directional deviations point to a systematic cause. Sign test (binomial, two-sided), per case and for all cases together.
   - The result is a statistical FACT. It never becomes a claim of intent: intent cannot be read from numbers, and a complaint does not need it.
4c. **Boundary patterns – required margin (implemented).** For every distinct freeze state the engine computes the cost margin (as % of arrears) the other side would need to explain it. Arrears = 0 means no margin can explain it: the finding is invariant to the cost assumption. Margins above 100% are also treated as invariant.
4d. **Fallibility (implemented, `walidator/omylnosc.py`).** We assume the analysis can be wrong.
   - Input sensitivity: every event row is removed in turn and everything is recomputed; a finding that changes depends on that row.
   - Assumption sensitivity: cost buffer 0/10/20/50%, Art. 115 KC shift on/off, knowledge date ±30 days.
   - Error propagation: errors recorded in `bledy_analizy.json` (wrong row, wrong assumption) are applied and every changed finding and YES/NO answer is listed.
   - Classes: ROBUST, ROW-DEPENDENT (verify the listed rows first), ASSUMPTION (state the assumption).
   - Production validation (08.12.2026) found a gap: fallibility did not cover the scenario assumptions (fee variants, expenses, split of shared transfers, reading of the due date). The lawyer report now marks a group CONFIRMED only if at least one finding also holds in all 54 scenarios, and shows how many findings are robust in everything.
   - The check already found a defect in the tool itself: with no freeze snapshot after the knowledge date, the answer was "limited: YES" instead of "NO DATA". Fixed.
5. **Scenarios.** For every unknown (no settlement statement, no delivery date) the engine computes all variants. Only what holds in every variant goes into the report ("robust"). The rest is described as depending on the missing document.
6. **Output**: YES / NO / NO DATA questions, with FACT, THESIS, provision and missing evidence under each.

4g. **Daily self-check (implemented, `walidator/samokontrola.py`).** Runs once a day: GitHub Actions on the example data (badge in README), and the user's private scheduled task on his own data.
   - Dependency analysis: for every finding – the input rows, assumptions and scenarios it depends on; for every row – how many findings hang on it (rows to verify first).
   - Deeper dependencies (the ones a person rarely lists by hand): pairs of rows that remove a finding robust to any single error; scenario values that remove a finding in every combination; whether splitting shared transfers between cases removes findings or only moves them from one case to the other.
   - Automatic checks: S1 determinism, S2 status guard (no CONFIRMED without a finding robust in everything), S3 errata lint (no provision recorded as wrong), S4 no intent claims, S5 disclaimer (only an aid + Polish law only) in every report, S6 data integrity, S7 reproducibility against the previous run, S8 the tool's own conclusions fact-checked and the analysis exhausted (below).
   - Conclusions drawn by the tool itself (`walidator/wnioski.py`, check S8): nobody has to ask the next question. Rows are removed in combinations of growing size with no fixed limit, until a level removes nothing new (the analysis is exhausted; the depth is reported). Every conclusion is recomputed by an independent path and every amount in it must exist in the input data; a conclusion that fails is not published and is recorded as an auto-error.
   - From the ground up (`--zweryfikowane weryfikacja.csv`): rows confirmed by a source document (e.g. a bank confirmation under Art. 7 of the Banking Law) are not treated as possible data errors; the exhaustion then searches EVERY remaining row, without pre-selection. The split of a shared transfer stays an assumption even when its total is confirmed.
   - Learning from its own errors: every FAIL is recorded in `bledy_auto.json` (ACTIVE); when it clears it becomes RESOLVED and stays in the history.
   - Safety rule that removes the need for human approval: **an automatically detected error can only make the output more cautious, never stronger.** While an error is ACTIVE, the lawyer report shows every CONFIRMED point as PROBABLE and says why. An auto-error never adds a finding, never raises a status and never changes input data.
   - Status: `status_samokontroli.md` / `.json` – date, data fingerprint, checks, findings, robust count, rows to verify first, active errors.
   - First run (08.12.2026) detected a real gap: the intervention draft lacked the jurisdiction notice (S5). Fixed the same day; the register shows it as RESOLVED.
   - The self-check is fallible too: its first run on real data raised a false S3 alarm (a report describing an address discrepancy, matched against an errata entry limited to the debtor's own letters). S3 now honours each entry's scope and exceptions; recorded and RESOLVED.

## 3. Self-learning (daily cycle) – design only (except 4g)

Once a day, for every user who opted in:

1. **Law update.** Fetch changes from the ELI API since the last run. When a provision's hash changes, every rule and thesis built on it is marked "to be re-verified" and logged.
2. **Continuous scan.** Re-scan all cases with the new calendar and provisions; compare new signals with yesterday's.
3. **Hypothesis generation.** From events that no rule explains, the engine builds rule candidates: constant differences, repeated increments, day shifts (like A8). A candidate is a **THESIS-CANDIDATE** with no reporting power.
   **Brainstorm (language model).** Additional hypotheses come from a language model. Each attempt gets a random temperature T ~ N(μ = 0.9, σ = 0.25), clipped to [0.3, 1.5], with top_p = 0.95, about 50 attempts per cycle, so unlikely ideas also appear. The random seed is stored, so every brainstorm can be reproduced. Randomness applies only to generation; every hypothesis passes the same gates (provision, prediction, t-test, regression). The final report is produced at temperature 0.
4. **Prediction.** Each candidate predicts a future event, e.g. "the freeze on 10 January will grow by X". When new data arrives, the prediction is confirmed or refuted.
   - Confirmed N times on data from M independent users: the candidate goes to legal review (section 4).
   - Refuted: the candidate goes to the errata as a "false pattern" and the system learns from the error.
5. **RAG index.** Fine-tune the retrieval model on (fact → provision) pairs from confirmed theses. Gate: recall@5 on the control set must not drop, otherwise the model reverts.
6. **Errata lint.** Reports and letters are checked for known errors (repealed provision, wrong deadline, wrong paragraph).

Nothing from self-learning changes production rules without the gates in section 4.

## 4. Gates (before anything becomes "knowledge")

| What | Acceptance condition |
|---|---|
| New rule | provision verified against the source + ≥ N confirmed predictions + regression test (old cases give the same results where they should not change) |
| User's RAG fragment | quarantine → text compared with the official source (hash / ELI) → no contradiction with the base → control questions with known answers → only then the index (implemented: W1–W5) |
| Community signal | weight grows with the number of independent sources, falls for sources whose contributions were rejected before (reputation) |
| Thesis in a report | always with a counter-provision if one exists; status DO_OCENY (to be assessed), never "violation" without a court |

Protection against base poisoning:
- duplicates from one source count as 1,
- extreme values are discarded (median, not mean),
- accepted contributions are randomly re-checked.

## 4e. What enriches the RAG base
Only a query whose result the user **confirms** enriches the RAG base, and only as an anonymised (fact pattern → provision) pair. Nothing else is stored: no case data, no names, no amounts, no dates. Purpose: transparency and anonymisation, nothing more.

## 4f. Shared RAG base – access, modes and threats (design)

**Access.** A Claude subscription cannot gate or host a shared base. The base lives in this repository (or a server the MCP server connects to) and is open to anyone who connects the MCP server. The project is tested only with Claude.

**User chooses the mode:**

| Mode | What it does | Gain | Cost |
|---|---|---|---|
| Clean base | official ELI texts and local rules only, no community data | no poisoning risk, reproducible | slower, no shared experience |
| Full analysis | everything computed locally (scan, scenarios, fallibility); community data only as hints | highest certainty | slowest |
| Accelerated | precomputed community index and weights, then mandatory re-check of the top results against the clean base | fast | weights may shift the order, never the result |
| In context | weights only decide ordering and what is shown first; every finding is recomputed | better order for a representative | weights need constant control |

In every mode, **everything is re-checked by weight**: the community base can suggest where to look, it never decides. The final result is always computed locally from the user's data and the official text.

**Threats and safeguards:**
1. **Re-identification** – a rare pattern (e.g. one office's constant +1.20) can identify a bailiff's office and, through it, a debtor. Safeguard: a pattern enters the shared base only after it appears in at least *k* independent sources (k-threshold). Also protects against defamation claims.
2. **Poisoning** – fake confirmations from many accounts. Safeguards: new IDs start near zero weight; identical data from many IDs counts as one source; quarantine.
3. **Selection bias** – mostly dissatisfied people confirm; popular theses get reinforced, rare true anomalies fade. Safeguard: inverted weights (least probable first).
4. **Confirmation ≠ legal truth** – three levels kept separate: confirmed by the user, confirmed by a document, confirmed by a court ruling.
5. **Law changes** – every (pattern → provision) pair carries the provision version and is re-checked after any change in ELI.
6. **Injection through the base** – content from the base reaches the AI model; checks K2/W2 apply also to what the MCP server returns to the model, not only to repository files.

The base only accelerates; it never decides.

## 5. Distributed computation – design only

- Each user computes locally, on their CPU, optionally on CUDA.
- Only a **signal** is sent: (rule, provision, outcome, boundary, month), without case data.
- Aggregation produces the distributions for 2.4 and the confirmation counters for 3.4.
- Aggregation is reproducible: the same set of signals gives the same result for everyone, so anyone can verify it.
- **"Share my data – 1 click"**: anonymisation → preview of what will leave → consent → send. No preview, no sending.
- The user's AI assistant (e.g. on their own subscription) is only an interface: it explains the report and helps prepare data. Computation and gates live in the program, not in the language model, so results are reproducible.

## 5a. Participant identity and co-authorship – design only

- **Unique ID without an account.** On first run the program generates an Ed25519 key pair locally. The participant ID is a hash of the public key.
  - The ID is not derived from any personal data.
  - The private key never leaves the computer.
  - A 24-word backup phrase restores the key.
- **Offline and without AI.** The engine, scan, t-test and anonymisation work locally without AI. Signals wait in a queue on disk, each signed with the key. When the connection returns, the queue sends itself, but only after prior consent and preview.
- **Creating an account later.** The user signs a statement "this ID belongs to this account" with the key. The whole earlier history of signals moves to the account, with its reputation. Without the signature no one can take over someone else's ID.
- **Co-authorship.** Every ID whose contribution passed the gates (section 4) is listed in `CONTRIBUTORS.md`.
  - The entry holds the ID hash or a chosen pseudonym, the number of accepted contributions and their type (signals, cases, RAG fragments, fixes).
  - A real name appears only on explicit request.
  - Claude writes the code. Co-authors contribute data, verification and calibration.
- **Protection against a fake crowd.**
  - A new ID starts with a weight close to zero. Weight grows only with predictions confirmed by other people's data.
  - Many IDs with the same data count as one source. Fingerprints of anonymised data can be compared without revealing the content.

## 6. When an area is "exhausted"

An area (e.g. enforcement) is exhausted when, for K consecutive daily cycles, all three hold:
- no new candidate with a confirmed prediction appears,
- recall@5 on the area's control set ≥ threshold,
- every provision in the area has a current verification.

Then the next area starts: civil law, then criminal law, then the dependencies between them (e.g. the same fact as a tort under Art. 415 KC and as an offence under the Criminal Code). Earlier areas keep running in the daily cycle.

## 7. Native program

- **Language:** C++20, built with CMake. One core, no WSL.
- **Windows:** native program with a standard Windows installer (MSI), signed.
- **Linux:** source code (tar + CMake) plus .deb and .rpm packages. **No snap.**
- **Libraries** (all native on Windows and Linux):
  - SQLite: data, provisions, log,
  - ONNX Runtime: vector model on CPU, optional CUDA provider,
  - hnswlib or FAISS-CPU: vector index,
  - libcurl: ELI API,
  - Qt or a local browser interface (to be decided).
- **Order of work:**
  1. calendar and Art. 115 KC – **done** (`cpp/`, 1:1 test against Python),
  2. port of the scan engine and rules with 1:1 tests,
  3. anonymiser,
  4. RAG (ONNX + index),
  5. daily cycle,
  6. signals and aggregation,
  7. installers.
- The Python prototype remains the reference. Every Python test must give the same result in C++.
