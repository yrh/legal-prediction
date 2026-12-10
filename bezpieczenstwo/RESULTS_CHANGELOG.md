# Results changelog (public log)

Every code change that alters results on the sample data adds an entry here: what was added, what was removed, against which snapshot.

## 2026-12-08 – initial snapshot bc0d9893031b

- first results baseline (starting version)

## 2026-12-09 – boundary fixes (sample data: no change, baseline kept)

Found by a ±1 day / ±1 grosz sensitivity run on real (private, not published) data and a synthetic boundary set (`przyklad/brzegowe`).

- **R8**: the window for "instalment covered, still deducted" now ends with the END of the term (Art. 111 § 1 and Art. 115 KC). Before, a deduction on Monday for an instalment due on Sunday was missed. Adds findings where a due date falls on a weekend or holiday.
- **R2**: a freeze snapshot is the complete list for that day; a freeze missing from a later snapshot (released) no longer counts. Before, released freezes inflated the excess (badanie.py already read it this way).
- **Payment day 29–31**: months without that day use their last day; before, the program stopped with an error.
- **Fallibility (omylnosc)**: two findings of the same rule, day and case no longer collapse into one key; a same-day row of another type is a real dependency (only the rule's own evidence type is excused); new assumption variants: booking order within a day, payment day ±1; findings that would APPEAR under an assumption are listed.
- **Conclusions (wnioski)**: identical rows get distinct labels (before, four identical payments were one candidate); exact margin check for R2/R3/R8 reports findings that fall only deeper than the search stop level; wording says "stop rule", not proof.
- **Badanie**: H0a for a deduction uses the same balance as rule R3; the knowledge-date boundary is "strictly after" everywhere (R7, badanie, YES/NO question).

## 2026-12-09 – snapshot bc0d9893031b → 1e257d7a87e0

- **added** (ustalenia): `["R9", "DO_OCENY", "09.06.2026", "Sprawa A"]`
- **added** (ustalenia): `["R9", "DO_OCENY", "09.07.2026", "Sprawa A"]`
- **added** (ustalenia): `["R9", "DO_OCENY", "19.06.2026", "Sprawa B"]`
- **added** (ustalenia): `["R9", "DO_OCENY", "19.07.2026", "Sprawa B"]`
- reason: explain in the commit message ("Why") – a commit without it is rejected in review

## 2026-12-09 – new rule R9 (baseline bc0d9893031b → 1e257d7a87e0)

- **R9 – freeze increased while nothing is in arrears.** A freeze (same freeze ID) grows between two snapshots while the balance at the end of the later snapshot day shows no instalment in arrears. R2 measures the level of a freeze against arrears; R9 records the act of adding to it before anything fell due. A new freeze ID is not counted as growth.
- Sample data: **+4 findings (R9)** – Sprawa A 09.06 and 09.07 (+601,20 zł each), Sprawa B 19.06 and 19.07 (+401,20 zł each), every one the day before the instalment was due and while the case was in overpayment. Nothing removed.
- Status DO_OCENY: the counter-argument (Art. 1083 § 4 KPC, future instalments) is stated in every finding.
