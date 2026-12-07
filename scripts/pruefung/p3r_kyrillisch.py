"""p3r_kyrillisch.py P3R.csv MODELL AUSGABE.tsv [N] -- a test set for metre recognition in Tajik script:
N passages of up to 8 consecutive couplets of the same metre from P3R (Shahrestani & Haghir Chehreghani
2025, metres from Ganjoor, CC BY 4.0) are transliterated hemistich by hemistich into Tajik Cyrillic with
ParsTranslit (Merchant & Tang 2026; ctranslate2 model ct2_fatg from
github.com/merchantrayyan/ParsTranslit). Output: passage, metre (Ganjoor), Cyrillic hemistich.
The transliteration has its own errors (normalised CER about 0.05); the set is no perfect gold standard."""
import csv
from pathlib import Path
import random
import re
import sys

import ctranslate2


def zeichen(text):
    text = re.sub(r"[^\w\s‌]", " ", text)
    w = text.split()
    return list("_".join(f"@{x}$" for x in w))


def main():
    quelle, modell, ziel = sys.argv[1:4]
    n = int(sys.argv[4]) if len(sys.argv) > 4 else 500
    zeilen = list(csv.DictReader(Path(quelle).read_text(encoding="utf-8").splitlines()))
    # passages: runs of consecutive rows with the same metre (P3R keeps a poem's couplets together)
    laeufe, start = [], 0
    for i in range(1, len(zeilen) + 1):
        if i == len(zeilen) or zeilen[i]["PROSODY"] != zeilen[start]["PROSODY"]:
            if i - start >= 4:
                laeufe.append((start, min(i, start + 8)))
            start = i
    random.seed(2026)
    wahl = random.sample(laeufe, min(n, len(laeufe)))
    tr = ctranslate2.Translator(modell)
    with open(ziel, "w", encoding="utf-8", newline="") as fh:
        out = csv.writer(fh, delimiter="\t")
        out.writerow(["abschnitt", "prosodie", "vers"])
        for k, (a, b) in enumerate(wahl):
            halb = [z[v].replace("‏", "").strip() for z in zeilen[a:b] for v in ("VERSE1", "VERSE2")]
            res = tr.translate_batch([zeichen(h) for h in halb], beam_size=5, max_batch_size=64)
            for r in res:
                kyr = "".join(r[0]["tokens"]).replace("@", "").replace("$", "").replace("_", " ").strip()
                out.writerow([k, zeilen[a]["PROSODY"].strip(), kyr])
            if k % 50 == 0:
                print(k, flush=True)


if __name__ == "__main__":
    main()
