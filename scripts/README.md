# scripts

| Folder | What it is for | Who needs it |
|---|---|---|
| `pruefung/` | Checks behind the figures in the README, the method page and `paper.md`: agreement with the hand counts, development vs. test share, coverage of the metre inventory (P3R), the Tajik Shahnameh, P3R in Tajik Cyrillic, scansion line by line. | anyone who wants to reproduce or review the results |
| `ocr_tesseract.py` | Local OCR for Tajik Cyrillic PDFs (Tesseract, model `tgk`). | anyone adding scanned books |
| `mac_app_bauen.sh` | Puts wazan into `~/Applications` as a macOS app. | macOS users |
| `werkstatt/` | One-off steps with which the present corpus was built and corrected: OCR and segmentation of the Farzona volumes, the Dilorom volumes, page corrections, reading rounds, migrations, the public page. Kept for the record of how the corpus came about. | not needed to use wazan |

Run every script from the project folder, e.g. `python scripts/pruefung/validierung.py`.
