#!/usr/bin/env python3
"""Nimmt einen importierten Band wieder aus dem Korpus: seine Gedichte, seine Belege bei Gedichten anderer Bände und
sein Werk, wenn sonst nichts mehr darin steht. Hängen Belege anderer Bände an einem seiner Gedichte, bricht das
Skript ab, denn diese Nachdrucke hätten dann keinen Erstdruck mehr. Mit --umhaengen bleiben diese Gedichte und
gehören dann zum frühesten der anderen Werke; der Text stammt weiter aus dem entfernten Band (Feld text_aus).
Ohne --ausfuehren wird nur gezählt.

Aufruf: WAZAN_OCR_BASIS=<basis> band_entfernen.py ORDNER... [--umhaengen] [--ausfuehren]"""
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import basis  # noqa: E402

sys.path.insert(0, str(basis.ROOT / "src"))
logging.disable(logging.WARNING)
from wazan.corpus_core import Corpus  # noqa: E402


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    c = Corpus(basis.ROOT / "tajik_corpus")
    weg = [p for p in c.data["poems"] if (p.get("contributor") or {}).get("source_filename") in args]
    werke = {p["work_id"] for p in weg}
    fremd = [(p["id"], a["work_id"]) for p in weg for a in p.get("attestations", []) if a["work_id"] not in werke]
    if fremd and "--umhaengen" in sys.argv:
        ordner = {p["work_id"]: p["contributor"]["source_filename"] for p in c.data["poems"]
                  if (p.get("contributor") or {}).get("source_filename")}
        for p in (p for p in weg if any(a["work_id"] not in werke for a in p.get("attestations", []))):
            beleg = min((a for a in p["attestations"] if a["work_id"] not in werke),
                        key=lambda a: c.data["works"][a["work_id"]].get("publication_year") or 9999)
            cb = p["contributor"]
            p["text_aus"] = {"ordner": cb["source_filename"], "seite": cb.get("page")}
            p["work_id"] = beleg["work_id"]
            cb["source_filename"] = ordner.get(beleg["work_id"], cb["source_filename"])
            cb["page"] = beleg.get("page")
            cb["batch_id"] = f"ocr_{cb['source_filename']}"
        print("umgehängt", sum("text_aus" in p for p in weg))
        weg = [p for p in weg if "text_aus" not in p]
        fremd = []
    if fremd:
        sys.exit(f"Abbruch: {len(fremd)} Belege anderer Werke hängen an diesen Gedichten, z. B. {fremd[:3]}")
    ids = {p["id"] for p in weg}
    c.data["poems"] = [p for p in c.data["poems"] if p["id"] not in ids]
    belege = 0
    for p in c.data["poems"]:
        vorher = len(p.get("attestations", []))
        p["attestations"] = [a for a in p.get("attestations", []) if a["work_id"] not in werke]
        belege += vorher - len(p["attestations"])
    benutzt = {p["work_id"] for p in c.data["poems"]} | {a["work_id"] for p in c.data["poems"]
                                                         for a in p.get("attestations", [])}
    leer = [w for w in werke if w not in benutzt]
    for w in leer:
        del c.data["works"][w]
    dichter = {p["author_id"] for p in c.data["poems"]} | {w["author_id"] for w in c.data["works"].values()}
    verwaist = [a for a in c.data["authors"] if a not in dichter]
    for a in verwaist:
        del c.data["authors"][a]
    print(f"Gedichte entfernt {len(ids)}, Belege entfernt {belege}, Werke entfernt {len(leer)}, "
          f"Dichter entfernt {len(verwaist)}; Korpus {len(c.data['poems'])} Gedichte, {len(c.data['works'])} Werke")
    if "--ausfuehren" in sys.argv:
        c.save()
        print("gespeichert")


if __name__ == "__main__":
    main()
