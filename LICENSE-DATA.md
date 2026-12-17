# Data

The MIT licence in [`LICENSE`](LICENSE) covers the source code only. It does
not cover the poetry corpus or any poem texts.

**Corpus texts.** Full texts remain the property of their authors and rights
holders, are stored locally, and are excluded from this repository by
.gitignore and .dockerignore.

**Derived data.** The feature layer under `tajik_corpus/exports/` (and its copy
in `docs/`) is made available under CC BY 4.0. Each record contains the first
line of its poem, at most 60 characters, as a short quotation to identify it.
The licence covers the computed data, not these quotations; their wording
remains with the rights holders.

**Examples.** The two texts in `examples/` are the only poem texts in the
repository: six lines by Rūdakī (10th century, in the public domain) and a
short free-verse text written for the tests, which may be used under the MIT
licence like the code.

**Vowel-length lexicon.** `data/vokallaengen.json` lists, for each word, only
whether its и, у, е and э are long or short. It was derived from the parallel
Persian–Tajik texts and the transliteration model published with ParsTranslit
(Merchant & Tang 2026, MIT licence); it contains no running text. Part of those
parallel texts comes from a collection whose own licence is not stated; the
derived list is offered under CC BY 4.0 with that reservation.
