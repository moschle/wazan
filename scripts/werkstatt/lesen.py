"""lesen.py AUTOR STATUS START ANZAHL [radif] -- Gedichte für die Leseprüfung ausgeben.
STATUS: identified|free_verse|detection_failed|alle. Ausgabe: ID, Verszahl, Längenabweichung,
Automatik-Ergebnis, alle Verse (gekürzt). Bereits gelesene Texte werden übersprungen.
Texte nur lokal ausgeben, nie committen."""
import json, sys, logging
from pathlib import Path
W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(W)); logging.disable(logging.WARNING)
from corpus_core import reading_labels
from analyzer import PoemPreprocessor, EnhancedTajikPoemAnalyzer as E
autor, st, a, n = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
d = json.loads((W / "tajik_corpus/corpus/corpus.json").read_text(encoding="utf-8"))
aid = next(k for k, v in d["authors"].items() if v["name"].startswith(autor))
done = set(reading_labels())
pp = PoemPreprocessor()
ps = [p for p in d["poems"] if p["author_id"] == aid and p["text_sha256"] not in done
      and (st == "alle" or p["features"].get("meter_status_auto") == st)]
for p in ps[a:a + n]:
    body = pp.extract_poem_body(p["text"]).get("body_lines") or []
    f = p["features"]
    print(f"#{p['id']} n={len(body)} abw={E._laengen_abweichung(chr(10).join(body)):.2f} "
          f"auto={f.get('meter_status_auto')}/{f.get('meter')} radif={f.get('radif_text')}")
    for l in body[:8]:
        print("  " + l.strip()[:64])
print("REST", len(ps) - a - n)
