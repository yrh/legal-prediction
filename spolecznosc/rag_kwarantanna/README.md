# Kwarantanna RAG

Tu każdy może dodać (pull request) plik `.jsonl` z fragmentami przepisów. Jeden wiersz to:

```json
{"akt": "KPC", "art": "1083", "eli": "DU/2024/1568", "tekst": "Art. 1083. § 1. ..."}
```

Do bazy wchodzi tylko to, co przejdzie `python bezpieczenstwo/walidacja_rag.py`:
- W1 schemat,
- W2 prywatność i wstrzyknięcia,
- W3 zgodność ≥ 97% z tekstem z API Sejmu (ELI),
- W4 brak sprzeczności z bazą,
- W5 trafność na pytaniach kontrolnych nie spada.

Zasada jest jedna: bez walidacji nic nie wchodzi.
