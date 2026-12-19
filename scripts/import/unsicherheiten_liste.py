"""Liste der unsicheren Textstellen, erzeugt aus dem Feld "unsicherheiten" der Gedichte im lokalen Korpus.

Aufruf:
  unsicherheiten_liste.py            schreibt data/import/unsicherheiten.tsv (Band, Gedicht-ID, Zeile, Wort, Art, kein
                                     Verstext) und data/import/besserer_scan_gesucht.tsv (je Band, dringendster zuerst)
  unsicherheiten_liste.py --gegen ORDNER [--werk QUELLE]
                                     hält die offenen Stellen des Werks gegen einen neuen Scan (gedichte/ORDNER.jsonl
                                     der Basis WAZAN_OCR_BASIS); Ergebnis nur lokal in tajik_corpus/corpus/
                                     gegenpruefung_ORDNER.tsv. Ändert nichts am Korpus."""
import csv
import difflib
import json
import os
import re
import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(W / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from wazan import unsicherheiten as U  # noqa: E402

IMPORT = W / "data" / "import"
KORPUS = W / "tajik_corpus" / "corpus"
FELDER = ("zeile", "wort", "art", "notiz", "herkunft", "status", "datum", "geprueft")


def aehnlich(a, b):
    a, b = (re.sub(r"\W", "", x.lower()) for x in (a, b))
    m = difflib.SequenceMatcher(None, a, b, autojunk=False)
    return m.ratio() if m.real_quick_ratio() >= .7 and m.quick_ratio() >= .7 else 0


def schreiben(pfad, kopf, zeilen):
    with open(pfad, "w", encoding="utf-8", newline="") as f:
        s = csv.writer(f, delimiter="\t", lineterminator="\n")
        s.writerow(kopf)
        s.writerows(zeilen)


def baende(gedichte, guete, werke):
    """Rows of besserer_scan_gesucht.tsv: most open places per 1,000 words first."""
    woerter = {}
    for p in gedichte:
        o = (p.get("contributor") or {}).get("source_filename")
        woerter[o] = woerter.get(o, 0) + len(U.WORT.findall(p["text"]))
    z = []
    for o, b in U.je_band(gedichte).items():
        w = next(p["work_id"] for p in gedichte if (p.get("contributor") or {}).get("source_filename") == o)
        g = guete.get(o, {})
        z.append([o, werke.get(w, {}).get("title", ""), werke.get(w, {}).get("publication_year") or "", b["stellen"], b["gedichte"],
                  round(1000 * b["stellen"] / max(1, woerter[o]), 1), *[b["arten"].get(a, 0) for a in U.BEFUND],
                  g.get("dpi", ""), g.get("quelle", ""), "bei besserem Scan gegenprüfen"])
    return sorted(z, key=lambda x: (-x[5], -x[3], x[0]))


def melden(ordner, quelle=None):
    """Checks the open places of the same work against the new scan; returns (places, found)."""
    import basis
    neu = [json.loads(x) for x in open(basis.OUT / "gedichte" / f"{ordner}.jsonl", encoding="utf-8")]
    zeilen = [z for p in neu for z in p["lines"] if z.strip()]
    c = json.load(open(KORPUS / "corpus.json", encoding="utf-8"))
    if not quelle:
        from werke import werk
        titel = re.sub(r"\W", "", werk(ordner)[0].lower())
        ids = {w for w, x in c["works"].items() if re.sub(r"\W", "", x.get("title", "").lower()) == titel}
        ps = [p for p in c["poems"] if p["work_id"] in ids]
    else:
        ps = [p for p in c["poems"] if p["contributor"].get("source_filename") == quelle]
    ps = [p for p in ps if U.offen(p) and p["contributor"].get("source_filename") != ordner]
    if not ps:
        return 0, 0
    r = U.gegenpruefen(ps, zeilen, aehnlich)
    schreiben(KORPUS / f"gegenpruefung_{ordner}.tsv", ["gedicht", "zeile", "wort", "art", "bei_uns", "neuer_scan"],
              [[i, e["zeile"], e["wort"], e["notiz"] or e["art"], t, n or ""] for i, e, t, n in r])
    return len(r), sum(n is not None for *_, n in r)


def main():
    if "--gegen" in sys.argv:
        a = sys.argv
        n, g = melden(a[a.index("--gegen") + 1], a[a.index("--werk") + 1] if "--werk" in a else None)
        print(f"{n} offene Stellen, {g} im neuen Scan gefunden")
        return
    c = json.load(open(KORPUS / "corpus.json", encoding="utf-8"))
    q = IMPORT / "scanguete.tsv"
    guete = {r["band"]: r for r in csv.DictReader(open(q, encoding="utf-8"), delimiter="\t")} if q.exists() else {}
    schreiben(IMPORT / "unsicherheiten.tsv", ["band", "gedicht", *FELDER],
              sorted([(p["contributor"].get("source_filename"), p["id"], *("" if v is None else v for v in (*(e[k] for k in FELDER[:4]), e["herkunft"]["art"], *(e[k] for k in FELDER[5:]))))
                      for p in c["poems"] for e in p.get(U.FELD) or []], key=lambda x: tuple(map(str, x))))
    z = baende(c["poems"], guete, c["works"])
    schreiben(IMPORT / "besserer_scan_gesucht.tsv", ["band", "titel", "jahr", "stellen", "gedichte", "je_1000_woerter", *U.BEFUND,
                                                     "dpi", "quelle", "vermerk"], z)
    print(len(z), "Bände mit offenen Stellen,", sum(x[3] for x in z), "Stellen")


if __name__ == "__main__":
    os.chdir(W)
    main()
