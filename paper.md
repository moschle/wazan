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

*wazan* (Tajik *vazn*, metre) decides for each poem of a Tajik corpus whether it follows a quantitative ʿarūż metre or is free verse, and records which metre, form, rhyme and radīf it has. Lines are scanned into long and short syllables and matched against the hemistich patterns of Persian prosody [@elwellsutton1976; @thiesen1982]. Free verse is decided by explicit rules rather than a weighted score: varying line length or interspersed short lines while a metre covers only part of the poem (the Nimāʾī type), or no metre at all. Readings by hand outrank the computation, and every poem records whether its status was counted by hand or computed. Poem texts stay on the computer where they were entered; only a derived layer is shared, which identifies each poem by text hash and first line. *wazan* runs as a local application in English, German and Tajik, and its modules can be used from Python without the interface.

# Statement of need

Studies of modern Tajik poetry need to know which poems are written in free verse, and in which way the others are bound. Counting by hand does not scale to complete works, and a figure such as the share of free verse in a poet's work over three decades is only meaningful if the same criterion is applied to every poem. *wazan* was built for a study of the poets Farzona and Dilorom Soliboeva [@schlenstedt2027] and makes this classification reproducible: the rules and thresholds are stated in the code and on the method page of the application, every rule is checked against readings by hand on a held-out share, and the validation figures can be recomputed from the public files with a script in the repository. Its users are literary scholars and philologists working on Tajik or, with Cyrillic input, on Persian verse, who need to check a decision line by line rather than accept a label.

# State of the field

Automatic scansion has been studied for stress-based verse in English and Spanish [@agirrezabal2017] and, for ʿarūż, for Ottoman poetry in modern Turkish spelling [@tiryaki2026] and for Urdu [@zaman2025]. For classical Persian in Perso-Arabic script, deep-learning classifiers have been trained on about 1.3 million couplets labelled with their metre [@shahrestani2025]. Closest is a rule-based method for Central Kurdish that sorts poems into quantitative, syllabic and free verse (97.3 % precision on 1,154 poems, 45 of them free) [@mahmudi2023]. Quantitative work on Tajik literature has so far concerned vocabulary, such as frequency dictionaries [@umarov2019].

None of these tools reads Tajik. It is written in Cyrillic, which marks vowel length only in part, and modern Tajik poetry mixes classical metres with free verse, so the task is to decide between bound and free before naming a metre. Reusing a Persian classifier would require transliterating Tajik into Perso-Arabic script, which is itself error-prone, and retraining on labelled Tajik data, which do not exist in sufficient number. *wazan* therefore scans Cyrillic directly. It uses the corpus P3R [@shahrestani2025] to check that its metre inventory covers the classical metres (99.5 % of the couplets) and as the source for the frequency of each metre.

# Software design

`src/wazan/analyzer.py` splits each line into syllables and assigns a weight: long (ӣ, ӯ, о, е, ё or a closed syllable), short (open syllable with а), or open with и or у, which may be either because the spelling does not distinguish i/ī and u/ū. Overlong syllables count as long plus short. Liaison (*vaṣl*) and hiatus are applied before matching. `src/wazan/persian_meters.py` holds the inventory of hemistich patterns; an open и/у takes the value the metre asks for at a cost of a tenth of a position, and a line counts for a metre at 85 % positional agreement. The poem-level rules then decide on the metre (at least 40 % of the lines, and at least two, in one basic measure) and on free verse; a poem of two to four lines counts as free if it has no metre. `src/wazan/corpus_core.py` stores authors, works, poems and their attestations, keyed by the SHA-256 hash of the normalised text, and applies readings. The interface (`app.py`, `src/wazan/ansichten/`) is a Streamlit application.

Three trade-offs shaped the design. First, rules instead of a trained classifier: the labelled Tajik material amounts to a few hundred poems, and the users must be able to see why a poem was classified as it was. Two steps use weights learned from classical verse: the choice among several accepted patterns, and a check, from five lines on, that the poem as a whole fits its metre. Every rule has a threshold, and the certainty shown for a poem is the distance of its deciding quantities from the nearest threshold. The cost is that the rules have to be maintained by hand; a change is accepted only if it improves the result on the development share and does not worsen it on the held-out share. Second, ambiguous vowels are resolved by the metre rather than by a lexicon: a vowel-length lexicon derived from Persian spelling improves classical texts but measures contemporary poems more strictly than their poets do, so by default it only helps to order the accepted metres, at the price of occasional matches that a reader would reject. Third, texts and results are separated: most poems in the corpus are under copyright, so the texts stay local, while readings refer to poems by hash only and the public data layer adds no more than the first line. The held-out share consists of the poems whose hash begins with e or f and a random sample of Farzona's poems; everything else is development share.

Readings by hand outrank the computation; the computed status is kept alongside (`scripts/pruefung/validierung.py`). Readings by a language model that no person has checked are kept for comparison and decide nothing. The only count by a person is the hand count of all 107 poem versions of Dilorom Soliboeva [@schlenstedt2027]: with the rules of version 2.5 the computed status (free vs. bound) agrees in all 107 cases. This is no independent result: 92 of the poems are development share, and one of the 15 held-out poems led to a rule in version 2.5 (106 without it). Version 2.3 agreed in 105. For Farzona, two random samples (39 and 36 poems) were scanned only by a language model (Claude); the computed status agrees in 38 and in 35 cases. Up to version 2.1.2, rule changes were also compared on unchecked machine readings; since then only by hand.

Texts with a known metre test only the scansion. Since version 2.4 the choice among patterns and some syllable weights have been fitted on classical hemistichs, most of them from ParsTranslit [@merchant2026], with metres from the Ganjoor library. The Shahnameh is among them, so the 97.2 % of 3,000 hemistichs now recognised as mutaqārib (82.1 % before) are no external check. On 2,000 hemistichs on which no rule was set, almost all from Asadī's Garshāspnāma and thus in the same single metre, 98.0 % are right; on a gold set of 1,679 hemistichs in 40 metres, left out of the learned weights but consulted when rules were chosen, 94.3 %. Single lines often match by chance: 66.8 % of 1,000 prose stretches of verse length fit some metre. Of 400 pseudo-poems cut from blog prose, a source not used for the check, 52 still count as bound (151 without it). The scansion of single lines, syllable by syllable, has not yet been validated against hand scansion; a known limit is that open е always counts long, although it also stands for short i. The 925 machine readings have not been checked by a person; their reliability is not established, and no status rests on them. Vocabulary is measured as MTLD [@mccarthy2010mtld] and by editable word fields.

# Research impact statement

*wazan* provides the figures on metre and free verse in the monograph *stille stürme* [@schlenstedt2027]: the distinction between free and bound verse in the three works of Dilorom Soliboeva, the share of free verse in the work of Farzona between 1994 and 2019, and the counts of vocabulary and word fields. The corpus currently holds 28,601 poems from 122 works by 50 poets. It covers the lyric texts of volumes that appeared as volumes of poems; paratexts and texts of other genres are left out and documented for each volume. Its derived data, without texts, are published under CC BY 4.0 (<https://moschle.github.io/wazan/>), and the readings by hand are shared in the repository. A planned doctoral project will extend the corpus into the Soviet and pre-Soviet periods. Use outside the author's own work has not yet been documented.

# AI usage disclosure

Generative AI was used throughout the development. Most of the code was generated with large language models, mainly DeepSeek and Claude (Anthropic; chat interfaces in 2025, Claude Code in 2026), and partly written by hand. Its core, the scansion, the metre matching and the free-verse rules, was designed by the author, a scholar of Islamic studies, together with the front-end engineer Ovloqul Xokiroev; both specified and checked what the models produced. The model versions used for code generation were not recorded. The first versions contained measures generated in this way that had no stated basis, among them literary scores, a haiku detector and a weighted free-verse score; they were removed in version 2.0 after a review of every measure by the author. 854 poems carry a machine reading made with Claude Opus 5.5 (recorded in `data/validierung/review.jsonl`), and the two Farzona samples (79 poems, four of them inconclusive and left out above) were scanned by a language model as well. Together they decide the status of 925 poems, are never counted as readings by hand and are reported apart from the hand count. The automated code reviewers Qodo and CodeRabbit commented on pull requests. A first draft of this paper and of the documentation was written with Claude Opus 5.5 and revised by the author. The research question, the criteria for free verse, the thresholds, the data policy and the decision which measures to keep were made by the author, who checked the outputs against the texts and the hand counts and takes responsibility for the software and the paper.

# Acknowledgements

The work arose from a collaboration with Ovloqul Xokiroev, who developed the core of the software together with the author. No specific funding was received for this work.

# References
