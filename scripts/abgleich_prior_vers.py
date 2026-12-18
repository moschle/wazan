#!/usr/bin/env python3
"""Builds data/abgleich_prior_vers.json: the prior over metre families for the learned matching
(src/wazan/lernabgleich.py) as the log share of couplets per family in P3R (Shahrestani & Haghir
Chehreghani 2025, 1.34 million couplets from Ganjoor with their metre, CC BY 4.0).

    python scripts/abgleich_prior_vers.py P3R.csv

Couplets whose metre is not in wazan's list are left out. The same input gives the same file."""
import collections
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W / "src"))
sys.path.insert(0, str(W / "scripts" / "pruefung"))
from goldmenge_bauen import muster  # noqa: E402
from goldmenge_pruefen import familie_von_muster  # noqa: E402
from wazan.persian_meters import MUSTER, grundmass  # noqa: E402


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    quelle = Path(sys.argv[1])
    c, ohne = collections.Counter(), 0
    with open(quelle, encoding="utf-8", newline="") as fh:
        for z in csv.DictReader(fh):
            m = muster(z["PROSODY"].strip())
            f = familie_von_muster(m, MUSTER, grundmass) if m else None
            if f:
                c[f] += 1
            else:
                ohne += 1
    n = sum(c.values())
    out = {"quelle": "P3R (Shahrestani & Haghir Chehreghani 2025), CC BY 4.0",
           "sha256": hashlib.sha256(quelle.read_bytes()).hexdigest(),
           "verspaare": n, "ohne_mass_im_verzeichnis": ohne,
           "prior": {f: round(math.log(k / n), 6) for f, k in sorted(c.items())}}
    (W / "data" / "abgleich_prior_vers.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                                                         encoding="utf-8")
    print(n, "Verspaare,", len(c), "Familien")


if __name__ == "__main__":
    main()
