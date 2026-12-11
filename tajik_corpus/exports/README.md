# features_public.json

derived data of the wazan corpus. one record per poem: SHA-256 of the normalised text, incipit
(first line, at most 60 characters), work, author, year, and the computed features
(`meter`, `meter_share`, `meter_status`, `meter_status_auto`, `meter_status_source`, `stanza_form`,
`rhyme_pattern`, `has_radif`, `radif_text`, `lines`, syllable statistics, `mtld`, counts).
word counts are pooled per work (`vocabulary_by_work`, `neologisms_by_work`). the file contains
no poem texts.

`meter_status_source`: `human` (counted by hand), `llm` (machine reading, not checked by a person),
`automatic` (computed). `meter_status_auto` is always the computed result.

schema version: see `schema_version` in the file. generated with `python knowledge_export.py features`.

licence: CC BY 4.0. code: MIT (see LICENSE; data: LICENSE-DATA.md).
