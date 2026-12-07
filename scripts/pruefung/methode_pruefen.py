"""methode_pruefen.py AUSGABE [START ENDE] -- Automatik (ohne Lesung) für alle gelesenen Gedichte
berechnen und mit der Lesung vergleichen. Schalter über Umgebungsvariablen (TPA_OHNE_BAYT,
TPA_OHNE_PAARE). Teil 'test' = Prüfsumme beginnt mit e/f oder Gold-Stichprobe Seed 7."""
import json, sys, logging
from dataclasses import asdict
from pathlib import Path
W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(W)); logging.disable(logging.WARNING)
from corpus_core import reading_labels, extract_features
from analyzer import EnhancedTajikPoemAnalyzer
L = reading_labels()
gold7 = {x["sha256"] for x in json.loads((W / "data/validierung/farzona_metrum_gold.json").read_text())["stichproben"].get("7", [])}
d = json.loads((W / "tajik_corpus/corpus/corpus.json").read_text(encoding="utf-8"))
ps = [p for p in d["poems"] if L.get(p["text_sha256"]) not in (None, "?", "ocr")]
a, b = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (0, len(ps))
an = EnhancedTajikPoemAnalyzer(enable_corpus=False); out = []
for p in ps[a:b]:
    f = extract_features(json.loads(json.dumps(asdict(an.analyze_poem(p["text"])), default=str)))
    out.append({"id": p["id"], "frei": L[p["text_sha256"]] == "frei", "auto": f["meter_status"],
                "test": p["text_sha256"][0] in "ef" or p["text_sha256"] in gold7})
Path(sys.argv[1]).write_text(json.dumps(out))
