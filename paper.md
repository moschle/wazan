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
  - name: Independent researcher, Leipzig, Germany
    index: 1
date: 5 December 2026
bibliography: paper.bib
---

<!-- DRAFT. Before submission: verify every reference marked [prüfen]; add the published monograph once its bibliographic data is final. -->

# Summary

*wazan* (Tajik *vazn*, metre) decides for each poem of a Tajik corpus whether it follows a quantitative ʿarūż metre or is free verse, and records which metre, form, rhyme and radīf it has. Lines are scanned into long and short syllables and matched against Persian hemistich patterns [@elwellsutton1976; @thiesen1982]. Free verse is decided by explicit rules rather than a weighted score: varying line length or interspersed short lines while a metre covers only part of the poem (the Nimāʾī type), or no metre at all. Readings by hand outrank the computation, and every poem records whether its status was counted by hand, read by a machine, or computed. Poem texts stay local; only a derived layer identified by text hash is shared.

# Statement of need

Studies of modern Tajik poetry need to know which poems are written in free verse, and in which way the others are bound. Counting by hand does not scale to complete works. *wazan* was built for a study of the poets Farzona and Dilorom Soliboeva and makes the classification reproducible: rules and thresholds are stated in the code and on the method page, and each rule is checked against readings by hand on a held-out share.

# State of the field

<!-- [prüfen] Mahdavi Mazdeh: verified are the dissertation (Arizona 2019) and Journal of Linguistics 2023; the "2025" title of the review is probably his chapter on metre in Persian folk songs and pop lyrics (John Benjamins, CILT 351), year to be checked. Chaame (dataset for rhyme and radif recognition in Persian poetry, ICWR 2026) exists; authors and pages still to be added. -->

Automatic scansion has been studied for stress-based verse in English and Spanish [@agirrezabal2017] and, for ʿarūż, for Ottoman poetry in modern Turkish spelling [@tiryaki2026] and for Urdu [@zaman2025]. For classical Persian in Perso-Arabic script, deep-learning classifiers have been trained on about 1.3 million couplets labelled with their metre [@shahrestani2025]; their dataset also served here to check the coverage of the metre inventory (99.5 % of the couplets after six additions). Quantitative work on Tajik literature has so far concerned vocabulary, such as frequency dictionaries [@umarov2019]. Tajik is written in Cyrillic, which marks vowel length only in part, and modern Tajik poetry mixes classical metres with free verse. *wazan* addresses Cyrillic input and the question bound versus free, not only the identification of a metre.

# Validation

Agreement of the computed status (free vs. bound) with 182 poems counted by hand: 98.4 %; precision for free verse 100 %, recall 96.2 %. On a held-out sample of 36 Farzona poems, not used for tuning: 100 %. 896 further statuses rest on machine readings that no person has checked; their reliability is not established. Script: `scripts/pruefung/validierung.py`.

# External checks

Two collections with a known metre serve as further checks of the scansion. In 2,500 consecutive hemistichs of the Tajik Shahnameh (OCR of a Tajik edition, all in mutaqārib), 84.1 % of the hemistichs and all 125 sections of 20 hemistichs are recognised as mutaqārib (`scripts/pruefung/shahname_pruefen.py`). 500 passages of P3R [@shahrestani2025], transliterated into Tajik Cyrillic with ParsTranslit [@merchant2026], give the right basic measure for 67.4 % of the hemistichs and 88.2 % of the passages (`scripts/pruefung/p3r_kyrillisch.py`, `scripts/pruefung/p3r_pruefen.py`); transliteration errors are included in these figures. Rules suggested by the syllable errors in the Shahnameh (word-final open а, э as long vowel, monosyllabic -ӣ) improved the syllables there but worsened the free-verse decision on the held-out sample and are kept off.

# Acknowledgements

The work arose from a collaboration with Ovloqul Xokiroev.

# References
