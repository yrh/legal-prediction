# Community (spolecznosc)

- `*.jsonl` – anonymous rating exports (`rag/rag_prawo.py eksport`): rule code, provision, rating, outcome, month. No facts, amounts, dates, names or case numbers.
- `sprawy/` – anonymised cases (output of `walidator/anonimizuj.py`), one folder per case.
- `rag_kwarantanna/` – RAG quarantine: submitted provisions waiting for validation W1–W5.

Everything here passes the checks in [SECURITY.md](../SECURITY.md).
