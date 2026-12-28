#!/usr/bin/env python3
"""Schreibt die gemeinfreien Gedichte als öffentliche Volltexte nach data/gemeinfrei/<ordner>.jsonl.

Quelle ist das geprüfte lokale Korpus, nicht mehr die rohe Trennung der Bände: Nur Gedichte, die im Korpus stehen und
deren Feld "rechte" den Status "gemeinfrei" trägt (Tod vor 1976 belegt; Tadschikistan schützt 50 Jahre).
Jedes Gedicht steht einmal, in der Datei des Bandes, aus dem sein Text stammt; weitere Drucke nennt "belege".

Aufruf: gemeinfrei_export.py"""
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(W / "src"))
ZIEL = W / "data" / "gemeinfrei"


def zeilen(corpus):
    """{folder: [record]} for the poems in the public domain."""
    werke, autoren = corpus["works"], corpus["authors"]
    name = lambda w: f"{werke[w]['title']} ({werke[w].get('publication_year')})"
    aus = defaultdict(list)
    for p in corpus["poems"]:
        if (p.get("rechte") or {}).get("status") != "gemeinfrei":
            continue
        a = autoren[p["author_id"]]
        aus[p["contributor"]["source_filename"]].append({
            "id": p["id"], "band": name(p["work_id"]), "seite": p["contributor"].get("page"), "titel": p.get("title"),
            "verfasser": (a.get("name_variants") or [a["name"]])[0], "rechte": p["rechte"],
            "belege": [{"band": name(b["work_id"]), "seite": b.get("page")}
                       for b in p.get("attestations") or [] if b["work_id"] != p["work_id"]],
            **({"beitext": p["beitext"]} if p.get("beitext") else {}),
            "text": p["text"], "sha256": hashlib.sha256(p["text"].encode("utf-8")).hexdigest()})
    for v in aus.values():
        v.sort(key=lambda z: (z["seite"] or 0, int(z["id"][1:])))
    return aus


def main():
    from wazan.corpus_core import Corpus, oeffentlich
    for ordner, zz in zeilen(oeffentlich(Corpus(W / "tajik_corpus").data)).items():
        (ZIEL / f"{ordner}.jsonl").write_text("".join(json.dumps(z, ensure_ascii=False) + "\n" for z in zz), encoding="utf-8")
        print(ordner, len(zz))


if __name__ == "__main__":
    main()
