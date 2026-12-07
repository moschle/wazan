"""sicherheit_nachtragen.py -- add line_deviation and short_lines (the quantities of the
free-verse rules) to the features of every poem in the corpus, so that the certainty of the
computed status can be shown. Nothing else changes."""
import json
from pathlib import Path
import logging
import os
import sys

WURZEL = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, WURZEL)
logging.disable(logging.WARNING)
from analyzer import EnhancedTajikPoemAnalyzer as A, PoemPreprocessor

F = os.path.join(WURZEL, "tajik_corpus", "corpus", "corpus.json")
d = json.loads(Path(F).read_text(encoding="utf-8"))
pp = PoemPreprocessor()
for p in d["poems"]:
    body = pp.extract_poem_body(p["text"])["body"]
    p.setdefault("features", {})["line_deviation"] = round(A._laengen_abweichung(body), 3)
    p["features"]["short_lines"] = round(A._kurzzeilen(body), 3)
Path(F).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
print("ergänzt:", len(d["poems"]))
