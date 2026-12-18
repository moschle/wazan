"""Trägt die Bereinigung von bereinigen.py auch bei Gedichten nach, die schon im Korpus stehen.

--einzeiler ORDNER ...    entfernt Gedichte aus diesen Ordnern, die weniger als zwei Zeilen haben (Zwischentitel,
                          Ländernamen unter Gedichten); nur Gedichte ohne weitere Belege.
--wortluecken ORDNER ...  fügt zerrissene Wörter zusammen (Regel wie bereinigen.py --wortluecken), rechnet die
                          geänderten Gedichte neu und vermerkt die Änderung im Feld "textkorrektur".
Ohne --ausfuehren wird nur gezählt. Vorher das Korpus sichern (und die Sperrdatei IMPORT.lock nehmen).
Aufruf: python3 korpus_bereinigen.py [--einzeiler ORDNER ...] [--wortluecken ORDNER ...] [--ausfuehren]"""
import json, logging, sys
from dataclasses import asdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import basis
sys.path.insert(0, str(basis.ROOT / "src"))
logging.disable(logging.WARNING)
from bereinigen import luecken_schliessen, wortschatz
from wazan.corpus_core import Corpus, extract_features, regelstand, software_version


def liste(schalter):
    if schalter not in sys.argv:
        return []
    rest = sys.argv[sys.argv.index(schalter) + 1:]
    return [a for a in rest[:next((i for i, a in enumerate(rest) if a.startswith("--")), len(rest))]]


einzeiler, luecken, los = liste("--einzeiler"), liste("--wortluecken"), "--ausfuehren" in sys.argv
c = Corpus(basis.ROOT / "tajik_corpus")
quelle = lambda p: (p.get("contributor") or {}).get("source_filename")

weg = [p for p in c.data["poems"] if quelle(p) in einzeiler and len(p.get("attestations") or []) <= 1
       and sum(len(z.strip()) >= 3 for z in p["text"].split("\n")) < 2]
print("Einzeiler:", len(weg), [p["id"] for p in weg])

geaendert = []
if luecken:
    voc = wortschatz(set(luecken))
    for p in c.data["poems"]:
        if quelle(p) not in luecken:
            continue
        zeilen, paare = [], []
        for z in p["text"].split("\n"):
            z, pa = luecken_schliessen(z, voc)
            zeilen.append(z); paare += pa
        if paare:
            geaendert.append((p, "\n".join(zeilen), paare))
    print("Wortlücken:", sum(len(x[2]) for x in geaendert), "in", len(geaendert), "Gedichten")

if los:
    ids = {p["id"] for p in weg}
    c.data["poems"] = [p for p in c.data["poems"] if p["id"] not in ids]
    if geaendert:
        from wazan.analyzer import EnhancedTajikPoemAnalyzer
        an = EnhancedTajikPoemAnalyzer(enable_corpus=False)
        vorher = {}
        for p, text, paare in geaendert:
            vorher[p["id"]] = (p.get("features") or {}).get("classification")
            analysis = json.loads(json.dumps(asdict(an.analyze_poem(text)), default=str))
            p.update(text=text, analysis=analysis, features=extract_features(analysis),
                     analysed_with=software_version(), analysed_rules=regelstand()["hash"])
            p.setdefault("textkorrektur", []).append({"art": "Wortlücken der PDF-Textschicht geschlossen",
                                                      "paare": paare})
        wechsel = sum(vorher[p["id"]] != (p.get("features") or {}).get("classification") for p, _, _ in geaendert)
        print("Einstufung geändert:", wechsel)
    c.save()
    print("gespeichert, Korpus", len(c.data["poems"]))
