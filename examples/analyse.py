"""Analyse one poem from a UTF-8 text file without the app and without a corpus.

    python examples/analyse.py examples/rudaki.txt
    python examples/analyse.py examples/free_verse.txt

Prints the scansion of every line of verse (— long, ∪ short, × free, ⏓ open и/у) with
the metre found for it, then the poem's status (identified metre / free verse / not found) and
the quantities the free-verse rules look at.

Title, dedication and epigraph are separated exactly as in the app and in the
corpus (analyzer.PoemPreprocessor), and are listed as "not analysed". Like the
app, this takes a short first line without final punctuation for a title; to
have such a line scanned, end it with a comma or a full stop.
"""
import json
import logging
import sys
from dataclasses import asdict
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W / "src"))
logging.disable(logging.WARNING)

from wazan.analyzer import EnhancedTajikPoemAnalyzer, PoemPreprocessor  # noqa: E402
from wazan.corpus_core import extract_features  # noqa: E402
from wazan.persian_meters import aufloesen, muster_von  # noqa: E402

# ⏓ = open syllable with и/у (short or long), (∪) = possible overlength; as in the app
ROH = {"L": "—", "S": "∪", "X": "×", "u": "⏓", "o": "(∪)"}
GEWICHT = {"—": "—", "∪": "∪", "×": "×"}


def skansion(aruz, zeile):
    """Weights of one line, read under the best metre if it matches at 85 % or more."""
    r = aruz.analyze_meter(zeile)
    m = r.identified_meter if r.identified_meter not in (None, "unknown") else ""
    sym = getattr(aruz, "_letzte_symbole", None) or []  # reset by every analyze_meter call
    if sym:
        p = muster_von(m, sym) if m and r.pattern_accuracy >= 0.85 else None
        gelesen = aufloesen(sym, p) if p else None
        zeichen = [ROH[x] for x in gelesen if x] if gelesen else [ROH.get(x, "·") for x in sym]
    else:  # no Persian weights for this line: the weights of the result itself
        zeichen = []
        for silbe in r.line_scansion or []:
            w = silbe.get("weight") if isinstance(silbe, dict) else getattr(silbe, "weight", None)
            zeichen.append(GEWICHT.get(getattr(w, "value", w), "·"))
    return " ".join(zeichen), m or "no metre", r.pattern_accuracy


def main(pfad: str) -> None:
    # reading the file named on the command line is the purpose of this script
    text = Path(pfad).read_text(encoding="utf-8").strip()  # NOSONAR
    analysator = EnhancedTajikPoemAnalyzer(enable_corpus=False)
    aruz = analysator.structural_analyzer.aruz_analyzer
    # the same split as the poem-level analysis: title, dedication and epigraph are not verse
    teile = PoemPreprocessor().extract_poem_body(text)
    for art in ("title", "dedication", "epigraph"):
        if teile.get(art):
            print(f"{teile[art]}\n    ({art}, not analysed)")
    for zeile in teile["body_lines"]:
        muster, metrum, anteil = skansion(aruz, zeile)
        print(f"{zeile}\n    {muster}   {metrum} ({anteil:.0%})")

    analyse = analysator.analyze_poem(text)
    f = extract_features(json.loads(json.dumps(asdict(analyse), default=str)))
    print()
    for k in ("meter_status", "meter", "meter_share", "line_deviation", "short_lines",
              "rhyme_pattern", "radif_text", "lines", "mtld"):
        print(f"{k:15} {f.get(k)}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8")  # Windows writes cp1252 into a pipe or file otherwise
    main(sys.argv[1])
