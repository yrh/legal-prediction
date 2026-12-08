# RAG quarantine (rag_kwarantanna)

Anyone can add (via pull request) a `.jsonl` file with provisions. One line:

```json
{"akt": "KPC", "art": "1083", "eli": "DU/2024/1568", "tekst": "Art. 1083. § 1. ..."}
```

Fields keep their Polish names: `akt` = act abbreviation, `art` = article number, `eli` = ELI identifier, `tekst` = the provision's text (in Polish, as published).

Only what passes `python bezpieczenstwo/walidacja_rag.py` enters the base:
- W1 schema,
- W2 privacy and injection,
- W3 ≥ 97% match with the text from the Polish Parliament API (ELI),
- W4 no contradiction with the base,
- W5 no drop in accuracy on control questions.

One rule: without validation nothing gets in.
