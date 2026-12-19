"""skansion_pruefen.py -- measure the scansion line by line against the lines scanned by hand in the
app (data/validierung/skansion.jsonl), as in Tiryaki (2026): share of lines scanned fully correctly
and share of correct syllables, for the development and the test share (poem hash e/f = test).
'X' (free syllable) agrees with anything. The scansion is recomputed with the current code."""
import json
from pathlib import Path
import logging
import os
import sys

W = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(W, "src"))
logging.disable(logging.WARNING)


def gleich(a, b):
    return a == b or "X" in (a, b)


def main():
    f = sys.argv[1] if len(sys.argv) > 1 else os.path.join(W, "data", "validierung", "skansion.jsonl")
    if not os.path.exists(f):
        print("no lines scanned by hand yet (data/validierung/skansion.jsonl)")
        return
    soll = {}
    for z in Path(f).read_text(encoding="utf-8").splitlines():
        if z.strip():
            d = json.loads(z)
            soll[d["vers_sha256"]] = d  # the latest reading of a line counts
    from wazan.analyzer import EnhancedTajikPoemAnalyzer, PoemPreprocessor
    from wazan.corpus_core import text_hash
    from wazan.testanteil import held_out
    a = EnhancedTajikPoemAnalyzer(enable_corpus=False).structural_analyzer.aruz_analyzer
    korpus = json.loads(Path(os.path.join(W, "tajik_corpus", "corpus", "corpus.json")).read_text(encoding="utf-8"))
    texte = {p["text_sha256"]: p["text"] for p in korpus["poems"]}
    erg = {"dev": [0, 0, 0, 0], "test": [0, 0, 0, 0]}  # lines, lines correct, syllables, syllables correct
    for d in soll.values():
        text = texte.get(d["sha256"])
        if not text:
            continue
        zeilen = {text_hash(z.strip()): z.strip() for z in PoemPreprocessor().extract_poem_body(text)["body_lines"] if z.strip()}
        if d["vers_sha256"] not in zeilen:
            continue
        r = a.analyze_meter(zeilen[d["vers_sha256"]])
        ist = "".join({"—": "L", "∪": "S", "×": "X"}.get(getattr(getattr(s, "weight", None), "value", None)
                      if not isinstance(s, dict) else getattr(s.get("weight"), "value", s.get("weight")), "?")
                      for s in r.line_scansion or [])
        e = erg["test" if held_out(d["sha256"]) else "dev"]
        e[0] += 1
        e[1] += len(ist) == len(d["soll"]) and all(gleich(x, y) for x, y in zip(ist, d["soll"]))
        e[2] += len(d["soll"])
        e[3] += sum(gleich(x, y) for x, y in zip(ist, d["soll"]))
    print("| share | lines | fully correct | syllables correct |\n|---|---|---|---|")
    for k, (n, ok, s, sok) in erg.items():
        print(f"| {k} | {n} | {ok / n:.1%} | {sok / s:.1%} |" if n else f"| {k} | 0 | - | - |")


if __name__ == "__main__":
    main()
