"""fassungen.py -- Gedichte, die in zwei Werken in veränderter Gestalt stehen, als Fassungen
verknüpfen. Es bleiben zwei eigene Gedichte; jedes bekommt im Feld "fassungen" einen Verweis
auf das andere mit der Art der Beziehung und dem Anteil übereinstimmender Wörter.

Welche Texte Fassungen desselben Gedichts sind, entscheidet die Konkordanz von Hand
(„Stille Stürme“, Anhang B), keine automatische Ähnlichkeitssuche.

Beziehungen:  ueberarbeitung | starke_ueberarbeitung | neufassung
Aufruf:       python scripts/werkstatt/fassungen.py [--dry-run]
"""
import difflib, json, re, sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent.parent
KORPUS = WURZEL / "tajik_corpus" / "corpus" / "corpus.json"

# Nach der Konkordanz in „Stille Stürme“, Anhang B (data/validierung/dilorom_handzaehlung.json):
# verknüpft werden aufeinanderfolgende Textzeugen T -> E -> B (IDs DTnn, DEnn, DBnn).
# Art der Beziehung: ausdrücklich entschieden (ENTSCHIEDEN) oder nach Wortübereinstimmung:
#   >= 60 % ueberarbeitung, 35-60 % starke_ueberarbeitung, < 35 % neufassung
# Nach Schwelle eingestufte Paare sind vorläufig ("entschieden": false), bis sie gelesen sind.
ENTSCHIEDEN = {("DT09", "DB29"): "starke_ueberarbeitung", ("DT32", "DB10"): "neufassung"}


def woerter(text):
    """Wörter für den Vergleich: Kleinschreibung, ohne Satzzeichen, Schreibvarianten
    angeglichen (ҷ/ч, ҳ/х, ӯ/у, ӣ/и, ғ/г, қ/к), damit nur Textänderungen zählen."""
    t = text.lower().translate(str.maketrans("ҷҳӯӣғқё", "чхуигке"))
    return re.findall(r"\w+", t)


def art(r):
    return "ueberarbeitung" if r >= 0.6 else "starke_ueberarbeitung" if r >= 0.35 else "neufassung"


def main(dry=False):
    c = json.loads(KORPUS.read_text(encoding="utf-8"))
    W = c["works"]
    for p in c["poems"]:
        p.pop("fassungen", None)
    k = json.loads((WURZEL / "data/validierung/dilorom_handzaehlung.json").read_text(encoding="utf-8"))["konkordanz"]
    paare = []
    for t, e, b in k["wandernd_T_E_B"]:
        paare.append((f"DT{t:02d}", f"DE{e:02d}"))
        if b:
            paare.append((f"DE{e:02d}", f"DB{b:02d}"))
            paare.append((f"DT{t:02d}", f"DB{b:02d}"))
    paare += [(f"DE{e:02d}", f"DB{b:02d}") for e, b in k["neu_E_B"]]
    P = {p["id"]: p for p in c["poems"]}
    for ia, ib in paare:
        a, b = P[ia], P[ib]
        r = round(difflib.SequenceMatcher(None, woerter(a["text"]), woerter(b["text"])).ratio(), 2)
        x = ENTSCHIEDEN.get((ia, ib)) or art(r)
        e = (ia, ib) in ENTSCHIEDEN
        a.setdefault("fassungen", []).append({"poem_id": ib, "werk": W[b["work_id"]]["title"], "beziehung": x, "entschieden": e, "wortuebereinstimmung": r})
        b.setdefault("fassungen", []).append({"poem_id": ia, "werk": W[a["work_id"]]["title"], "beziehung": x, "entschieden": e, "wortuebereinstimmung": r})
        print(f"{ia}-{ib} {a['title'][:26]:28} {x:22} {r:.0%}")
    if not dry:
        KORPUS.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
        print("gespeichert")

if __name__ == "__main__":
    main("--dry-run" in sys.argv)
