#!/usr/bin/env python3
"""Ersetzt die Texte eines schon importierten Bandes durch die berichtigte Fassung aus gedichte/<ordner>.jsonl
(etwa nach nachkorrektur.py) und rechnet ihre Analyse neu. Gedicht-Nummern, Belege und Verweise bleiben, Hash,
Incipit, Analyse und Merkmale werden neu gesetzt. Ohne --ausfuehren wird nur verglichen.

Aufruf: WAZAN_OCR_BASIS=<basis> texte_erneuern.py ORDNER... [--ausfuehren]"""
import json
import logging
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import basis  # noqa: E402

sys.path.insert(0, str(basis.ROOT / "src"))
logging.disable(logging.WARNING)
from wazan.analyzer import EnhancedTajikPoemAnalyzer  # noqa: E402
from wazan.corpus_core import (Corpus, apply_reading_check, berichtigen, extract_features, regelstand,  # noqa: E402
                               software_version, text_hash, vermerk)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    c = Corpus(basis.ROOT / "tajik_corpus")
    erst = json.load(open(basis.OUT / "dubletten.json", encoding="utf-8"))
    an = EnhancedTajikPoemAnalyzer(enable_corpus=False)
    for v in args:
        neu = [pm for pm in (json.loads(l) for l in open(basis.OUT / "gedichte" / f"{v}.jsonl", encoding="utf-8"))
               if not pm.get("uebersetzung") and erst.get(f"{v}#{pm['nr']}", f"{v}#{pm['nr']}") == f"{v}#{pm['nr']}"]
        alt = [p for p in c.data["poems"] if (p.get("contributor") or {}).get("source_filename") == v]
        if len(neu) != len(alt) or any(p["contributor"].get("page") != pm["page"] for p, pm in zip(alt, neu)):
            sys.exit(f"{v}: {len(alt)} Gedichte im Korpus, {len(neu)} in der Datei, oder Seiten weichen ab")
        n = 0
        for p, pm in zip(alt, neu):
            roh = "\n".join(pm["lines"]).strip()
            h = text_hash(roh)
            if h == p["text_sha256"]:
                continue
            n += 1
            if "--ausfuehren" not in sys.argv:
                continue
            text, typo = berichtigen(roh)
            try:
                analysis = json.loads(json.dumps(asdict(an.analyze_poem(text)), default=str))
            except Exception as ex:
                analysis = {"error": str(ex)[:200]}
            p.update({"text": text, "text_sha256": h, "incipit": c._incipit(text), "analysis": analysis,
                      "features": extract_features(analysis), "analysed_with": software_version(),
                      "analysed_rules": regelstand()["hash"]})
            p.pop("typografie", None)
            vermerk(p, typo)
            if pm.get("nachkorrektur"):
                p["nachkorrektur"] = pm["nachkorrektur"]
            c._update_vocabulary(text)
        print(f"{v}: {n} von {len(alt)} Texten geändert")
    if "--ausfuehren" in sys.argv:
        apply_reading_check(c.data)   # Lesungen gehen nach Hash; neue Merkmale brauchen die Quelle der Einstufung
        c.save()
        print("gespeichert")


if __name__ == "__main__":
    main()
