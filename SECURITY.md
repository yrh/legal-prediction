# Security

## Principles

0. **GDPR (RODO) first.** Every change is checked against GDPR before anything else – see [CONTRIBUTING.md](CONTRIBUTING.md#before-anything-gdpr-rodo-check-comes-first). If in doubt, it does not go in.
1. **Data is anonymised.** No personal data and no identifiable case data goes into the repository or the shared pool. Anyone who wants to share a case first runs it through `walidator/anonimizuj.py`.
2. **Anyone may change the rules.** Rules, weights, errata, the RAG corpus and scenarios can all be changed. Every change goes in through a pull request only.
3. **Every change passes automated security checks.** `bezpieczenstwo/kontrola.py` runs in GitHub Actions on every PR before anyone can merge it:

| Check | What it blocks |
|---|---|
| K1 privacy | bank account numbers, PESEL (Polish national ID), e-mail addresses, phone numbers, addresses |
| K2 injection | prompts for AI models hidden in data ("ignore previous instructions…"), HTML/JavaScript, Python code and shell commands in data, spreadsheet formulas (CSV injection), binary files |
| K3 schema | wrong columns, dates, event types, amounts; overlong fields; invalid JSON |
| K4 code | `eval`, `exec`, `pickle`, `os.system`, `shell=True` and similar outside an allow-list |
| K5 stability | tests must pass; results on the sample data must match the baseline |

K5 exists so that no change can silently shift the results. If a change alters results on purpose, its author updates the baseline (`python bezpieczenstwo/kontrola.py --wzorzec-aktualizuj`) in the same PR. The difference is then written to `bezpieczenstwo/RESULTS_CHANGELOG.md` and is visible in review.

4. **RAG knowledge base – one rule: anyone can submit, only what passes validation gets in.**
   A contribution goes to `spolecznosc/rag_kwarantanna/`, and `bezpieczenstwo/walidacja_rag.py` checks it automatically on every PR:
   - W1 schema,
   - W2 privacy and injection,
   - W3 ≥ 97% match with the text from the Polish Parliament API (ELI),
   - W4 no contradiction with the base,
   - W5 no drop in accuracy on control questions.

   Result: ACCEPTED, REJECTED or PENDING (when the source cannot be reached; nothing gets in).
   Status: W1, W2, W4, W5 are tested; W3 (comparison with the ELI text) runs in CI only when a contribution exists – no contribution has been submitted yet, so W3 has not yet run on real data. A review by Claude in the PR is an addition and never replaces validation.

5. **Contributions to the shared pool** (signals, RAG fragments) will pass additional gates from [ALGORITHM.md](ALGORITHM.md), section 4: quarantine, comparison with the official text, control questions, source reputation. Signals are not implemented yet.

## Reporting a vulnerability

Do not open a public issue. Use **Security → Report a vulnerability** in this repository.
