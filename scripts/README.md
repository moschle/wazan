# scripts

| Folder | What it is for | Who needs it |
|---|---|---|
| `pruefung/` | Checks behind the figures in the README, the method page and `paper.md`: agreement with the hand counts, development vs. test share, coverage of the metre inventory (P3R), the Tajik Shahnameh, P3R in Tajik Cyrillic, scansion line by line; classical texts and prose from ParsTranslit (`klassiker_pruefen.py`); comparison of rule variants on the local corpus (`regeln_vergleichen.py`). | anyone who wants to reproduce or review the results |
| `vokallaengen_bauen.py` | Builds `data/vokallaengen.json` (vowel length of и/у/е/э by Persian spelling) from a ParsTranslit checkout. | anyone rebuilding the optional lexicon |
| `ocr_tesseract.py` | Local OCR for Tajik Cyrillic PDFs (Tesseract, model `tgk`). | anyone adding scanned books |
| `mac_app_bauen.sh` | Puts wazan into `~/Applications` as a macOS app. | macOS users |

Run every script from the project folder, e.g. `python scripts/pruefung/validierung.py`.
