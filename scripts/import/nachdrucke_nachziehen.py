"""Zieht Nachdrucke nach, die wegen der Importreihenfolge als eigene Gedichte im Korpus stehen.

band_importieren.py ordnet nur die Gedichte des gerade importierten Bandes ihrem Erstdruck zu. Wird ein
frueherer Band erst nach einem spaeteren importiert, stehen dessen Nachdrucke im spaeteren Band schon als
neue Gedichte im Korpus. Dieses Skript sucht solche Faelle (dubletten.json: Nachdruck -> Erstdruck, beide im
Korpus als Gedicht), traegt den Nachdruck als Beleg beim Erstdruck ein und entfernt den doppelten Eintrag.
Aufruf: WAZAN_OCR_BASIS=<basis> python3 nachdrucke_nachziehen.py [--ausfuehren]   (ohne: nur anzeigen)"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import basis
from importieren import ALLE, autor
from trennen import norm
sys.path.insert(0, str(basis.ROOT / "src"))
from wazan.abgleich import beleg_vergleichen, dichternamen
from wazan.corpus_core import Corpus

G = basis.OUT / "gedichte"
erst = json.load(open(basis.OUT / "dubletten.json"))
_fs = basis.eingabe("fassungen.json")
fassungen = json.load(open(_fs, encoding="utf-8")) if _fs.exists() else {}
c = Corpus(basis.ROOT / "tajik_corpus")
cache = {}

def gedicht(k):
    v = k.split("#")[0]
    if v not in cache:
        f = G / f"{v}.jsonl"
        cache[v] = {f"{v}#{p['nr']}": p for p in map(json.loads, open(f, encoding="utf-8"))} if f.exists() else {}
    return cache[v].get(k)

def im_korpus(k):
    pm = gedicht(k)
    if pm is None:
        return None
    kopf = norm(" ".join(pm["lines"][:2]))[:30]
    for p in c.data["poems"]:
        cb = p.get("contributor") or {}
        if cb.get("source_filename") == k.split("#")[0] and cb.get("page") == pm["page"] and norm(p["text"])[:200].find(kopf) >= 0:
            return p
    return None

faelle = []
for k, v in erst.items():
    if k == v:
        continue
    a, b = im_korpus(k), im_korpus(v)
    if a is not None and b is not None and a["id"] != b["id"]:
        faelle.append((k, v, a, b))
for k, v, a, b in faelle:
    print(f"{a['id']} {a['title'][:35]!r} ({k}) -> Beleg bei {b['id']} ({v})")
print(len(faelle), "Nachdrucke stehen doppelt im Korpus")
if "--ausfuehren" in sys.argv and faelle:
    weg = set()
    for k, v, a, b in faelle:
        ordner = k.split("#")[0]
        titel, jahr, ort, verlag, auflage = ALLE[ordner]
        wid = c.upsert_work(c.upsert_author(autor(ordner)[0]), titel, source_type="printed", publication_year=jahr,
                            city=ort, publisher=verlag, notes=f"eigenstaendiger Band; Auflage {auflage}; OCR tgk")
        b["attestations"].append({"work_id": wid, "title_as_given": a["title"], "page": a["contributor"]["page"],
                                  "match": "fassung_hand" if k in fassungen else "fuzzy_incipit"})
        beleg_vergleichen(b, b["attestations"][-1], a["text"], dichternamen(c.data, b))
        b["attestations"] += [x for x in a.get("attestations", []) if x.get("work_id") != wid]
        weg.add(a["id"])
    c.data["poems"] = [p for p in c.data["poems"] if p["id"] not in weg]
    c.save()
    print("entfernt", len(weg), "Korpus", len(c.data["poems"]))
