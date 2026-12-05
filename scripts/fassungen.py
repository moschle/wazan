"""fassungen.py -- Gedichte, die in zwei Werken in veränderter Gestalt stehen, als Fassungen
verknüpfen. Es bleiben zwei eigene Gedichte; jedes bekommt im Feld "fassungen" einen Verweis
auf das andere mit der Art der Beziehung und dem Anteil übereinstimmender Wörter.

Die Zuordnung ist eine ausdrückliche Liste (FASSUNGEN), keine automatische Ähnlichkeitssuche:
ob zwei Texte Fassungen desselben Gedichts sind, entscheidet die Lektüre (Moritz Schlenstedt,
05.12.2026). Die Wortübereinstimmung wird nur dokumentiert.

Beziehungen:  ueberarbeitung | starke_ueberarbeitung | neufassung
Aufruf:       python scripts/fassungen.py [--dry-run]
"""
import difflib, json, sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
KORPUS = WURZEL / "tajik_corpus" / "corpus" / "corpus.json"

# (Werk A, Werk B, Titel, Beziehung)
FASSUNGEN = [
    ("Tūfonhoi sokit", "Бо аноре ҳамхун", "ОХИРИН СЕБ", "ueberarbeitung"),
    ("Tūfonhoi sokit", "Бо аноре ҳамхун", "ФИРОР", "ueberarbeitung"),
    ("Tūfonhoi sokit", "Бо аноре ҳамхун", "БАРОИ ФАРДОҲО", "ueberarbeitung"),
    ("Tūfonhoi sokit", "Бо аноре ҳамхун", "ҒУРУБ", "ueberarbeitung"),
    ("Tūfonhoi sokit", "Бо аноре ҳамхун", "ДАР СОЯИ ШАБҲОИ МУҲОҶИР", "starke_ueberarbeitung"),
    ("Tūfonhoi sokit", "Бо аноре ҳамхун", "ПАДАР", "neufassung"),
    # ШЕЪР: gleicher Titel, anderes Gedicht (8 % Wortübereinstimmung) -- bewusst nicht verknüpft
]


def main(dry=False):
    c = json.loads(KORPUS.read_text(encoding="utf-8"))
    W = c["works"]
    def finde(werk, titel):
        t = [p for p in c["poems"] if W[p["work_id"]]["title"] == werk
             and p["title"].strip().upper() == titel]
        if len(t) != 1:
            sys.exit(f"{werk} / {titel}: {len(t)} Treffer statt 1")
        return t[0]
    for p in c["poems"]:
        p.pop("fassungen", None)
    for wa, wb, titel, art in FASSUNGEN:
        a, b = finde(wa, titel), finde(wb, titel)
        r = round(difflib.SequenceMatcher(None, a["text"].split(), b["text"].split()).ratio(), 2)
        a.setdefault("fassungen", []).append({"poem_id": b["id"], "werk": wb, "beziehung": art, "wortuebereinstimmung": r})
        b.setdefault("fassungen", []).append({"poem_id": a["id"], "werk": wa, "beziehung": art, "wortuebereinstimmung": r})
        print(f"{titel:28} {art:22} {r:.0%}")
    if not dry:
        KORPUS.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
        print("gespeichert")

if __name__ == "__main__":
    main("--dry-run" in sys.argv)
