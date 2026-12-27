"""halteteil_bauen.py PARSTRANSLIT GANJOOR -- build the hold-out comparison set data/goldmenge_halteteil/.

Same sources and method as goldmenge_bauen.py, but only lines of Ganjoor poets that are NOT in its list
DICHTER and that match no poem of those poets. Neither the gold set nor the learned matching
(scripts/abgleich_lernen.py, which learns from the poets in DICHTER) has seen these lines, so the set is
for measuring only: do not tune rules on it.

With the ParsTranslit data of December 2026 this is almost entirely the Garshāspnāma of Asadī Ṭūsī
(mutaqārib); the few lines of other poets are kept when their metre has at least MIN_MASS lines.

Written (tab-separated, UTF-8, sorted, the same output for the same inputs; columns as in data/goldmenge):
  halbverse.tsv  N_HALB hemistichs, at most PRO_GEDICHT per Ganjoor poem
  gedichte.tsv   N_GEDICHTE pseudo-poems of 8 consecutive hemistichs of one Ganjoor poem
  quellen.json   inputs, commits, counts
Measure with: python scripts/pruefung/goldmenge_pruefen.py --menge data/goldmenge_halteteil"""
import collections
import hashlib
import json
import os
import random
import sys
from pathlib import Path

import goldmenge_bauen as gb

W = Path(__file__).resolve().parent.parent.parent
AUS = W / "data" / "goldmenge_halteteil"
N_HALB, PRO_GEDICHT, N_GEDICHTE, MIN_MASS = 2000, 14, 150, 20


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    pt, gj = Path(sys.argv[1]), Path(sys.argv[2])
    roh = pt / "data" / "raw"
    bekannt = gb.ganjoor_verzeichnis(gj)  # the poets of the gold set and of the learned matching
    alt = list(gb.DICHTER)
    gb.DICHTER = sorted(d for d in os.listdir(gj / "poets") if d not in alt and (gj / "poets" / d).is_dir())
    neu = gb.ganjoor_verzeichnis(gj)
    weitere, gb.DICHTER = gb.DICHTER, alt
    quellen = (roh / "stibiumghost_updated" / "poetry_parts.tsv", roh / "shahnameh" / "shahnameh.tsv",
               roh / "masnavi" / "masnavi.tsv")
    treffer, gesehen = [], set()
    for f in quellen:
        for nr, z in enumerate(f.read_text(encoding="utf-8").splitlines()):
            t = z.split("\t")
            if len(t) < 2 or not t[0].strip():
                continue
            tj, k = t[0].strip(), gb.norm(t[1])
            if k in neu and k not in bekannt and tj not in gesehen:
                gesehen.add(tj)
                d, url, r = neu[k]
                m = gb.muster(r)
                if m:
                    treffer.append({"dichter": d, "url": url, "rhythmus": r, "muster": m, "text": tj,
                                    "stelle": (f.name, nr)})
    je_mass = collections.Counter(t["rhythmus"] for t in treffer)
    treffer = [t for t in treffer if je_mass[t["rhythmus"]] >= MIN_MASS]
    rnd = random.Random(11)
    # pseudo-poems first: runs of 8 consecutive lines of one poem, one run per poem while poems last
    laeufe, lauf = [], []
    for t in treffer:
        if lauf and (t["url"] != lauf[-1]["url"]
                     or t["stelle"] != (lauf[-1]["stelle"][0], lauf[-1]["stelle"][1] + 1)):
            lauf = []
        lauf.append(t)
        if len(lauf) == 8:
            laeufe.append(lauf)
            lauf = []
    rnd.shuffle(laeufe)
    rang, je_url = [], collections.Counter()
    for la in laeufe:  # the n-th run of a poem gets rank n: every poem once before any poem twice
        rang.append(je_url[la[0]["url"]])
        je_url[la[0]["url"]] += 1
    laeufe = [la for _, _, la in sorted(zip(rang, range(len(laeufe)), laeufe), key=lambda x: x[:2])]
    gedichte = laeufe[:N_GEDICHTE]
    in_gedichten = {t["text"] for la in gedichte for t in la}
    rest = [t for t in treffer if t["text"] not in in_gedichten]
    rnd.shuffle(rest)
    je_gedicht, halb = collections.Counter(), []
    for durchgang in range(1, 1000):  # round-robin over poems: at most `durchgang` lines per poem so far
        for t in rest:
            if len(halb) >= N_HALB:
                break
            if je_gedicht[t["url"]] < min(durchgang, PRO_GEDICHT) and not t.get("gewaehlt"):
                t["gewaehlt"] = True
                je_gedicht[t["url"]] += 1
                halb.append(t)
        if len(halb) >= N_HALB or durchgang >= PRO_GEDICHT:
            break

    AUS.mkdir(parents=True, exist_ok=True)
    halb.sort(key=lambda t: (t["rhythmus"], t["dichter"], t["url"], t["text"]))
    with open(AUS / "halbverse.tsv", "w", encoding="utf-8") as f:
        f.write("id\tdichter\tganjoor\trhythmus\tmuster\ttext\n")
        for i, t in enumerate(halb, 1):
            f.write(f"x{i:04d}\t{t['dichter']}\thttps://ganjoor.net{t['url']}\t{t['rhythmus']}\t{t['muster']}\t{t['text']}\n")
    gedichte.sort(key=lambda la: (la[0]["rhythmus"], la[0]["url"], la[0]["text"]))
    with open(AUS / "gedichte.tsv", "w", encoding="utf-8") as f:
        f.write("gedicht\tzeile\tdichter\tganjoor\trhythmus\tmuster\ttext\n")
        for i, la in enumerate(gedichte, 1):
            for j, t in enumerate(la, 1):
                f.write(f"y{i:03d}\t{j}\t{t['dichter']}\thttps://ganjoor.net{t['url']}\t{t['rhythmus']}\t{t['muster']}\t{t['text']}\n")
    sha = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(AUS.glob("*.tsv"))}
    (AUS / "quellen.json").write_text(json.dumps({
        "parstranslit": {"url": "https://github.com/merchantrayyan/ParsTranslit", "commit": gb.commit(pt),
                         "ohne_lokale_aenderungen": gb.sauber(pt), "lizenz": "MIT"},
        "ganjoor": {"url": "https://github.com/ganjoor/ganjoor-data", "commit": gb.commit(gj),
                    "ohne_lokale_aenderungen": gb.sauber(gj), "ausgeschlossene_dichter": alt,
                    "weitere_dichter": len(weitere)},
        "zeilen_zugeordnet": len(treffer),
        "halbverse": len(halb), "gedichte": len(gedichte),
        "dichter_zugeordnet": dict(sorted(collections.Counter(t["dichter"] for t in treffer).items())),
        "masse_zugeordnet": dict(sorted(collections.Counter(t["rhythmus"] for t in treffer).items())),
        "ganjoor_gedichte_halbverse": len({t["url"] for t in halb}),
        "sha256": sha}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(treffer)} Zeilen zugeordnet; {len(halb)} Halbverse aus {len({t['url'] for t in halb})} "
          f"Gedichten, {len(gedichte)} Pseudogedichte")


if __name__ == "__main__":
    main()
