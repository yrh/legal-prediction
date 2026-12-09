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
