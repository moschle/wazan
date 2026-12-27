"""druckmenge_etiketten.py ALLE.tsv -- find Ganjoor poems whose metre label does not belong to the text.

Ganjoor's labels are not equally reliable for all poets: in some sections (e.g. the ghazals of Hilālī and
of Sanāʾī) many poems carry the metre of another poem. Such a label would count against wazan in
data/goldmenge_drucke although the text is at fault for nothing.

Read: all usable lines (written by druckmenge_bauen.py with its fifth argument). For every Ganjoor poem with
at least MIN_ZEILEN lines the share of lines is counted whose syllable weights fit the labelled pattern or
one of its usual variants (the 'Skansion passt' of goldmenge_pruefen.py; the choice of the metre plays no
part). A poem in which fewer than SCHWELLE of the lines fit is listed in
data/goldmenge_drucke/etikett_zweifel.tsv and left out by druckmenge_bauen.py. In the gold set 96 % of the
lines fit their label; a poem below 25 % is not a weakness of the weighing but a wrong label.

The list depends on the rules it was written with (column and quellen.json name them); it is written once
and not renewed with later rules, so the set stays the same."""
import csv
import logging
import os
import sys
from collections import defaultdict
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, os.environ.get("WAZAN_SRC") or str(W / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
logging.disable(logging.WARNING)
MIN_ZEILEN, SCHWELLE = 6, 0.25


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    from goldmenge_pruefen import familie_von_muster

    from wazan.analyzer import AruzMeterAnalyzer
    from wazan.corpus_core import regelstand
    from wazan.persian_meters import MUSTER, _passung, grundmass
    a = AruzMeterAnalyzer()
    je = defaultdict(lambda: [0, 0, "", ""])
    with open(sys.argv[1], encoding="utf-8", newline="") as f:
        for z in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            a.analyze_meter(z["text"])
            sym = tuple(getattr(a, "_letzte_symbole", None) or ())
            soll = familie_von_muster(z["muster"], MUSTER, grundmass)
            varianten = [z["muster"]] + [m for nm, m in MUSTER if soll is not None and grundmass(nm) == soll]
            passt = bool(sym) and max((_passung(sym, m) or 0) / len(m) for m in varianten) >= 0.85
            e = je["https://ganjoor.net" + z["ganjoor"]]
            e[0] += 1
            e[1] += passt
            e[2], e[3] = z["dichter"], z["rhythmus"]
    regeln = regelstand()["hash"]
    aus = W / "data" / "goldmenge_drucke" / "etikett_zweifel.tsv"
    n = 0
    with open(aus, "w", encoding="utf-8") as f:
        f.write("ganjoor\tdichter\trhythmus\tzeilen\tpassend\tregeln\n")
        for url in sorted(je):
            z, p, d, r = je[url]
            if z >= MIN_ZEILEN and p / z < SCHWELLE:
                f.write(f"{url}\t{d}\t{r}\t{z}\t{p}\t{regeln}\n")
                n += 1
    gross = sum(1 for z, *_ in je.values() if z >= MIN_ZEILEN)
    stufen = [0] * 10  # poems by share of fitting lines, in tenths: two heaps, hardly anything between
    for z, p, *_ in je.values():
        if z >= MIN_ZEILEN:
            stufen[min(9, int(10 * p / z))] += 1
    print("Gedichte nach Anteil passender Zeilen (Zehntel):", stufen)
    print(f"{n} von {gross} Gedichten mit mindestens {MIN_ZEILEN} Zeilen: Etikett passt nicht zum Text")


if __name__ == "__main__":
    main()
