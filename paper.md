---
title: 'wazan: metre and free verse in Tajik poetry'
tags:
  - Python
  - Tajik
  - Persian prosody
  - free verse
  - computational literary studies
authors:
  - name: Moritz Schlenstedt
    orcid: 0009-0008-0483-093X
    affiliation: 1
affiliations:
  - name: Martin Luther University Halle-Wittenberg, Germany
    index: 1
    ror: 05gqaka33
date: 11 December 2026
bibliography: paper.bib
---

# Summary

*wazan* (Tajik *vazn*, metre) decides for each poem of a Tajik corpus whether it follows a quantitative ʿarūż metre or is free verse, and records which metre, form, rhyme and radīf it has. Lines are scanned into long and short syllables and matched against the hemistich patterns of Persian prosody [@elwellsutton1976; @thiesen1982]. Free verse is decided by explicit rules rather than a weighted score: varying line length or interspersed short lines while a metre covers only part of the poem (the Nimāʾī type), or no metre at all. Readings by hand outrank the computation, and every poem records whether its status was counted by hand, read by a machine, or computed. Poem texts stay on the computer where they were entered; only a derived layer is shared, which identifies each poem by text hash and first line. *wazan* runs as a local application in English, German and Tajik, and its modules can be used from Python without the interface.

# Statement of need

Studies of modern Tajik poetry need to know which poems are written in free verse, and in which way the others are bound. Counting by hand does not scale to complete works, and a figure such as the share of free verse in a poet's work over three decades is only meaningful if the same criterion is applied to every poem. *wazan* was built for a study of the poets Farzona and Dilorom Soliboeva [@schlenstedt2026] and makes this classification reproducible: the rules and thresholds are stated in the code and on the method page of the application, every rule is checked against readings by hand on a held-out share, and the validation figures can be recomputed from the public files with a script in the repository. Its users are literary scholars and philologists working on Tajik or, with Cyrillic input, on Persian verse, who need to check a decision line by line rather than accept a label.

# State of the field

Automatic scansion has been studied for stress-based verse in English and Spanish [@agirrezabal2017] and, for ʿarūż, for Ottoman poetry in modern Turkish spelling [@tiryaki2026] and for Urdu [@zaman2025]. For classical Persian in Perso-Arabic script, deep-learning classifiers have been trained on about 1.3 million couplets labelled with their metre [@shahrestani2025]. Quantitative work on Tajik literature has so far concerned vocabulary, such as frequency dictionaries [@umarov2019].

None of these tools answers the question this software was written for. Tajik is written in Cyrillic, which marks vowel length only in part, and modern Tajik poetry mixes classical metres with free verse, so the task is to decide between bound and free before naming a metre. Reusing a Persian classifier would require transliterating Tajik into Perso-Arabic script, which has to restore vowel length and is itself error-prone: 500 passages of the Persian corpus P3R [@shahrestani2025], transliterated into Tajik Cyrillic with ParsTranslit [@merchant2026] and scanned by *wazan*, give the right basic measure for only 67.4 % of the hemistichs and 88.2 % of the passages, transliteration errors included (`scripts/pruefung/p3r_kyrillisch.py`, `scripts/pruefung/p3r_pruefen.py`). A classifier trained on classical Persian would also have to be retrained on labelled Tajik data, which do not exist in sufficient number, and its decisions could not be checked by a reader line by line. *wazan* therefore scans Cyrillic directly. It uses P3R in two ways: to check that its metre inventory covers the classical metres (99.5 % of the couplets), and, in the transliterated passages above, as an external test of its scansion.

# Software design

The analysis is a chain of small, separately testable steps. `analyzer.py` splits each line into syllables and assigns a weight: long (ӣ, ӯ, о, е or a closed syllable), short (open syllable with а), or open with и or у, which may be either because the spelling does not distinguish i/ī and u/ū. Liaison and hiatus are applied before matching. `persian_meters.py` holds the inventory of hemistich patterns and matches each line with the ambiguous positions left open; a line counts for a metre at 85 % positional agreement, a printed line may hold a whole bayt, and two short lines may form one hemistich. The poem-level rules then decide on the metre (at least 40 % of the lines, and at least two, in one basic measure) and on free verse. `corpus_core.py` stores authors, works, poems and their attestations, keyed by the SHA-256 hash of the normalised text, and applies readings. The interface (`app.py`, `ansichten/`) is a Streamlit application opened in its own window with pywebview; `examples/analyse.py` shows the same analysis without it.

Three trade-offs shaped the design. First, rules instead of a trained model: the labelled Tajik material amounts to a few hundred poems, and the users must be able to see why a poem was classified as it was. Every rule has a threshold, and the certainty shown for a poem is the distance of its deciding quantities from the nearest threshold, so that the least certain poems can be read first. The cost is that the rules have to be maintained by hand, and that changes are only accepted if they improve the result on the development share and do not worsen it on the held-out share. Earlier rules remain available behind environment switches (`TPA_*`) so that a change can always be compared with the version cited in publications. Second, ambiguous vowels are left open in matching rather than resolved by a lexicon: this keeps the scansion independent of a dictionary with vowel length, which the project does not have, at the price of occasional matches that a reader would reject. Third, texts and results are separated: most poems in the corpus are under copyright, so the texts stay local, while readings refer to poems by hash only and the public data layer adds no more than the first line. The test share consists of the poems whose hash begins with e or f (about one in eight) and a random sample of Farzona's poems drawn once with a fixed seed; everything else is development share.

Readings by hand outrank machine readings, and both outrank the computation; the computed status is always kept alongside, so that the agreement between rules and readings can be measured at any time (`scripts/pruefung/validierung.py`). On the 182 poems counted by hand the computed status (free vs. bound) agrees in 98.4 % of cases, with a precision of 100 % and a recall of 96.2 % for free verse; on a held-out sample of 36 poems by Farzona it agrees in all cases. As an external check, 84.1 % of 2,500 consecutive hemistichs of the Tajik Shahnameh (OCR of a Tajik edition, in mutaqārib throughout) and all 125 sections of 20 hemistichs are recognised as mutaqārib (`scripts/pruefung/shahname_pruefen.py`). Rules suggested by its syllable errors improved the syllables there but worsened the free-verse decision on the held-out sample and are kept off. A further 896 statuses rest on machine readings that no person has checked; their reliability is not established, and they are marked as such in the data. Vocabulary is measured as MTLD [@mccarthy2010mtld] and by editable word fields.

# Research impact statement

*wazan* provides the figures on metre and free verse in the monograph *Stille Stürme* [@schlenstedt2026]: the distinction between free and bound verse in the three works of Dilorom Soliboeva, the share of free verse in the work of Farzona between 1994 and 2019, and the counts of vocabulary and word fields. The monograph cites the software by its archive DOI. Its figures can be recomputed with the released version from the local corpus; the texts themselves cannot be published. The corpus currently holds 2,551 poems from 18 works; its derived data, without texts, are published on a public page (<https://moschle.github.io/wazan/>) under CC BY 4.0, and the readings by hand are shared in the repository so that others can test their own methods against them. A planned doctoral project will extend the corpus into the Soviet and pre-Soviet periods. Use outside the author's own work has not yet been documented.

# AI usage disclosure

Generative AI was used throughout the development. Most of the code was generated with large language models, mainly DeepSeek and Claude (Anthropic; chat interfaces in 2025, Claude Code in 2026), and partly written by hand. Its core, the scansion, the metre matching and the free-verse rules, was designed by the author, a scholar of Islamic studies, together with the front-end engineer Ovloqul Xokiroev; both specified and checked what the models produced. The model versions used for code generation were not recorded; the machine readings described below name their model. The first versions contained measures generated in this way that had no stated basis, among them literary scores, a haiku detector and a weighted free-verse score; they were removed in version 2.0 after a review of every measure by the author, and the remaining rules were checked against readings by hand as described above. 899 poems carry a machine reading made with Claude Opus 5.5 (recorded in `data/validierung/review.jsonl`), which decides the status of 896 of them; these are labelled as machine readings, are never counted as readings by hand, and are not used in the validation figures. The automated code reviewers Qodo and CodeRabbit commented on pull requests. A first draft of this paper and of the documentation was written with Claude Opus 5.5 and revised by the author. The research question, the criteria for free verse, the thresholds, the data policy and the decision which measures to keep were made by the author, who checked the outputs against the texts and the hand counts and takes responsibility for the software and the paper.

# Acknowledgements

The work arose from a collaboration with Ovloqul Xokiroev, who developed the core of the software together with the author. No specific funding was received for this work.

# References
