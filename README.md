# wazan \ tajik poetry

[![DOI](https://zenodo.org/badge/1135602419.svg)](https://doi.org/10.5281/zenodo.22807228)

*wazan* (persian/tajik *vazn*, metre) reads tajik poems for metre. for every poem it records whether it follows an ʿarūż metre or is free verse, which metre and form it has, its rhyme and radīf, and its vocabulary. the corpus currently holds the work of farzona and dilorom soliboeva (2,551 poems).

formerly *tajikpoemanalyzer*; old links redirect here.

## data policy

poem texts stay on the computer they were entered on. they are git-ignored and never exported. what is shared is the derived layer, `tajik_corpus/exports/features_public.json`: per poem a text hash, the first line, work, year, metre, form, rhyme, counts. the full backup (`python knowledge_export.py snapshot`) contains the texts and is meant for the research group only (cf. § 60d UrhG).

public page with the derived data: `docs/` (github pages).

## install

```bash
git clone https://github.com/moschle/wazan.git
cd wazan
python3 wazan_app.py        # own window; sets up .venv on first start
```

macos: `bash scripts/mac_app_bauen.sh` puts `wazan.app` into ~/Applications.
without a window: `pip install -r requirements.txt && streamlit run app.py`. tests: `pytest tests/`. docker: `./deploy.sh`.

## what it does

- **start**: upload a .txt or .pdf file (poems split at `*****`, `-----` or two blank lines), or paste one text and analyse it without saving.
- **library**: all poems with status, source and certainty; select one for its analysis and scansion (— long, ∪ short).
- **review**: computed statuses, lowest certainty first; record a reading by hand, which then outranks the computation.
- **compare**: overview by year and metre; profiles per work, author or decade; two groups with cohen's d; word fields; versions of a poem across works.
- **guide and method**: how to use it, background, every rule and threshold.
- **data**: public export, full backup, restore.

interface in english, german and tajik.

## method in short

lines are scanned into long and short syllables and matched against persian hemistich patterns (elwell-sutton 1976, thiesen 1982); a line counts at 85 % agreement, a poem has a metre when 40 % of its lines share one basic measure. a printed line may hold a whole bayt; short-line stanzas are read in pairs. free verse is decided by explicit rules (nimāʾī: varying line length or interspersed short lines while the metre covers only part of the poem). a reading by hand outranks the computation: `data/validierung/` holds the readings (ids and hashes only), and every poem records whether its status is *read* or *computed*. each reading belongs by its hash to a development or a test share; rules are tuned on the development share and checked on the test share (`scripts/methode_pruefen.py`). word fields count base and inflected forms (`wortfelder.py`, checked against the counts printed in the monograph, `tests/`).

## validation

status sources: *counted by hand* (182 poems: hand count of dilorom soliboeva in *stille stürme*, appendix b; hand-scanned samples of farzona), *machine reading* (896 poems read by claude, not checked by a person), *computed* (1,473). a reading outranks the computation; the computed result is always kept (`meter_status_auto`).

agreement of the computed status (free vs. bound) with the hand counts, `python scripts/validierung.py` (public files only):

| set | n | agreement | precision free | recall free |
|---|---|---|---|---|
| farzona, development sample (seed 2026) | 39 | 97.4 % | 100 % | 80.0 % |
| farzona, held-out sample (seed 7) | 36 | 100 % | 100 % | 100 % |
| dilorom, hand count | 107 | 98.1 % | 100 % | 96.9 % |
| all hand counts | 182 | 98.4 % | 100 % | 96.2 % |

machine readings and hand counts overlap in two poems only; the reliability of the machine readings is not established. switches that restore earlier behaviour for comparison (`TPA_*`) are listed on the method page.

## changes since 1.2.0

2.1.0 (5 Dec 2026): sources of every status (hand, machine reading, computed), validation against the hand counts, review page ordered by certainty, scansion by hand for specialists, metre inventory checked against P3R, external checks (Tajik Shahnameh, P3R via ParsTranslit), new interface.


1.2.0 is the version cited in *stille stürme* (anor 28) and stays available under its doi. 2.0 removes measures without a stated basis (literary scores, haiku detection, prose-poetry score, theme and register detection, several free-verse indices, quality score), replaces the weighted free-verse score by rules, lets readings by hand outrank the computation, adds word fields, links versions of a poem following the concordance in the monograph's appendix b, and rebuilds the interface.

## layout

- `analyzer.py`, `persian_meters.py` scansion, metre, rhyme, free verse
- `corpus_core.py` corpus (author, work, poem, attestations, readings)
- `corpus_analysis.py`, `wortfelder.py` comparisons, word fields
- `app.py`, `ansichten/`, `i18n.py` interface; `wazan_app.py` window
- `scripts/` maintenance, reading check, ocr pipeline (`ocr_tesseract.py`)

## contributing

see `CONTRIBUTING.md` and `CODE_OF_CONDUCT.md`.

## cite

see `CITATION.cff`. moritz schlenstedt, orcid 0009-0008-0483-093X.

## licence

code: mit. data: derived data cc-by-4.0; poem texts are not part of this repository.
