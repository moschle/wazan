"""Traegt Ergaenzungen fehlender Scanseiten (hand/<ordner>.json: "ergaenzt") in ein schon importiertes Korpus nach,
ohne den Band neu zu importieren. Vorher trennen.py fuer den Band laufen lassen.

- "fortsetzung": das angerissene Gedicht des Bandes bekommt den vollstaendigen Text (neu analysiert) und den Vermerk.
- "gedicht": steht der Text schon als Gedicht desselben Autors im Korpus (Nachdruck in einem anderen Band), wird der
  Band dort als Beleg mit Vermerk eingetragen; die Reihenfolge der Drucke ergibt sich aus den Jahren. Sonst kommt
  das Gedicht neu ins Korpus, mit Vermerk "ergaenzt".
Aufruf: WAZAN_OCR_BASIS=<basis> python3 luecken_nachtragen.py ORDNER... [--ausfuehren]   (ohne: nur anzeigen)"""
import json, logging, sys
from dataclasses import asdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import basis
from importieren import ALLE, autor
from trennen import norm
sys.path.insert(0, str(basis.ROOT / "src"))
logging.disable(logging.WARNING)
from wazan.analyzer import EnhancedTajikPoemAnalyzer
from wazan.abgleich import beleg_vergleichen, dichternamen  # noqa: E402
from wazan.corpus_core import Corpus

args = [a for a in sys.argv[1:] if not a.startswith("--")]
ausfuehren = "--ausfuehren" in sys.argv
c = Corpus(basis.ROOT / "tajik_corpus")
an = EnhancedTajikPoemAnalyzer(enable_corpus=False)


def analyse(text):
    try:
        return json.loads(json.dumps(asdict(an.analyze_poem(text)), default=str))
    except Exception as ex:
        return {"error": str(ex)[:200]}


def kopf(lines, n=2):
    return norm(" ".join([x for x in lines if x][:n]))[:40]


for V in args:
    title, year, city, pub, run = ALLE[V]
    aid = c.upsert_author(autor(V)[0])
    wid = c.upsert_work(aid, title, source_type="printed", publication_year=year, city=city, publisher=pub,
                        notes=f"eigenstaendiger Band; Auflage {run}; OCR tgk")
    for pm in map(json.loads, open(basis.OUT / "gedichte" / f"{V}.jsonl", encoding="utf-8")):
        e = pm.get("ergaenzt")
        if not e:
            continue
        text = "\n".join(pm["lines"]).strip()
        if e.get("art") == "fortsetzung":
            rec = next((p for p in c.data["poems"] if (p.get("contributor") or {}).get("source_filename") == V
                        and (p.get("contributor") or {}).get("page") == pm["page"]
                        and norm(p["text"])[:200].find(kopf(pm["lines"])[:30]) >= 0), None)
            if rec is None:
                print(f"{V} S. {pm['page']}: angerissenes Gedicht nicht im Korpus"); continue
            if rec.get("ergaenzt") == e and rec["text"] == text:
                print(f"{V} S. {pm['page']}: {rec['id']} schon ergänzt"); continue
            print(f"{V} S. {pm['page']}: {rec['id']} Text ergänzen ({len(rec['text'].splitlines())} -> {len(pm['lines'])} Zeilen)")
            if ausfuehren:
                rec["text"], rec["ergaenzt"], rec["analysis"] = text, e, analyse(text)
            continue
        k = kopf(pm["lines"])
        da = next((p for p in c.data["poems"] if p.get("author_id") == aid and kopf(p["text"].split("\n")) == k), None)
        if da is not None:
            if any(a.get("work_id") == wid for a in da.get("attestations", [])) or da.get("work_id") == wid:
                print(f"{V} S. {pm['page']}: schon belegt bei {da['id']}"); continue
            print(f"{V} S. {pm['page']}: Beleg bei {da['id']} ({da.get('title')})")
            if ausfuehren:
                da.setdefault("attestations", []).append({"work_id": wid, "title_as_given": pm["title"] or pm["lines"][0][:50],
                                                          "page": pm["page"], "match": "ergaenzt", "ergaenzt": e})
                beleg_vergleichen(da, da["attestations"][-1], text, dichternamen(c.data, da))
            continue
        if any((p.get("contributor") or {}).get("source_filename") == V and p.get("ergaenzt") and kopf(p["text"].split("\n")) == k
               for p in c.data["poems"]):
            print(f"{V} S. {pm['page']}: schon nachgetragen"); continue
        print(f"{V} S. {pm['page']}: neu „{pm['title'] or pm['lines'][0][:40]}“")
        if ausfuehren:
            pid = c.add_poem(title=pm["title"] or pm["lines"][0][:50], text=text, author=autor(V)[0],
                             author_kw={"name_variants": autor(V)[1]}, work_title=title,
                             work_kw={"source_type": "printed", "publication_year": year, "city": city, "publisher": pub,
                                      "notes": f"eigenstaendiger Band; Auflage {run}; OCR tgk"},
                             analysis=analyse(text),
                             contributor={"anonymous": True, "source_filename": V, "batch_id": f"ocr_{V}", "page": pm["page"],
                                          "datierung": None})
            next(p for p in c.data["poems"] if p["id"] == pid)["ergaenzt"] = e
if ausfuehren:
    c.save()
print("Korpus", len(c.data["poems"]), "(gespeichert)" if ausfuehren else "(nur angezeigt)")
