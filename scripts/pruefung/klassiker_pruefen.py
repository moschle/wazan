"""klassiker_pruefen.py PARSTRANSLIT [N] -- public test of the metre recognition, no corpus needed.

Hemistichs of the Shahnameh (mutaqārib) and of Rūmī's Masnavī (ramal musaddas) in Tajik Cyrillic, and
Tajik prose as a null model, all from ParsTranslit (Merchant & Tang 2026, MIT; clone of
https://github.com/merchantrayyan/ParsTranslit). Random samples of N lines each (seed 42):
  - share of verse lines recognised in their own basic measure (>= 85 %), and in any measure;
  - share of prose stretches of 10-12 vowels that some metre accepts (chance matches);
  - status of 60 pseudo-poems of 8 lines each: Shahnameh, Masnavī, and prose cut to equal length
    (a prose 'poem' with a metre is a false bound verse).
These lines are left out of the vowel-length lexicon (scripts/vokallaengen_bauen.py)."""
import json
import logging
import random
import re
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(W / "src"))
logging.disable(logging.WARNING)
from wazan.analyzer import AruzMeterAnalyzer, EnhancedTajikPoemAnalyzer  # noqa: E402
from wazan.corpus_core import extract_features  # noqa: E402
from wazan.persian_meters import grundmass  # noqa: E402

VOKALE = set("аеиоуӯӣяюёэ")


def zeilen(datei):
    return [z.split("\t")[0].strip() for z in datei.read_text(encoding="utf-8").splitlines() if z.strip()]


def prosa_stuecke(saetze, n):
    out = []
    for s in saetze:
        stueck, k = [], 0
        for w in re.sub(r"[^\w\s-]", "", s).split():
            if w.isdigit():
                stueck, k = [], 0
                continue
            stueck.append(w)
            k += sum(c in VOKALE for c in w.lower())
            if k >= 10:
                if k <= 12:
                    out.append(" ".join(stueck))
                stueck, k = [], 0
        if len(out) >= n:
            break
    return out[:n]


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    roh = Path(sys.argv[1]) / "data" / "raw"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 1000
    random.seed(42)
    sh = random.sample(zeilen(roh / "shahnameh" / "shahnameh.tsv"), n)
    ma = random.sample(zeilen(roh / "masnavi" / "masnavi.tsv"), n)
    saetze = zeilen(roh / "stibiumghost_updated" / "prose_parts.tsv")
    random.shuffle(saetze)
    pr = prosa_stuecke(saetze, n)
    a = AruzMeterAnalyzer()

    def anteile(ls, soll):
        richtig = irgendein = 0
        for z in ls:
            r = a.analyze_meter(z)
            if r.identified_meter != "unknown" and r.pattern_accuracy >= 0.85:
                irgendein += 1
                richtig += grundmass(r.identified_meter) == soll
        return (richtig / len(ls), irgendein / len(ls)) if ls else (0.0, 0.0)

    an = EnhancedTajikPoemAnalyzer(enable_corpus=False)

    def status(ls):
        text = "\n".join(z[:1].upper() + z[1:] for z in ls)
        return extract_features(json.loads(json.dumps(asdict(an.analyze_poem(text)), default=str)))["meter_status"]

    print("| Prüfmenge | richtiges Grundmaß | irgendein Maß | Gedichte zu 8 Zeilen (bis 60) |\n|---|---|---|---|")
    for name, ls, soll in (("Schāhnāme", sh, "mutaqārib musamman"), ("Masnavī", ma, "ramal musaddas"),
                           ("Prosa", pr, None)):
        r, i = anteile(ls, soll)
        g = Counter(status(ls[k:k + 8]) for k in range(0, min(480, len(ls) - 7), 8))
        print(f"| {name} (n = {len(ls)}) | {f'{r:.1%}' if soll else '-'} | {i:.1%} | "
              + ", ".join(f"{k} {v}" for k, v in sorted(g.items())) + " |")


if __name__ == "__main__":
    main()
