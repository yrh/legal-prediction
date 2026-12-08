# Learning path – close the gaps on this repo (hands-on)

Every skill below has a real place in this project. Read the code, change it, and let CI tell you if you broke something.

| Skill | Where in this repo | Exercise |
|---|---|---|
| Git & GitHub | whole repo, `.github/workflows/` | Create a branch, change one rule text, open a PR, watch CI, resolve a conflict |
| CI/CD | `.github/workflows/kontrola.yml` | Add a job step; break a test on purpose and see CI block the PR |
| Docker | `Dockerfile`, `docker-compose.yml` | `docker build -t legal-prediction .` then `docker run --rm legal-prediction` |
| Python testing | `walidator/test_walidator.py`, `pyproject.toml` | `python -m pytest -q`; write one new test for a deadline on a holiday |
| Code review of AI output | `bezpieczenstwo/kontrola.py` (K1–K5), `bezpieczenstwo/RESULTS_CHANGELOG.md` | Read a commit diff, explain what changed in results and why it is safe |
| Security | `bezpieczenstwo/` | Try to inject a prompt or a spreadsheet formula into `przyklad/zdarzenia.csv` and see K2 block it |
| Modern C++ / CMake | `cpp/` | `cmake -S cpp -B build && cmake --build build && ctest --test-dir build`; port the next function from Python with a 1:1 test |
| Statistics | `walidator/badanie.py` | Change the sample in the t-test and see how p-values behave with n = 3 vs n = 30 |

Status honesty: Docker image is defined but not yet built in CI; C++ core currently covers only the calendar (Art. 111 § 1, Art. 115 KC).
