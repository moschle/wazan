#!/usr/bin/env python3
"""Fasst einen schon importierten Sammelband zu EINEM Werk zusammen (werke.py) und schließt die Verfasser seiner
Gedichte an vorhandene Dichter an. Für Korpora, die importiert wurden, als jeder Dichter einer Anthologie noch ein
eigenes Werk bekam. Mehrfach ausführbar; ohne --ausfuehren wird nur gezählt.

Aufruf: WAZAN_OCR_BASIS=<basis> sammelbaende_ordnen.py ORDNER... [--ausfuehren]"""
import csv
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import basis  # noqa: E402
from importieren import ALLE  # noqa: E402
from werke import werk  # noqa: E402

sys.path.insert(0, str(basis.ROOT / "src"))
logging.disable(logging.WARNING)
from wazan.corpus_core import Corpus  # noqa: E402


def namen():
    nf = basis.eingabe("namuna_namen.tsv")
    if not nf.exists():
        return {}
    return {r["roh"]: r["name"] for r in csv.DictReader(open(nf, encoding="utf-8"), delimiter="\t")}


def ordnen(c, v, nm):
    """Gibt (Gedichte umgehängt, Werke entfernt, Dichter umbenannt) zurück."""
    wt, wa, wkw = werk(v)
    ziel = c.upsert_work(c.find_author_by_name(wa) or c.upsert_author(wa), wt, **wkw)
    alt_titel, jahr = ALLE[v][0], ALLE[v][1]
    alt = {wid for wid, w in c.data["works"].items()
           if wid != ziel and w["title"] == alt_titel and w.get("publication_year") == jahr}
    gedichte = dichter = 0
    for p in c.data["poems"]:
        geaendert = False
        if p["work_id"] in alt:
            p["work_id"], geaendert = ziel, True
        for a in p.get("attestations", []):
            if a["work_id"] in alt:
                a["work_id"], geaendert = ziel, True
        if (p.get("contributor") or {}).get("source_filename") != v:
            gedichte += geaendert
            continue
        name = c.data["authors"].get(p["author_id"], {}).get("name")
        neu = c.find_author_by_name(nm.get(name, name)) if name else None
        if not neu and name in nm:
            neu = c.upsert_author(nm[name])
        if neu and neu != p["author_id"]:
            p["author_id"], dichter, geaendert = neu, dichter + 1, True
        gedichte += geaendert
    for wid in alt:
        del c.data["works"][wid]
    return gedichte, len(alt), dichter


def verwaiste_dichter(c):
    benutzt = {p["author_id"] for p in c.data["poems"]} | {w["author_id"] for w in c.data["works"].values()}
    weg = [aid for aid in c.data["authors"] if aid not in benutzt]
    for aid in weg:
        del c.data["authors"][aid]
    return len(weg)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    c = Corpus(basis.ROOT / "tajik_corpus")
    nm = namen()
    vorher = len(c.data["works"])
    for v in args:
        print(v, "Gedichte umgehängt %d, Werke zusammengefasst %d, Verfasser angeschlossen %d" % ordnen(c, v, nm))
    print("verwaiste Dichter entfernt", verwaiste_dichter(c))
    print("Werke", vorher, "->", len(c.data["works"]), "Gedichte", len(c.data["poems"]))
    if "--ausfuehren" in sys.argv:
        c.save()
        print("gespeichert")


if __name__ == "__main__":
    main()
