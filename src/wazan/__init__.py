"""wazan: corpus and metre analysis of Tajik poetry.

Modules
-------
analyzer, persian_meters   scansion, metre inventory, rhyme, free-verse rules
corpus_core                corpus model (author, work, poem, attestation), readings, certainty
corpus_analysis            group comparisons over the corpus
wortfelder                 word fields
knowledge_export           public feature export and private snapshots
poem_splitter, pdf_handler, ocr_processor   reading poems from text, PDF and scans
i18n, ansichten            interface texts and the pages of the Streamlit app
"""
from pathlib import Path

# The repository folder that holds data/, tajik_corpus/ and snapshots/ (two levels above src/wazan/).
WURZEL = Path(__file__).resolve().parents[2]
