# features_public.json

derived data of the wazan corpus. one record per poem: SHA-256 of the normalised text, incipit
(first line, at most 60 characters), work, author, year, and the computed features
(`meter`, `meter_share`, `meter_status`, `meter_status_auto`, `meter_status_source`, `stanza_form`,
`rhyme_pattern`, `has_radif`, `radif_text`, `lines`, syllable statistics, `mtld`, counts).
word counts are pooled per work (`vocabulary_by_work`, and `not_in_lexicon_by_work`: words the analyzer did not
find in its lexicon, at most 10 per poem; misspellings and OCR errors included, so not a list of neologisms).
the file contains no poem texts. where a poem was printed more than once, `attestations[].stellen` quotes the
passages that differ, as pairs [text of the poem record, this printing]: together at most a third of the words of
the poem, short passages first. of longer passages `stellen_gesperrt` gives the number of words only; their
wording is available with research access. `geaendert` is the share of words changed, over the whole text.

whether a poem is free verse is `meter_status` alone. `stanza_form` names a fixed form (ghazal, rubāʿī,
masnavī ...) where one was recognised; `no_fixed_form` and `unknown` mean none was. `metadata.software_version`
names the version and commit that computed the classifications (`unknown` if not recorded, `mixed` if poems
were analysed with different versions: then see `poems[].analysed_with`, and for analysed poems without it
`metadata.software_version_unstamped`); `metadata.exported_with` names the
code that wrote the file. format version: `schema_version` 3.1.0 (since wazan 2.2.0; 3.0.0 had `stanza_form =
free_verse`, `neologism_count` and `neologisms_by_work`).

`meter_status_source`: `human` (counted by hand), `llm` (machine reading, not checked by a person),
`automatic` (computed). `meter_status_auto` is always the computed result.

generated with `PYTHONPATH=src python -m wazan.knowledge_export features`.

licence: CC BY 4.0. code: MIT (see LICENSE; data: LICENSE-DATA.md).
