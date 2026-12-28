"""methode_pruefen.py AUSGABE [START ENDE] [--mit-maschine] [--ohne-runde NAME] -- Automatik (ohne Lesung) für die
gelesenen Gedichte berechnen und mit der Lesung vergleichen. Schalter über Umgebungsvariablen
(TPA_OHNE_BAYT, TPA_OHNE_PAARE ...). Teil 'test' = Prüfsumme beginnt mit e/f; bei Maschinenlesungen (--mit-maschine) zusätzlich die
Farzona-Stichprobe Seed 7. Lesungen von Hand werden wie in validierung.py nur nach der Prüfsumme geteilt.

Standard seit 2.2.0: nur Lesungen von Hand. Mit --mit-maschine auch die ungeprüften Maschinenlesungen
(so wurden die Regeländerungen bis 2.1.2 verglichen); jede Zeile der Ausgabe trägt ihre Quelle.
Jede Zeile nennt die Leserunde ihrer Lesung (Feld runde in review.jsonl), damit eine Runde, die nach einer
Regel gelesen wurde, getrennt ausgewiesen wird; --ohne-runde NAME (mehrfach möglich) lässt eine Runde ganz weg.
Mit --persisch läuft danach die Gegenprüfung der Maßbenennung über die persische Fassung (persisch_gegenpruefung.py)."""
import json, sys, logging
from dataclasses import asdict
from pathlib import Path
W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(W / "src")); logging.disable(logging.WARNING)
from wazan.corpus_core import reading_records, reading_rounds, extract_features
from wazan.testanteil import held_out
from wazan.analyzer import EnhancedTajikPoemAnalyzer
MIT_MASCHINE = "--mit-maschine" in sys.argv
PERSISCH = "--persisch" in sys.argv
sys.argv = [a for a in sys.argv if a not in ("--mit-maschine", "--persisch")]
OHNE = tuple(sys.argv[i + 1] for i, a in enumerate(sys.argv[:-1]) if a == "--ohne-runde")
sys.argv = [a for i, a in enumerate(sys.argv) if a != "--ohne-runde" and (i == 0 or sys.argv[i - 1] != "--ohne-runde")]
R = {k: v for k, v in reading_records(ohne_runden=OHNE).items() if MIT_MASCHINE or v[1] == "human"}
RUNDE = reading_rounds()
L = {k: v[0] for k, v in R.items()}
gold7 = {x["sha256"] for x in json.loads((W / "data/validierung/farzona_metrum_gold.json").read_text())["stichproben"].get("7", [])}
KORPUS = W / "tajik_corpus/corpus/corpus.json"
if not KORPUS.exists():
    sys.exit(f"{KORPUS} fehlt: methode_pruefen.py braucht den lokalen Korpus mit Gedichttexten.")
d = json.loads(KORPUS.read_text(encoding="utf-8"))
ps = [p for p in d["poems"] if L.get(p["text_sha256"]) not in (None, "?", "ocr")]
a, b = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (0, len(ps))
an = EnhancedTajikPoemAnalyzer(enable_corpus=False); out = []
for p in ps[a:b]:
    f = extract_features(json.loads(json.dumps(asdict(an.analyze_poem(p["text"])), default=str)))
    quelle = R[p["text_sha256"]][1]
    out.append({"id": p["id"], "frei": L[p["text_sha256"]] == "frei", "auto": f["meter_status"],
                "quelle": quelle, "runde": RUNDE.get(p["text_sha256"]),
                "test": held_out(p["text_sha256"]) or (quelle != "human" and p["text_sha256"] in gold7)})
Path(sys.argv[1]).write_text(json.dumps(out))
if PERSISCH:
    import subprocess
    sys.exit(subprocess.call([sys.executable, str(W / "scripts/pruefung/persisch_gegenpruefung.py")]))
