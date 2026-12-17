"""p3r_pruefen.py p3r_kyr.tsv -- metre recognition on P3R passages in Tajik Cyrillic (from
p3r_kyrillisch.py). Per hemistich: is the recognised basic measure (>= 85 %) the one Ganjoor gives, and
is it at least among the candidates? Per passage (rule of the app: >= 40 % of the lines in one basic
measure): is the passage's measure right? Only metres that are in the inventory count."""
import collections
import csv
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
logging.disable(logging.WARNING)
from wazan.analyzer import EnhancedTajikPoemAnalyzer  # noqa: E402
from p3r_abdeckung import muster  # noqa: E402
from wazan.persian_meters import METREN, grundmass  # noqa: E402


def familie_von(prosodie):
    m = muster(prosodie)
    if not m:
        return None
    for name, p in METREN:
        k = p.replace(" ", "")
        for v in {k, k[:-3] + "LL" if k.endswith("SSL") else k, k[:-2] + "SSL" if k.endswith("LL") else k}:
            if v[:-1] == m[:-1]:
                return grundmass(name)
    return None


def main():
    a = EnhancedTajikPoemAnalyzer(enable_corpus=False).structural_analyzer.aruz_analyzer
    abschn = collections.defaultdict(list)
    for z in csv.DictReader(Path(sys.argv[1]).read_text(encoding="utf-8").splitlines(), delimiter="\t"):
        abschn[z["abschnitt"]].append(z)
    zeile = collections.Counter()
    ab_ok = ab_n = 0
    for zz in abschn.values():
        gold = familie_von(zz[0]["prosodie"])
        if not gold:
            continue
        ab_n += 1
        stimmen = collections.Counter()
        for z in zz:
            r = a.analyze_meter(z["vers"])
            top = grundmass(r.identified_meter) if r.pattern_accuracy >= 0.85 and r.identified_meter not in (None, "unknown") else ""
            kand = {grundmass(x[0]) for x in (r.alternative_meters or []) if isinstance(x, (list, tuple)) and len(x) == 2
                    and isinstance(x[1], float) and x[1] >= 0.85} | ({top} if top else set())
            zeile["n"] += 1
            zeile["top"] += top == gold
            zeile["kand"] += gold in kand
            for k in kand:
                stimmen[k] += 1
        # strikt: das Gold-Maß muss allein vorn liegen; ein Gleichstand zählt als falsch (vorher entschied
        # dort die Hash-Reihenfolge der Kandidatenmenge, und das Ergebnis schwankte von Lauf zu Lauf)
        vorn = stimmen.most_common(2)
        if vorn and vorn[0][0] == gold and (len(vorn) == 1 or vorn[1][1] < vorn[0][1]) \
                and stimmen[gold] >= max(2, 0.4 * len(zz)):
            ab_ok += 1
    n = zeile["n"]
    print(f"hemistichs: {n}; recognised measure right: {zeile['top'] / n:.1%}; right measure among candidates: {zeile['kand'] / n:.1%}")
    print(f"passages: {ab_n}; measure right: {ab_ok / ab_n:.1%}")


if __name__ == "__main__":
    main()
