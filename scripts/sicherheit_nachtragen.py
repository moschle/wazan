"""sicherheit_nachtragen.py -- add line_deviation and short_lines (the quantities of the
free-verse rules) to the features of every poem in the corpus, so that the certainty of the
computed status can be shown. Nothing else changes."""
import json
import logging
import os
import sys

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, WURZEL)
logging.disable(logging.WARNING)
from analyzer import EnhancedTajikPoemAnalyzer as A, PoemPreprocessor

F = os.path.join(WURZEL, "tajik_corpus", "corpus", "corpus.json")
d = json.load(open(F, encoding="utf-8"))
pp = PoemPreprocessor()
for p in d["poems"]:
    body = pp.extract_poem_body(p["text"])["body"]
    p.setdefault("features", {})["line_deviation"] = round(A._laengen_abweichung(body), 3)
    p["features"]["short_lines"] = round(A._kurzzeilen(body), 3)
json.dump(d, open(F, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ergänzt:", len(d["poems"]))
