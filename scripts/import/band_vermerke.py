"""Writes the note of every volume: genre after the imprint, parts that are not poems of the author, comparison
with the printed table of contents, and how the pieces were checked.

Aufruf: band_vermerke.py [--ausfuehren]
Quellen: data/import/gattung.json, data/import/verzeichnis/uebersicht.tsv (vorher verzeichnis_abgleich.py ohne Ordner
laufen lassen), data/import/abdeckung.tsv (zeilen_abdeckung.py), data/import/pruefart_2026-12-19.tsv (Gedicht-ID,
Prüfart).
Ausgabe: data/import/BAENDE.md (kein Verstext); mit --ausfuehren dazu das Feld "band" der Werke im lokalen Korpus,
das die App auf der Bandseite zeigt. Vorher das Korpus sichern und die Sperre IMPORT.lock nehmen."""
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(W / "src"))
IMPORT = W / "data" / "import"


def vermerke(corpus, gattung, uebersicht, pruefart, abdeckung=None):
    """{folder: note} for every source folder that has poems in the corpus."""
    je = defaultdict(list)
    for p in corpus["poems"]:
        je[p["contributor"]["source_filename"]].append(p)
    aus = {}
    for ordner, ps in je.items():
        g = gattung.get(ordner) or {}
        u = uebersicht.get(ordner) or {}
        ohne = bool(g.get("kein_verzeichnis"))
        aus[ordner] = {
            "gattung": g.get("gattung"), "beleg": g.get("beleg"), "beleg_seite": g.get("beleg_seite"),
            "fremdteile": g.get("fremdteile") or [], "hinweis": g.get("hinweis"),
            "verzeichnis": {"eintraege": 0, "fehlt": 0} if ohne else {
                **{k: int(u.get(k) or 0) for k in ("eintraege", "anfang", "innen", "abschnitt", "stuecke_ohne_eintrag")},
                "fehlt": int(u.get("druck") or 0) + int(u.get("fehlt") or 0)},
            "verszeilen": {k: int(a[k]) for k in ("verszeilen", "im_korpus", "fehlend")}
            if (a := (abdeckung or {}).get(ordner)) else None,
            "stuecke": len(ps), "pruefung": dict(Counter(pruefart.get(p["id"], "ohne Vermerk") for p in ps)),
            "werk": Counter(p["work_id"] for p in ps).most_common(1)[0][0]}
    return aus


def als_text(noten, werke, autoren):
    z = ["# Vermerke je Band", "",
         "Geschrieben von `scripts/import/band_vermerke.py`. Als Gedichtband gilt, was laut Impressum oder Titelei als "
         "solcher erschienen ist; fehlt dort ein Gattungswort, steht es hier offen. Prosa, Drama, Vorworte und "
         "Übersetzungen aus diesen Bänden zählen nicht mit und sind genannt. Alle Prüfungen haben Sprachmodelle oder "
         "Skripte gemacht, kein Mensch hat die Stücke einzeln gegengelesen.", ""]
    for o, n in sorted(noten.items(), key=lambda x: (autoren.get(werke[x[1]["werk"]]["author_id"], ""), x[0])):
        w = werke[n["werk"]]
        z += [f"## {autoren.get(w['author_id'], '?')}: {w.get('title')} ({w.get('publication_year') or 'o. J.'})", "",
              f"- Quelle: `{o}`"]
        s = f", S. {n['beleg_seite']}" if n.get("beleg_seite") else ""
        z.append(f"- Als Gedichtband erschienen laut Band: „{n['beleg']}“{s}" if n.get("beleg")
                 else "- Im Band steht kein Gattungswort; Einstufung nach dem Inhalt.")
        v = n["verzeichnis"]
        z.append("- Kein Inhaltsverzeichnis im Band." if not v["eintraege"] else
                 f"- Inhaltsverzeichnis: {v['eintraege']} Einträge; bei {v['anfang']} beginnt ein Stück, {v['innen']} stehen in "
                 f"einem Stück, {v['abschnitt']} sind Abteilungen, {v['fehlt']} ohne Stück im Korpus. Stücke ohne Eintrag: "
                 f"{v['stuecke_ohne_eintrag']} (titellose Gedichte, Ghaselen, Vierzeiler).")
        if v["eintraege"] and v["stuecke_ohne_eintrag"] > 3 * v["eintraege"]:
            z.append("- Im Verzeichnis hat das Skript nur wenige Einträge erkannt, oder die meisten Stücke sind titellos; "
                     "die Vollständigkeit belegt hier allein der Zeilenabgleich.")
        a = n.get("verszeilen")
        z.append(f"- Zeilenabgleich: {a['im_korpus']} von {a['verszeilen']} gedruckten Verszeilen im Korpus "
                 f"({100 * a['im_korpus'] / max(1, a['verszeilen']):.1f} %); Stellen in `abdeckung.tsv`." if a
                 else "- Zeilenabgleich: nicht möglich, keine Seitentexte zu dieser Quelle.")
        z.append(f"- Stücke im Korpus: {n['stuecke']}")
        z += [f"- Nicht im Korpus: {f['art']}, S. {f['seiten']}" for f in n["fremdteile"]]
        z += [f"- Hinweis: {n['hinweis']}"] if n.get("hinweis") else []
        z += ["- Prüfung: " + ", ".join(f"{k} {a}" for a, k in sorted(n["pruefung"].items(), key=lambda x: -x[1])), ""]
    return "\n".join(z)


def main():
    from wazan.corpus_core import Corpus, oeffentlich
    c = Corpus(W / "tajik_corpus")
    with open(IMPORT / "verzeichnis" / "uebersicht.tsv", encoding="utf-8") as f:
        ueb = {r["ordner"]: r for r in csv.DictReader(f, delimiter="\t")}
    with open(IMPORT / "pruefart_2026-12-19.tsv", encoding="utf-8") as f:
        art = {r["id"]: r["art"] for r in csv.DictReader(f, delimiter="\t")}
    with open(IMPORT / "abdeckung.tsv", encoding="utf-8") as f:
        abd = {r["band"]: r for r in csv.DictReader(f, delimiter="\t")}
    noten = vermerke(oeffentlich(c.data), json.loads((IMPORT / "gattung.json").read_text(encoding="utf-8")), ueb, art, abd)
    werke, autoren = c.data["works"], c.data["authors"]
    autoren = {k: (a.get("name") if isinstance(a, dict) else a) for k, a in
               (autoren.items() if isinstance(autoren, dict) else ((a["id"], a) for a in autoren))}
    (IMPORT / "BAENDE.md").write_text(als_text(noten, werke, autoren), encoding="utf-8")
    print("Bände", len(noten), "| ohne Gattungswort", sum(not n["beleg"] for n in noten.values()),
          "| ohne Verzeichnis", sum(not n["verzeichnis"]["eintraege"] for n in noten.values()),
          "| mit Fremdteilen", sum(bool(n["fremdteile"]) for n in noten.values()),
          "| Prüfart", dict(sum((Counter(n["pruefung"]) for n in noten.values()), Counter())))
    if "--ausfuehren" in sys.argv:
        for o, n in noten.items():
            werke[n["werk"]]["band"] = {k: v for k, v in n.items() if k != "werk"}
        c.save()


if __name__ == "__main__":
    main()
