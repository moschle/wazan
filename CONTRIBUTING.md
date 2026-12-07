# contributing

issues and pull requests are welcome at https://github.com/moschle/wazan.

- **poem texts never enter the repository.** contributions of data are readings (`data/validierung/`, id and hash only) or derived features.
- **a new rule must not be tuned on single poems.** tune on the development share, report the result on the held-out share (`python scripts/pruefung/methode_pruefen.py`, `python scripts/pruefung/validierung.py`) and keep the old behaviour behind a `TPA_*` switch for comparison.
- **readings by hand** go into `data/validierung/review.jsonl` with `geprueft_von_mensch: true`; machine readings without it.
- run `pytest tests/` before a pull request; the ci runs the same.
- interface strings live in `i18n.py` (english, german, tajik); add all three.

questions: open an issue.
