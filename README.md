# wazan

**Metre and free verse in Tajik poetry**

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.22807228.svg)](https://doi.org/10.5281/zenodo.22807228)
[![tests](https://github.com/moschle/wazan/actions/workflows/tests.yml/badge.svg)](https://github.com/moschle/wazan/actions/workflows/tests.yml)
[![licence: MIT](https://img.shields.io/badge/licence-MIT-black.svg)](LICENSE)

*wazan* (Persian/Tajik *vazn*, ‘metre’) is a tool for building and analysing a corpus of Tajik poetry. For every poem it determines whether the poem follows a quantitative ʿarūż metre or is written in free verse, and records the metre, form, rhyme (qāfiya), refrain (radīf) and vocabulary. Readings by hand take precedence over the computation, and every poem records where its classification comes from.

The corpus currently holds 24,861 poems from 112 works by 50 poets, from Farzona, Dilorom Soliboeva, Muʾmin Qanoat and Gulnoz, with whom it began, to Lohuti and the poets of the 2020s. It covers the lyric texts of volumes that appeared as volumes of poems. Paratexts and texts of other genres (prose, drama, translations) are left out and documented for each volume in [`data/import/BAENDE.md`](data/import/BAENDE.md), with the wording of the imprint; for 17 volumes the book names no genre, which is stated there. The volumes were compared with their printed tables of contents; 11 have none, and in some others the script recognised only a few entries. Therefore every printed verse line of the 105 scanned or typeset volumes was also matched against the corpus: 99.6 % of 488,292 lines are found there ([`data/import/abdeckung.tsv`](data/import/abdeckung.tsv)). 9,561 poems, in 36 volumes, form a random comparison group drawn from kitobkhon.net (seed 20261219, at most ten volumes per decade and one per poet, only poets not otherwise in the corpus; drawn first with five per decade, `data/vergleichsgruppe_zufall_2026-12-18/ziehung.tsv`, then continued in the same order, `ziehung_10.tsv`; no further suitable volumes exist for the 1960s and 1980s, none at all for the 1950s, 1970s and 1990s); the works carry `"gruppe": "zufallsvergleich"` and are reported apart. 1,951 entries of the corpus are single verses (form `einzelvers`, a bayt printed as a piece of its own). Computed status free / bound / not recognised: 13.9 / 83.9 / 2.3 % of all poems (13.7 / 84.2 / 2.1 % without the single verses); random comparison group 7.6 / 90.1 / 2.3 % (6.7 / 91.4 / 1.9 %); the rest of the corpus 17.8 / 80.0 / 2.3 % (18.1 / 79.6 / 2.3 %). wazan was developed for the study [*stille stürme*](https://www.degruyterbrill.com/document/isbn/9783112284926/html) (De Gruyter Brill, ANOR 28, open access, April 2027) and was formerly called *tajikpoemanalyzer*; old links redirect here.

**Public data (no poem texts):** [moschle.github.io/wazan](https://moschle.github.io/wazan/)

---

## Contents

- [Quick start](#quick-start)
- [Using the app](#using-the-app)
- [Method](#method)
- [Validation](#validation)
- [Data policy](#data-policy)
- [Reproducing the figures](#reproducing-the-figures)
- [Project layout](#project-layout)
- [Versions and citation](#versions-and-citation)
- [Contributing, licence, acknowledgements](#contributing)

---

## Quick start

Requirements: Python 3.11 or newer, Git.

```bash
git clone https://github.com/moschle/wazan.git
cd wazan
python3 wazan_app.py
```

`wazan_app.py` sets up a virtual environment on first start and opens the app in its own window. On every start it looks for the newest published release; if there is one, the sidebar offers it, and nothing changes until you confirm (only on the branch `main`, only without local changes to tracked files, and never over a local file such as your corpus). The sidebar shows the version in use; exports and readings record it. `WAZAN_UPDATE=1` updates on start without asking, `WAZAN_KEIN_UPDATE=1` switches the check off.

| Other ways to run it | Command |
|---|---|
| macOS app in `~/Applications` | `bash scripts/mac_app_bauen.sh` |
| In the browser, without a window | `pip install -r requirements.txt && streamlit run app.py` |
| Docker (includes Tesseract with Tajik for OCR) | `docker/start.sh` (see [`docker/README.md`](docker/README.md)) |
| Tests | `pytest tests/` |

On Linux the window needs GTK or Qt (see the [pywebview documentation](https://pywebview.flowrl.com/guide/installation.html)); without them, `wazan_app.py` opens the app in the browser instead.

**Without the app.** After `pip install -r requirements.txt` (or with `.venv/bin/python`, which `wazan_app.py` sets up on first start), `python examples/analyse.py examples/rudaki.txt` prints the scansion of every line of a poem by Rūdakī and its metre; `examples/free_verse.txt` gives a free-verse poem. Any UTF-8 text file with one line of verse per line can be passed; as in the app, a short first line without final punctuation is read as a title and not scanned. Apart from the public-domain poems in `data/gemeinfrei/`, the repository ships without poem texts, so these two files are also the quickest check that an installation works. The analysis can also be used as a library: `pip install -e .` installs the package `wazan` from the repository folder (e.g. `from wazan.analyzer import EnhancedTajikPoemAnalyzer`), which also holds its data and the corpus; run it from the repository folder, where the analyzer finds `data/tajik_lexicon.json`.

The interface is available in English, German and Tajik.

## Using the app

| Page | What it is for |
|---|---|
| **Start** | Add poems from a `.txt` (UTF-8) or `.pdf` file. Poems are separated at lines of `*****` or `-----` or at two blank lines; the number of poems found is shown before anything is saved. A single text can also be pasted and analysed without saving. |
| **Library** | All poems with status, source and certainty. Selecting a poem shows its analysis: the scansion of every line, read under the recognised metre, and other versions of the poem in other works. |
| **Review** | The computed classifications, lowest certainty first. A reading by hand is recorded here and from then on outranks the computation. Specialists can also confirm or correct the scansion of single lines. |
| **Compare** | Free verse by year, metres, profiles by work, author or decade, two groups against each other (Cohen's *d*), editable word fields, versions of a poem across works. Every figure can be counted with each poem once, at its first printing, or by printing; a table of volumes sets first printings, versions and unchanged reprints apart. |
| **Guide and method** | Instructions, background, and every rule and threshold of the method. |
| **Data** | Export of the public data, full backup for the research group, restoring a backup. |

## Method

**Syllable weight.** Each line is split into syllables. Long: ӣ, ӯ, о, е, ё or a closed syllable. Short: an open syllable with а. An open syllable with и or у may be short or long, since Tajik spelling does not distinguish i/ī and u/ū; in matching it takes the value the metre asks for at a cost of 0.1 of a position. The last syllable is free. A long vowel with a final consonant (*kār*) or a vowel with two final consonants (*dūst*) is overlong and counts long + short, except before -н; when и, у, ӯ or е is closed by a single consonant other than н (it may hide ī, ū, ō or short i), the extra short syllable is optional. Liaison (*vaṣl*: a final consonant binds to the vowel of the next word) and hiatus (an open short syllable before a vowel stays open) are applied before matching.

**Metre.** Every line is matched against the hemistich patterns of Persian prosody (Elwell-Sutton 1976; Thiesen 1982). A line counts for a metre at 85 % positional agreement; a line that reaches no pattern has no metre. A printed line may hold a whole bayt; in short-line stanzas (median at most 8 syllables, at least 6 lines) two lines are read as one hemistich if no metre is found otherwise; continuation lines that begin in lower case are joined to the line before. A poem has a metre when at least 40 % of its lines, and at least two, share one basic measure. The inventory covers 99.5 % of the 1.34 million couplets of classical Persian poetry in P3R (Shahrestani & Haghir Chehreghani 2025).

**Free verse.** Decided by explicit rules, not by a weighted score:

- *With a metre* (the Nimāʾī type): free if at least 20 % of the lines deviate by more than 30 % from the median length while the metre covers less than 75 % of the lines, or if at least 15 % of the lines are shorter than 60 % of the median while the metre covers less than 90 %.
- *Without a metre*: free if at least 10 % of the lines deviate in this way; otherwise the poem counts as bound verse whose metre was not found. Lines are measured after joining lowercase continuation lines; if a short poem would shrink to one line that way, its printed lines are measured.
- *With a metre, changing number of feet* (Nimāʾī): free if, in a poem of at least 8 verses, at least 70 % of the verses are repetitions of one foot (fāʿilātun, mafāʿīlun, mustafʿilun, mufāʿilun, faʿūlun, fāʿilun, mutafāʿilun; the last foot may be shortened) and at least 20 % of these differ by one foot or more from the most common count, in at least three different counts. Not for poems in which one rhyme ends at least 40 % of the verses (ghazal, qasida).
- *Exception, a pattern of short lines* (mustazād, stanza with a short tail or refrain line): bound if at least 4 short lines (below 65 % of the upper-quartile length, on average at least 4 vowels) recur at a fixed interval of 2 to 6 lines (at least 75 % of the intervals), short and other lines are each of nearly equal length (standard deviation at most 1.2 and 1.7 vowels) and the other lines have the length of a full verse (on average at least 10 vowels).
- *Exception, refrain strophe*: bound if a metre was found and one short line (below 65 % of the upper-quartile length) recurs word for word at least three times, makes up at most a third of the lines, closes the poem and does not open it, and the other lines are regular (deviation below 20 %, short lines below 15 %). Refrain strophes in a fixed metre count as bound verse (convention decided 17 Dec 2026). Switch off with `TPA_OHNE_KEHRREIM=1`. Neither exception undoes a finding of changing foot counts (Nimāʾī).
- Line length is the number of vowel letters. A poem of 2 to 4 lines has too few lines for a median and counts as deviating: without a metre it is free verse, with a metre it stays bound. A single line without a metre counts as not found.

**End rhyme.** A feature beside the classification, which it does not change (decided 18 Dec 2026; `src/wazan/endreim.py`, fields `end_rhyme` and `end_rhyme_share`). A radīf (1 to 3 closing words that end at least half of the lines or bayts) is cut off; the rhyme is then the ending of the last word from its last vowel, with the consonant before it if that is a single vowel. A poem is continuously rhymed if at least 80 % of its lines have a rhyme partner within three lines before or after, or 80 % of its bayt ends share one rhyme (monorhyme); partly rhymed from 60 %; poems under 4 lines get no value. Free-verse shares are given in two readings: free = no metre (the classification), and free = no metre and no continuous end rhyme (the definition of free verse in *stille stürme*). On the corpus (9,724 poems) the share falls from 21.4 % to 19.5 % of poems and from 39.3 % to 35.8 % of verse lines; 188 free poems are continuously rhymed. Limits: chance rhymes are rare (1 of 1,643 poems with shuffled line ends), but grammatical endings (-ад, -ам) count as rhyme, so about a quarter of the continuously rhymed free poems are doubtful (15 of 20 in a checked sample are rhymed throughout); and the rule finds continuous rhyme in only 63 % of bound poems (hemistichs printed as lines, stepped lines, OCR), so it misses rhymes more often than it invents them. Some of the rhymed free poems are ghazal-like poems whose metre was not found.

**Foot basis.** Descriptive only, it changes no status: for every line the foot repeated through it (fāʿilātun, mafāʿīlun, mustafʿilun, mufāʿilun, faʿūlun, fāʿilun, mutafāʿilun) is sought without a fixed number of feet, and the poem records the most frequent foot and the share of lines that carry it (`foot_base`, `foot_share`). This is the measure of Nimāʾī verse, which keeps the foot but frees its number. In the hand counts, poems read as free have a median share of 0.29, bound poems 0.75; randomly broken prose reaches 0.5 in 8 % of cases.

**Syllable division (since 18 Dec 2026).** Tajik and Persian allow no consonant cluster at the start of a syllable: between two vowels only the last consonant opens the next syllable (чанд-ро, ат-ри, разм-гоҳ, not чан-дро, а-три). The earlier division after European languages lost the overlength of such syllables and a syllable of the line with it. Elision written with a hyphen counts as one syllable also with spaces around the hyphen (к - он = кон). On the clean development share of the large test set (148,589 hemistichs from ParsTranslit with their P3R metre; poems of the gold set and of the hold-out left out) the right basic measure rises from 88.9 % to 90.5 % of lines, on the gold set from 83.0 % to 84.8 %, on the held-out half from 87.2 % to 88.7 % and on the Garšāspnāma hold-out from 91.3 % to 92.7 %; prose pieces read as bound stay at 36.0 %. Agreement with the readings by hand fell from 107 to 106 of 107: DT15 (Dilorom Soliboeva), read by hand as free verse, then had a rajaz pattern on exactly 7 of its 14 lines, short two-foot lines between long ones. Since then the 40 % holds in syllables as well: the lines that carry the measure must make up 40 % of the poem's syllables. DT15 is free again (107 of 107); poems of even line length are unaffected, prose pieces read as bound fall from 36.0 % to 35.2 %, one of 2,000 corpus poems (31 unrhymed lines) loses its measure, the Persian cross-check is unchanged (`TPA_ZEILENLAENGE=0` switches it off). `TPA_ANLAUTCLUSTER=1` and `TPA_OHNE_BINDESTRICH_ELISION=1` restore the earlier behaviour. That ё, я, ю after a consonant bring their own y (дар-ё, шаҳр-ёр) is available as `TPA_JOTIERT=1` but not the default, since it raises prose pieces read as bound (36.0 → 36.8 %).

**Learned choice of pattern.** When several patterns reach 85 %, a learned model chooses among them (`src/wazan/lernabgleich.py`): for every syllable sign it has the probability of standing on a long or a short position, fitted by `scripts/abgleich_lernen.py` on about 18,500 classical hemistichs whose metre Ganjoor names (the gold set left out), together with a model of prose and a prior over metres (`data/abgleich_gewichte.json`). Whether a line has a metre is still decided by the 85 % rule. On the gold set the right basic measure rises from 75.2 % to 78.6 % of hemistichs; on the corpus (9,048 poems) no status changes and one basic measure does; mostly the choice between the full and the shortened last foot changes (about 1 % of poems). `TPA_LERNABGLEICH=0` restores the choice by agreement. Letting the model also decide whether a line has a metre (`TPA_LERNABGLEICH=streng`) halves chance matches in prose but takes the metre from short bound poems (11 readings worse, 1 better) and is not the default.

**Vowel-length lexicon (optional).** With `TPA_LEXIKON=1`, и, у, е and э are decided by the Persian spelling of the word (`data/vokallaengen.json`, 81,800 words, built by `scripts/vokallaengen_bauen.py` from the parallel texts and the transliteration model of ParsTranslit, Merchant & Tang 2026, MIT licence), and one-syllable кӣ/чӣ and the final -а of longer words are left open. On classical texts this raises the right basic measure from 80.5 % to 87.1 % of Shahnameh hemistichs and lowers the share of prose lines that match some metre from 65 % to 46 % (`scripts/pruefung/klassiker_pruefen.py`). On the corpus it changes 39 statuses and lowers agreement with the readings slightly (hand development share 90 → 89 of 92), because contemporary poets measure и and у more freely than the Persian spelling suggests; it is therefore not the default. With `TPA_LEXIKON=auto` the lexicon only chooses between metres: a line is read without it first, and the lexicon reading replaces that one only if both find a metre. This keeps the gain on classical texts (Shahnameh 87.8 % right) without new chance matches in prose, but on the corpus it still changes 11 statuses and agrees slightly less with the readings than the default (hand 106 instead of 107 of 107).

**Typography.** Soviet typesetting, typewriters and early computer fonts often lacked the Tajik ӯ and set the Belarusian-Uzbek ў instead. For the analysis ў is read as ӯ; the stored text stays as printed. Likewise final й after a consonant (чй, ҳастй) is read as ӣ, and Latin look-alikes inside Cyrillic words as Cyrillic. Letters of old 8-bit encodings (њ ќ љ ї ѓ) are not reinterpreted, because in the OCR texts they are mostly recognition errors; they are checked against the page images. ў concerns 380 poems and changes 2 statuses, й and Latin letters 143 poems and 1 status; `TPA_OHNE_U_ANGLEICH=1`, `TPA_OHNE_I_ANGLEICH=1` and `TPA_OHNE_LATEIN_ANGLEICH=1` switch them off. In the stored text only demonstrable recognition errors are corrected and recorded on the poem (field `typografie`): ь after a vowel becomes ъ, double hyphens a dash; the hash stays that of the captured text. Rules, inventory and reasons: [`data/typografie_regeln.md`](data/typografie_regeln.md).

**Certainty.** How far the deciding quantities lie from the nearest threshold of these rules, in steps of ten percentage points (0 = on a threshold, 1 = clear). The review page presents the least certain poems first.

**Readings.** Every poem records the source of its classification: *counted by hand*, *machine reading* (by a language model, not checked by a person) or *computed*. A reading by hand outranks a machine reading, and both outrank the computation; the computed result is always kept alongside. Each reading belongs by its text hash to a development or a held-out share (hash beginning with e or f), and rules are tuned on the development share only; the held-out share is consulted only to reject a change that would worsen it, so it is not an untouched test set. Up to version 2.1.2, rule changes were compared on all readings, the unchecked machine readings included; since 2.2.0 `scripts/pruefung/methode_pruefen.py` uses readings by hand only (`--mit-maschine` restores the old comparison).

**Unit of counting.** Each poem counts once. Sections of a doston with their own titles and quatrains printed as a series count as poems of their own and carry `teil_von`, the title of the whole. Shares of free verse are given by poems and, in the statistics of the export and on the comparison page, also by verse lines and per author, because a long doston section and a quatrain weigh the same when counted by poems.

**Reprints and versions.** A poem printed again in a later volume is kept once, with every printing as an attestation; the first printing is the one with the earliest year. A later printing can be compared in full with the first (`src/wazan/abgleich.py`; the comparison needs the text of the later printing, which the corpus does not keep: `beleg_vergleichen` notes the result at the attestation when a corpus is built, `fassungen_suchen` links poems the import took for different ones; a printing not compared counts as an unchanged reprint): the texts are aligned word by word, and a differing stretch counts as a reading error of the text recognition if its letters largely agree (70 %), if two words differ in one letter or one is cut off, or if it holds words the lexicon does not know; otherwise it counts as changed wording. Nothing changed gives an unchanged reprint; up to 40 % of the words changed a revision, up to 65 % a heavy revision, more a new version. Poems whose openings differ are found by shared runs of three words. These assignments are computed, err on both sides with OCR texts, and are marked as provisional until read; versions decided by the hand-made concordance take precedence. The status of a version that is kept as an attestation is that of its first printing.

**Vocabulary.** Lexical diversity as MTLD (McCarthy & Jarvis 2010). Word fields are editable lists of words; base and inflected forms are counted, without title and dedication.

Every rule that changed since 1.2.0 can be switched back for comparison with an environment variable (`TPA_*`); the list is on the method page.

## Validation

Agreement of the computed classification (free vs. bound) with readings. Only the Dilorom set was counted by a person; the two Farzona samples were scanned by a language model (Claude) and have not been checked by a person.

| Set | Poems | Agreement | Precision, free verse | Recall, free verse |
|---|---:|---:|---:|---:|
| Farzona, development sample (read by a language model) | 39 | 97.4 % | 100 % | 80.0 % |
| Farzona, held-out sample (read by a language model) | 36 | 97.2 % | 100 % | 90.0 % |
| Dilorom Soliboeva, hand count (*stille stürme*, appendix B) | 107 | 98.1 % | 100 % | 96.9 % |
| of these: development share | 92 | 97.8 % | 100 % | 96.4 % |
| of these: held-out share (hash e/f) | 15 | 100 % | 100 % | 100 % |

With the rules as of 17 Dec 2026 (Nimāʾī foot count, short-line pattern, rubāʿī only above 10 syllables, refrain strophe), measured with `scripts/pruefung/methode_pruefen.py --mit-maschine`:

| Set | Development share | Held-out share |
|---|---:|---:|
| Readings by hand (Dilorom Soliboeva) | 92 / 92 | 15 / 15 |
| Machine readings, as first made | 800 / 832 | 134 / 140 |
| Machine readings, after 9 changes (see below) | 809 / 832 | 136 / 140 |

After the check of the wording (19 Dec 2026) the computation agrees with 775 of 794 machine readings in the development share and 129 of 132 in the held-out share; the hand readings are unchanged. The corrected words changed the computed class of 58 poems, among them one of the Farzona held-out sample (P0394, read as free, now computed as bound). Corrected texts have a new hash; the share of a reading is now decided by the hash under which it was first entered (`wazan.testanteil`), so that a correction cannot move a poem between the shares.

Nine machine readings were changed on 17 Dec 2026, after checking the text, by decision of the project owner: five were judged wrong (P0131, P0184, P0319 → bound; P0144, P0872 → free; P0184 and P0319 are in the held-out share), four refrain strophes were set to bound by convention (P0349, P0353, P1792, P1836). All nine changes go in the direction of the computed result, so they raise the agreement without the method having improved; the first row of machine readings is the fairer measure. The earlier labels are kept in `data/validierung/review.jsonl` (field `label_vorher`). The rules of 17 Dec 2026 were designed on the development share; the held-out share was measured once afterwards, but it had been looked at before when single disagreements were examined, so it is no longer untouched.

On 17 Dec 2026 nine Farzona poems were found to carry, at their end, an untitled ghazal that stands in the corpus as a poem of its own (from the Devon of 2014); the comparison with the two-script Devon showed it. The splitter had joined the ghazal to the poem on the page before (P0561, P0919, P0930, P1278, P1279, P1291, P1300, P1306, P1349). The ghazals were cut off, the page is kept as an attestation of the ghazal, and the readings of the eight read poems were carried over to the shorter text, since they had judged the poem, not the ghazal. A shorter text has a new checksum, so P0561 and P1279 moved from the held-out to the development share and P1306 the other way; P1278 is now classified correctly. The motto of P0282 (two lines by Rudaki with the poet's name) was taken out of the verse; the ghazal is now recognised as ramal. Before these corrections the counts were 798 → 807 of 831 and 135 → 137 of 141.

External checks of the metre recognition, on collections whose metre is known:

| Collection | Result |
|---|---|
| Tajik Shahnameh (mutaqārib throughout), 3,000 consecutive hemistichs | 92.7 % of hemistichs and all 150 sections of 20 hemistichs recognised as mutaqārib |
| P3R, 500 passages of classical Persian poetry, transliterated into Tajik Cyrillic with ParsTranslit (Merchant & Tang 2026) | right basic measure for 73.7 % of hemistichs and 89.2 % of passages (a tie counts as wrong); transliteration errors included |
| Persian version of the same poems (Farzona's two-script Devon 2014/15, four Persian editions of Farzona, Gulnoz „Парвози дунё“, Surush „Дарахт, сапеда ва оина“, Bozor Sobir „Баргузидаи ашъор“, Lohuti on fa.wikisource.org, free Persian web pages, Lohuti's Moscow Dīvān of 1957 and two more editions on archive.org), read by a Persian metre model | same metre for 379 of 413 bound poems whose metre is among the model's 10 (91.8 %, κ 0.91; 19 Dec 2026); before the full check 380 of 414: Farzona and Gulnoz 213/234 (91.0 %), Lohuti 104/112 (92.9 %), Surush 47/48, Bozor Sobir 5/5, web 3/7, Lohuti archive.org 8/8 |
| Machine transliteration into Persian script (ParsTranslit) of all bound poems whose metre is among the model's 10, read by the same model; a separate arm, not part of the check above | same metre for 6,640 of 7,391 poems (89.8 %, κ 0.87); 95.0 % where the model is sure (share ≥ 0.8) |

**Cross-check through the Persian version.** Where a poem is also printed in Persian script, a second, independent judgement of its metre is possible. A Persian metre classifier (GPT2-FA, retrained on the published Ganjoor data of Persian-Poetry-Rhythm-Detection, 83.3 % of unseen classical hemistichs right; `scripts/pruefung/persisch_modell/`) reads the Persian text of the verses that match word for word; wazan reads the Tajik text. The two never see each other's input. The check covers only the naming of the metre of bound poems in the 10 metres the model knows; it says nothing about free against bound verse, since the model has no class for free verse. `scripts/pruefung/persisch_gegenpruefung.py` (or `methode_pruefen.py … --persisch`) repeats it locally before a rule change and fails if more than two poems, or one poem the model was sure of (share ≥ 0.8), stop agreeing, or if a listed poem is missing from the local corpus. The list of poems and the model's judgements are in `data/validierung/persisch_gegenpruefung.json` (no texts); model weights and Persian texts stay local. Of the 21 disagreements among Farzona and Gulnoz, the six checked by hand were all errors of the model (neighbouring metres). Of the 11 among the poems added on 18 December (Surush, Bozor Sobir, Lohuti), all read by hand, 9 are errors of the model (mostly *hazaj akhrab makfūf* read as *muḍāriʿ*, short refrain lines, a dubaytī read as *mutaqārib*). The other 2 were not errors of the rules but of the import: the corpus entry ran two poems together (the title of the second, in capitals, stood in the middle of the text). Since the split (below) wazan names *hazaj musamman sālim* for both, P11251 and P21078 (formerly the second half of P11227), as the model does. The Persian texts of Surush come from Tesseract (fas) on the Persian-script edition, those of Lohuti from Wikisource; Gulnoz' remaining pairs are free verse or outside the 10 metres and add nothing. Free Persian web pages (wfarsi.ir, poempersian.ir, sherepaak.com) add 7 poems by Loiq, Mu'min Qanoat, Lohuti and others; the four disagreements among them are errors of the model (*ramal musaddas* read as *khafīf*, *khafīf* as *hazaj*). Three Lohuti editions on archive.org (Moscow 1957, 1959 selection, DLI Dīvān; OCR by archive.org, which reads the old Moscow type better than Tesseract) yield 45 pairs; 26 of them are poems already paired through Wikisource, and for 23 of those the model names the same metre on both texts. They add 8 poems, all agreeing. Two of them (P21082, P21081) were the second halves of merged entries (P11261, P11254) before the split.

**Merged Lohuti entries split (18 December).** In the Muntakhab (Akhtaroni adab 41) every poem was taken to be listed in the table of contents, so a poem whose title the table of contents misses was appended to the one before; in the Kulliyot two titles were read as verse. Checked against the page images, 17 corpus entries held 2 poems each, and «Дӯстам» (P11267) also carried the whole section of 91 rubāʿīs and dubaytīs. The corrections are in `data/import/gemeinfrei_2026-12-18/korrekturen.json`; `scripts/import/trennung_nachziehen.py` carries the new split into the corpus: the first part keeps its ID, 46 parts that are first prints became new poems (P21068–P21113), 63 rubāʿīs reprinted from the Kulliyot became attestations there, and two Muntakhab poems that had stood alone because their Kulliyot original was hidden in a merged entry (P11047, P11052) became attestations of P21068 and P21069. Five merged entries changed from free to bound verse; they had mixed two metres. Open point: for P1196 wazan names the basic form *ramal musaddas maḥdhūf* where the poem is in *ramal musaddas makhbūn*; whether wazan should name such sub-forms is not decided.

**Second arm: machine transliteration.** Printed Persian versions exist for few poets. For all others the Cyrillic verses of every bound poem whose metre is among the model's 10 (7,391 poems, without the locked test share and the random comparison group) are transliterated into Persian script with ParsTranslit (Merchant & Tang 2026, model `ct2_tgfa`, MIT) and read by the same model (`scripts/pruefung/persisch_modell/umschrift.py`). Calibrated on the 399 real pairs, the model names the same metre on the transliteration as on the printed Persian text for 371 (93.0 %, κ 0.92). The transliteration starts from the Tajik text that wazan reads, so only the procedures are independent, not the input; the arm is kept apart in `data/validierung/persisch_umschrift.json`, with figures per poet and per decade of publication, and has no threshold. Agreement is 89.8 % overall (κ 0.87), lowest for Gulrukhsor Safieva (82.2 %) and Gulnazar Keldi (84.4 %), whose bound poems are often set in broken lines that the model reads as fragments. In a sample of nine disagreements where the model was sure, wazan was right every time (*ramal musamman* read as *makhbūn*, *ramal musaddas* as *khafīf*, *hazaj musaddas* as *mutaqārib*). The random comparison group (21 volumes) is reported apart in the same file: 2,274 of 2,494 bound poems agree (91.2 %, κ 0.89), 97.2 % where the model is sure.

**Full check of the corpus (19 December).** All volumes were checked piece by piece, by scripts and by language models; no person has read the pieces one by one. 15,024 pieces passed by script alone (they begin at an entry of the table of contents, or are ghazals or quatrains with clean borders), 8,040 were read by a smaller language model (Claude Sonnet), 1,055 were read or given new borders by a larger one (`data/import/pruefart_2026-12-19.tsv`). As a spot check, the beginnings and ends of ten random pieces per volume were read again; no piece that is not a poem was found. The check removed prose, drama, translations and paratexts, joined or split pieces at wrong borders, turned some 740 reprints and cut-off halves of reprints into attestations, restored 40 first verses that stood only in the title, took date, place and dedication lines out of the verse in some 1,780 poems (they had made about 50 bound poems look free; now field `beitext`), and repaired line starts cut off by the ornamental frame of one Farzona volume. The figures of the cross-checks above that name poem counts were measured before this check unless they say otherwise. Afterwards every printed verse line was matched against the corpus by script (`scripts/import/zeilen_abdeckung.py`). This brought to light the second half of one volume and several series of quatrains that had been missed; 392 pieces were added, later 328 single verses by Rustami Vahhob (Salom, pp. 226–249) and 24 poems missed elsewhere. The 392 were divided by script after rhyme and layout, and only a sample of 26 was looked at; the 24 were copied once from the page image. 1,718 lines in runs of three or more are still without a counterpart, partly variants between editions, partly gaps. The 919 entries of the tables of contents without a piece of their own were all assigned to a reason, 906 by script and 13 by looking them up in the text of the volume; for 197 of these the entry itself is misread or cut short (`data/import/verzeichnis_offen_2026-12-19.tsv`). 

**Check of the wording (19 December).** Moritz Schlenstedt decided on a check in stages: a script marked suspicious words in all volumes (unknown forms, foreign letters, typical confusions of OCR); the marked lines of the scanned volumes were read again at the page image by Claude Sonnet, some of them twice, and a larger model decided where the readings differed. 13,087 words in 71 volumes were corrected, 11,741 of them in scanned volumes; 73 damaged poems were copied again from the page. A larger part of the corrections (typical confusions) was made by a rule. In a random sample of lines without suspicious words (11,948 words in 104 volumes) 0.18 % of the words were wrong (0.20 % in scanned volumes, 0.08 % in volumes with a text layer); per volume the sample has some 40 to 200 words, so the figures per volume are rough. In a sample of 316 lines already corrected, about 0.7 % of the words were still wrong; after that, 767 lines corrected by rule that contained rare words were read again, the other 2,700 or so lines corrected by rule were not. Volumes with a text layer were checked by script and sample only, except Loik Sherali’s Kulliyot (2001), whose broken text layer was compared with the page images. No person has read the texts against the books. 81 places in 18 volumes remain uncertain (disputed reading or gap in the scan); they are marked in the poem (field `unsicher`), shown in the app and listed in `data/import/unsicherheiten.tsv`. Corrections, sample and lists are in `data/import/textkorrekturen_2026-12-19*.tsv`, `wortstichprobe_2026-12-19.tsv` and `besserer_scan_gesucht.tsv`. The lists of the full check are in the same folder (positions, titles and entries of the tables of contents, no verse text).

**Sealed test set.** Because the old test share has been looked at during rule work, a new one was drawn on 17 December 2026: 40 poems from the five volumes imported then, stratified by volume and by computed status, at most one piece per doston or series (`scripts/pruefung/testanteil_ziehen.py`, seed 20261217, ids in `data/validierung/testanteil_2026_12/schluessel.json`). Until these poems have been read by hand, the computation for them is not evaluated, and no rule is changed before they are measured.

Limits: the hand count covers one poet (Dilorom Soliboeva); for Farzona all readings come from a language model. The machine readings, 926 statuses in all, do not overlap with the hand count, so their reliability is not established. The scansion of single lines, syllable by syllable, has not been validated; the Shahnameh check measures the metre found per hemistich, not the syllables. It can be measured once specialists have scanned lines by hand in the app (`scripts/pruefung/skansion_pruefen.py`). е still counts long when open, also where it stands for short i; closed by one consonant (меҳр, деҳ) its overlength is optional (the optional vowel-length lexicon, `TPA_LEXIKON=1`, reads the length from the Persian spelling instead). The first table is computed from the classifications stored in `features_public.json` (made with version 2.1.0, commit 3fccae9); the second uses the current rules. The boundary between free verse on a metrical basis and bound verse set in broken lines remains a matter of reading; the hand counts remain authoritative.

## Data policy

Poem texts stay on the computer on which they were entered. They are excluded from the repository and are never exported; the only exception are public-domain poems (below).

- **Public:** a derived layer per poem (text hash, first line, work, year, metre, form, rhyme, counts) in `tajik_corpus/exports/features_public.json`, published on the [public page](https://moschle.github.io/wazan/). Licence CC BY 4.0.
- **Public domain:** the full texts of 1,669 poems by poets whose death before 1976 is documented (Ayni, Lohuti, Payrav Sulaymoni and the poets of Ayni's anthology of 1926) in `data/gemeinfrei/`, with the reason and its source for each poem; editors' texts and translations are left out.
- **Research group only:** researchers admitted to the joint project (application with a use agreement signed electronically in the app, § 60d UrhG) fetch single poems and single page images in the app, page *Research access*. Each lies on the project server as its own file, encrypted for the keys of the admitted installations; the key stays in the keychain of the computer, so a copied app opens nothing. The app shows texts as quotations. Applications are sent from the app, encrypted for the project lead; questions go to forschung@moritzschlenstedt.de. Procedure, retention and the lead's tools: [`scripts/forschungszugang/README.md`](scripts/forschungszugang/README.md) (German). The full backup including the texts (`PYTHONPATH=src python -m wazan.knowledge_export snapshot`) stays within the research group as well.
- **Rights holders:** a page, a volume or a poem is blocked at once on request to rechte@moritzschlenstedt.de.
- **Reports:** anyone can doubt a poem, report a wrong word or link and submit a better scan in the app; reports reach the lead encrypted and are each checked before they enter the uncertainty field of the poem.
- **Readings** are stored by text hash only (`data/validierung/`).

What others add does not appear automatically: shared readings and derived data arrive through the repository (`git pull`), texts only through a backup exchanged within the research group.

## Reproducing the figures

**All checks in one run.** `python scripts/pruefung/pipeline.py` runs every check below that its data allow and writes one report without verse text (`pruefung/<date>_<rules hash>/bericht.md` and `zusammenfassung.json`): the rules hash, the tests, the agreement with the readings with 95 % Wilson intervals, the gold set, a null model from lines of poems read by hand as free verse, the development and test share, the scansion check, the Persian cross-check, the external sets where their path is given (`WAZAN_PARSTRANSLIT`, `WAZAN_SHAHNAME`, `WAZAN_P3R_TSV`), the size of the sealed test share (counted, not evaluated) and the poems whose analysis failed. A stage whose data are missing is reported as skipped, never left out. `--neu-rechnen` first backs up the local corpus, analyses every poem again with the current rules, applies the readings and writes the public export and page anew; `--oeffentlich` runs only what needs no corpus; `--gegen OLD/zusammenfassung.json` sets the numbers beside an earlier run's.

**Rules hash.** Every analysed poem records the version it was computed with (`analysed_with`) and a hash of the rules (`analysed_rules`): the `TPA_*` switches, the analysis code (`analyzer.py`, `persian_meters.py`, `lernabgleich.py`, `typografie.py`, `corpus_core.py`) and the data files it reads. The hash does not depend on the commit, so a change elsewhere leaves it alone, and every change of a rule changes it. The export records the rules it was written with (`metadata.exported_with_rules`); the pipeline reports how many poems of the corpus and of the public data were computed with other rules, and CI warns when the public data are not computed with the rules of the commit.

| Figure | Command | Needs |
|---|---|---|
| Agreement with the hand counts | `python scripts/pruefung/validierung.py` | public files only |
| Development vs. test share for a rule change | `python scripts/pruefung/methode_pruefen.py out.json` | local corpus |
| Coverage of the metre inventory | `python scripts/pruefung/p3r_abdeckung.py P3R.csv` | [P3R](https://github.com/m-shahrestani/Prosody-Recognition-in-Persian-Poetry) |
| Tajik Shahnameh | `python scripts/pruefung/shahname_pruefen.py aligned_verse_and_chapters.json` | [Tajiki-Shahname](https://github.com/language-ml/Tajiki-Shahname) |
| P3R in Tajik Cyrillic | `python scripts/pruefung/p3r_kyrillisch.py P3R.csv ct2_fatg out.tsv` then `python scripts/pruefung/p3r_pruefen.py out.tsv` | P3R, [ParsTranslit](https://github.com/merchantrayyan/ParsTranslit) model |
| Scansion line by line | `python scripts/pruefung/skansion_pruefen.py` | lines scanned by hand in the app |
| Gold set (classics in Cyrillic, Ganjoor metre) | `python scripts/pruefung/goldmenge_pruefen.py --gegen data/goldmenge/stand.json` | public files only |
| Unseen set (Garshāspnāma of Asadī, for measuring only) | `python scripts/pruefung/goldmenge_pruefen.py --menge data/goldmenge_halteteil` | public files only |
| All of the above, one report | `python scripts/pruefung/pipeline.py` | what is there |

External data belong in `data/extern/`, which is git-ignored.

## Project layout

| Path | Content |
|---|---|
| `src/wazan/` | the Python package |
| `src/wazan/analyzer.py`, `src/wazan/persian_meters.py` | scansion, metre inventory, rhyme, free-verse rules |
| `src/wazan/corpus_core.py` | corpus model (author, work, poem, attestation), readings, certainty |
| `src/wazan/abgleich.py` | full comparison of two printings of a poem, tolerant of OCR noise |
| `src/wazan/corpus_analysis.py`, `src/wazan/wortfelder.py` | comparisons, word fields |
| `src/wazan/knowledge_export.py` | public export, backup, restore |
| `src/wazan/poem_splitter.py`, `src/wazan/pdf_handler.py`, `src/wazan/ocr_processor.py` | reading poems from text, PDF and scans |
| `src/wazan/ansichten/`, `src/wazan/i18n.py` | pages and texts of the interface |
| `app.py` | entry point of the Streamlit interface (`streamlit run app.py`) |
| `wazan_app.py` | starts the interface in its own window, sets up `.venv`, offers updates |
| `data/` | lexicon, word fields, validation data |
| `docker/` | container image, compose file, start script |
| `data/validierung/` | readings by hand and by machine (hashes only) |
| `scripts/pruefung/` | validation and external checks (see the table above) |
| `scripts/ocr_tesseract.py` | local OCR for Tajik Cyrillic PDFs |
| `scripts/import/`, `data/import/` | import chain used for the printed volumes (OCR, table of contents, splitting into poems, reprints, import) and the hand-made corrections for each volume, without poem texts; see [`scripts/import/README.md`](scripts/import/README.md) (German) |
| `docs/` | public page |
| `tests/` | syllable rules and thresholds, readings, export schema, update, app pages in three languages |
| `src/wazan/forschungszugang.py`, `src/wazan/zugangsverwaltung.py`, `scripts/forschungszugang/`, `server/` | research access: key per installation, application, encrypted store, fetching on request, own scans, reports; the lead's tools; the inbox on the server |
| `data/gemeinfrei/` | full texts of public-domain poems (poets who died before 1976), one JSON line per poem |
| `examples/` | two short poems and a script that analyses a text file without the app |
| `paper.md`, `paper.bib` | software paper (JOSS) |

## Versions and citation

| Version | DOI | Note |
|---|---|---|
| 2.5.0 (19 Dec 2026) | see [all versions](https://doi.org/10.5281/zenodo.22807228) | current version: corpus of 24,861 poems, compared by script with the tables of contents and line by line with the volumes, wording checked in stages with a measured error rate, with a random comparison group of 36 volumes, syllable division without onset clusters, metre counted over the full line length, 84.8 % right basic measure on the gold set |
| 2.4.0 (18 Dec 2026) | [10.5281/zenodo.25378740](https://doi.org/10.5281/zenodo.25378740) | corpus of 9,088 poems, rules for mustazād, Nimāʾī, refrain and rubāʿī, typography rules, learned choice of pattern, public gold set in CI, results independent of the hash seed |
| 2.3.0 (15 Dec 2026) | [10.5281/zenodo.25244414](https://doi.org/10.5281/zenodo.25244414) | reprints and versions counted apart, full comparison of printings |
| 2.2.0 (14 Dec 2026) | [10.5281/zenodo.25210992](https://doi.org/10.5281/zenodo.25210992) | installable package, method checked against readings by hand only, export provenance, confirmed update, revised interface |
| 2.1.2 (7 Dec 2026) | [10.5281/zenodo.24955910](https://doi.org/10.5281/zenodo.24955910) | safer update on start |
| 2.1.1 (7 Dec 2026) | [10.5281/zenodo.24955428](https://doi.org/10.5281/zenodo.24955428) | scripts sorted, update on start |
| 2.1.0 (5 Dec 2026) | [10.5281/zenodo.24865059](https://doi.org/10.5281/zenodo.24865059) | |
| 1.2.0 (2 Nov 2026) | [10.5281/zenodo.23887774](https://doi.org/10.5281/zenodo.23887774) | stays available |
| all versions | [10.5281/zenodo.22807228](https://doi.org/10.5281/zenodo.22807228) | cited in *stille stürme* (ANOR 28); always leads to the newest version |

Version 2 removed measures without a stated basis (literary scores, haiku and prose-poetry scores, theme and register detection, several free-verse indices, a quality score), replaced the weighted free-verse score by explicit rules, gave readings by hand precedence, and added word fields and versions of poems across works. Version 2.1 added the source of every classification, the validation, the review page, the external checks and the new interface. Version 2.2 made the core an installable package (`src/wazan`), compares rule changes on readings by hand only, records in every export which version analysed each poem, installs updates only after confirmation, and revised numbers, tables, charts and the mark of the interface; no classification rule changed. Version 2.3 tells first printings, versions and unchanged reprints apart in the statistics and adds the full comparison of printings (`src/wazan/abgleich.py`); no classification rule changed. Version 2.4 removes the Arabic fallback matching and unused code, adds rules for recurring short lines (mustazād), changing foot counts (Nimāʾī), refrain stanzas and rubāʿī length, an optional vowel-length lexicon (`TPA_LEXIKON`), typography rules for the stored text and the analysis, a cross-check of metre names against the Persian versions, and a learned choice between the patterns a line fits (`src/wazan/lernabgleich.py`), and a public gold set of classics in Cyrillic with their Ganjoor metre that CI measures on every change (`data/goldmenge`); results no longer depend on `PYTHONHASHSEED`, and every export records the rules it was made with. The corpus grew to 9,088 poems. Details in the [release notes](https://github.com/moschle/wazan/releases).

Please cite the version you used. Metadata are in [`CITATION.cff`](CITATION.cff); GitHub offers them as BibTeX or APA under “Cite this repository”.

> Schlenstedt, Moritz. *wazan: metre and free verse in Tajik poetry*. Version 2.5.0, 2026. https://doi.org/10.5281/zenodo.22807228

## Contributing

Issues and pull requests are welcome; see [`CONTRIBUTING.md`](CONTRIBUTING.md) and the [code of conduct](CODE_OF_CONDUCT.md). In short: poem texts never enter the repository, rules are tuned on the development share and reported on the test share, and interface strings are added in all three languages.

## Licence

Code: MIT ([`LICENSE`](LICENSE)). Derived data: CC BY 4.0 ([`LICENSE-DATA.md`](LICENSE-DATA.md)). Poem texts are not part of this repository, apart from the two examples and the public-domain poems in `data/gemeinfrei/` described there.

## Acknowledgements

The work arose from a collaboration with Ovloqul Xokiroev.

Author: Moritz Schlenstedt · ORCID [0009-0008-0483-093X](https://orcid.org/0009-0008-0483-093X)
