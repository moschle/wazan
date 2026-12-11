# Contributing

Issues and pull requests are welcome at https://github.com/moschle/wazan.

## Reporting a problem

Open an [issue](https://github.com/moschle/wazan/issues). For a wrong classification, give the work, the poem's id or text hash (shown in the Library) and what you expected (free verse or which metre). Quote lines only if you may publish them; a short public-domain or self-written text that shows the same problem is even better. For a crash, give the command, the operating system, the Python version and the error message.

## Getting help

Questions about installing or using wazan, or about the method, are also welcome as issues. The method page in the app (Guide and method) and the [README](README.md) state every rule and threshold.

## Contributing code or data

- **Poem texts never enter the repository.** Contributions of data are readings (`data/validierung/`, id and hash only) or derived features.
- **A new rule must not be tuned on single poems.** Tune it on the development share, report the result on the held-out share (`python scripts/pruefung/methode_pruefen.py`, `python scripts/pruefung/validierung.py`) and keep the old behaviour behind a `TPA_*` switch for comparison.
- **Readings by hand** go into `data/validierung/review.jsonl` with `geprueft_von_mensch: true`; machine readings without it.
- Run `pytest tests/` before a pull request; the CI runs the same.
- Interface strings live in `src/wazan/i18n.py` (English, German, Tajik); add all three.

Everyone taking part is expected to follow the [code of conduct](CODE_OF_CONDUCT.md).

## Maintenance

wazan is maintained by Moritz Schlenstedt, who reviews and merges pull requests. Releases are archived on Zenodo with a DOI for each version.
