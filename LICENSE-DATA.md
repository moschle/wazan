# Data

The MIT licence in [`LICENSE`](LICENSE) covers the source code only. It does
not cover the poetry corpus or any poem texts.

**Corpus texts.** Apart from the public-domain texts below, full texts remain the property of their authors and rights
holders, are stored locally, and are excluded from this repository by
.gitignore and .dockerignore.

**Public-domain texts.** `data/gemeinfrei/` holds the full texts of 662 poems
by Abulqosim Lohuti (d. 1957). Tajik law protects a work for 50 years after the
author's death, so these texts are in the public domain in Tajikistan. Every
record carries the reason and its source (`rechte`). Only the poems are
included: prefaces, commentaries, notes, variant apparatus and other
contributions of present-day editors are left out, and so are translations.
The selection, segmentation and metadata
of this folder are offered under CC0 1.0.

Outside Tajikistan the term can be longer. Germany applies the comparison of
terms (Berne Convention, Art. 7(8); EU Term Directive
2006/116/EC, Art. 7): a work is protected no
longer than in its country of origin, which is Tajikistan (50 years) for works
first published there. For any of Lohuti's poems first published in Moscow, the Russian term of 70
years could run until the end of 2027. If a rights holder objects, the texts
concerned will be removed.

**Derived data.** The feature layer under `tajik_corpus/exports/` (and its copy
in `docs/`) is made available under CC BY 4.0. Each record contains the first
line of its poem, at most 60 characters, as a short quotation to identify it.
The licence covers the computed data, not these quotations; their wording
remains with the rights holders.

**Examples.** The two texts in `examples/` are the only poem texts in the
repository: six lines by Rūdakī (10th century, in the public domain) and a
short free-verse text written for the tests, which may be used under the MIT
licence like the code.

**Lines of classical poets from printed editions.** `data/goldmenge_drucke/`
holds 2,915 single hemistichs and 282 passages of eight hemistichs by poets of
the 10th to 17th century and by Muḥammad Iqbāl (d. 1938), all in the public
domain, each with the address of the poem at Ganjoor. The Cyrillic spelling is
that of the printed Tajik editions named in `quellen.json`; no whole work is
reproduced. If a rights holder of an edition objects, the lines concerned will
be removed.

**Vowel-length lexicon.** `data/vokallaengen.json` lists, for each word, only
whether its и, у, е and э are long or short. It was derived from the parallel
Persian–Tajik texts and the transliteration model published with ParsTranslit
(Merchant & Tang 2026, MIT licence); it contains no running text. Part of those
parallel texts comes from a collection whose own licence is not stated; the
derived list is offered under CC BY 4.0 with that reservation.
