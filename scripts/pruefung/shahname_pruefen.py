"""shahname_pruefen.py AV.json [N] -- the Tajik Shahnameh as a check of the scansion (not an independent test:
since 18 Dec 2026 it is part of the learning material). Every hemistich is in mutaqārib (∪ — — ∪ — — ∪ — — ∪ —). Text: Tajiki-Shahname (github.com/language-ml/Tajiki-Shahname,
02_Align Verses/aligned_verse_and_chapters.json; OCR of a Tajik edition), not part of this repository.
Prints: share of hemistichs recognised as mutaqārib (line level), share of 20-hemistich sections
recognised (poem level, rule: >= 40 % of lines at >= 85 %), and which syllables are weighed wrongly
(vowel, open or closed, word end), aligned to the metre."""
import collections
import json
import logging
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "src"))
logging.disable(logging.WARNING)
from wazan.analyzer import EnhancedTajikPoemAnalyzer  # noqa: E402
from wazan.persian_meters import aufloesen, grundmass  # noqa: E402

SOLL = "SLLSLLSLLSL"
VOK = "аеиоуӯӣяюёэ"


def zeilen(pfad):
    d = json.loads(Path(pfad).read_text(encoding="utf-8"))
    v = [re.sub(r'[!?"”“„*\d]+', "", z).strip() for c in d for z in c["tajik_verse"]]
    return [z for z in v if len(z.split()) >= 3]


def main():
    alle = zeilen(sys.argv[1])
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 3000
    random.seed(7)
    start = random.randrange(0, len(alle) - n)
    probe = alle[start:start + n]           # consecutive, so that sections are real passages
    a = EnhancedTajikPoemAnalyzer(enable_corpus=False).structural_analyzer.aruz_analyzer
    treffer, fehler, gesamt = [], collections.Counter(), collections.Counter()
    for z in probe:
        r = a.analyze_meter(z)
        fam = grundmass(r.identified_meter) if r.identified_meter not in (None, "unknown") else ""
        treffer.append(fam if r.pattern_accuracy >= 0.85 else "")
        sym, quelle = getattr(a, "_letzte_symbole", []), getattr(a, "_letzte_silben", [])
        paare = aufloesen(sym, SOLL, mit_soll=True) if len(quelle) == len(sym) else None
        for k, (wert, soll) in enumerate(paare or []):
            if not soll or soll == "X" or k == len(paare) - 1:
                continue
            syl, ende = quelle[k]
            vok = next((c for c in reversed(syl.lower()) if c in VOK), "-")
            klasse = f"{vok} {'offen' if syl.lower()[-1:] in VOK else 'geschl.'}{' Wortende' if ende else ''}"
            gesamt[klasse] += 1
            if sym[k] in "LS" and sym[k] != soll:
                fehler[(klasse, f"{sym[k]} statt {soll}")] += 1
    m = sum(t.startswith("mutaq") for t in treffer)
    print(f"{len(alle)} hemistichs, sample {n} (from {start})")
    print(f"line level: mutaqārib >= 85 %: {m} = {m / n:.1%}")
    abschn = [treffer[i:i + 20] for i in range(0, n - 19, 20)]
    ok = 0
    for ab in abschn:
        c = collections.Counter(t for t in ab if t)
        ok += bool(c) and c.most_common(1)[0][0].startswith("mutaq") and c.most_common(1)[0][1] >= 8
    print(f"poem level (20 hemistichs): {ok}/{len(abschn)} = {ok / len(abschn):.1%}")
    print("wrongly weighed syllables (11-syllable lines):")
    for (k, art), c in fehler.most_common(12):
        print(f"  {k:16s} {art}: {c} of {gesamt[k]} ({c / gesamt[k]:.0%})")


if __name__ == "__main__":
    main()
