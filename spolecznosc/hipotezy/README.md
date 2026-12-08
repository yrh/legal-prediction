# Unconfirmed hypotheses (tier 2)

Every community hypothesis (fact pattern → provision) starts here. Format, one JSON per line:

```json
{"id": "H-0001", "wzorzec": "freeze while arrears = 0", "przepis": "art. 889 § 1 KPC",
 "potwierdzenia": [{"id": "<participant ID>", "poziom": "user|document|ruling", "sygnatura": "<case no. for ruling>"}],
 "autor": false}
```

It moves to the GENERAL base only if it has ≥ 100 confirmations from distinct, non-blocked IDs with weighted strength ≥ 150
(user = 1, document = 3, ruling = 10 – a ruling needs a case number), **or** the maintainer adds it (`"autor": true`).
Until participant IDs are signed, only the maintainer path promotes. Check: `python bezpieczenstwo/baza_hipotez.py`.
