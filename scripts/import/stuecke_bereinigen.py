"""Applies a list of checked corrections to the local corpus: pieces that are no poem (title page, imprint,
running head, editor's note) are removed, and a footnote of the volume at the end of a poem is cut off; the
shortened poem gets its new text hash and is analysed again. "zeilen_weg" cuts given line ranges (a prose
introduction, a note, a running head), also inside a poem, and only if the text still has the hash it was checked with.

Aufruf: stuecke_bereinigen.py LISTE [--ausfuehren]
LISTE: Name einer JSON-Datei in data/import/ mit {"weg": {id: Grund}, "fussnote_weg": {id: Grund},
"zeilen_weg": {id: {"art": Grund, "zeilen": [[von, bis], …], "vorher": Texthash}}} (Zeilen ab 0, beide Enden eingeschlossen).
"titel_ist_vers": {id: {"vorher": Hash}} setzt den Titel als ersten Vers vor den Text (er fehlte dort). "feinschnitt":
{id: {"vorher": Hash, "zeilen": {Art: [z, …]}, "verbinden": [[a, b], …]}} nimmt Datums- und Ortszeilen, Beischriften und
den wiederholten Titel aus dem Verstext und hebt sie im Feld "beitext" auf; "verbinden" zieht einen im Druck umbrochenen
Vers wieder zu einer Zeile zusammen.
Ohne --ausfuehren wird nur gezählt. Vorher das Korpus sichern und die Sperre IMPORT.lock nehmen."""
import json
import os
import re
import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(W / "src"))
from wazan.analyzer import EnhancedTajikPoemAnalyzer  # noqa: E402
from wazan.corpus_core import Corpus, analyse_eintragen, apply_reading_check, reading_records, text_hash  # noqa: E402

IMPORT = W / "data" / "import"


def ohne_zeilen(text, bereiche):
    """Text without the given line ranges (0-based, both ends included); blank lines at the ends go too."""
    raus = {n for a, b in bereiche for n in range(a, b + 1)}
    return "\n".join(z for n, z in enumerate(text.split("\n")) if n not in raus).strip("\n").rstrip()


def verbinde(a, b):
    """One verse out of the two printed lines; a hyphen that only marks the break goes."""
    a, b = a.rstrip(), b.strip()
    if a.endswith("-") and a[-2:-1].isalpha():
        # "чаман-чаман" keeps its hyphen, "кар-данд" does not
        doppelt = a[:-1].split()[-1].lower() == b.split()[0].strip(".,!?").lower()
        return a + b if doppelt else a[:-1] + b
    return f"{a} {b}"


def feinschnitt(text, eintrag):
    """(new text, lines taken out as [{"art", "zeile"}]) for one entry of the list."""
    zeilen = text.split("\n")
    beitext = sorted((n, art) for art, ns in eintrag.get("zeilen", {}).items() for n in ns)
    raus = {n for n, _ in beitext}
    for a, b in sorted(eintrag.get("verbinden", []), reverse=True):
        zeilen[a] = verbinde(zeilen[a], zeilen[b])
        raus.add(b)
    heraus = [{"art": art, "zeile": zeilen[n].strip()} for n, art in beitext]
    neu = "\n".join(z for n, z in enumerate(zeilen) if n not in raus)
    return re.sub(r"\n{3,}", "\n\n", neu).strip("\n").rstrip(), heraus


def kopf_angleichen(p, alt):
    """Title and incipit that were taken from a line now cut off follow the new first line."""
    neu = [z.strip() for z in p["text"].split("\n") if z.strip()]
    raus = {z.strip()[:50] for z in alt.split("\n")} - {z[:50] for z in neu}
    if (p.get("title") or "").strip() in raus:
        p["title"] = neu[0][:50]
    if (p.get("incipit") or "").strip()[:50] in raus:
        p["incipit"] = neu[0]


def main():
    treffer = [e for e in os.listdir(IMPORT) if e == sys.argv[1] and e.endswith(".json")]
    if not treffer:
        sys.exit(f"{sys.argv[1]} gibt es in data/import nicht")
    liste = json.loads((IMPORT / treffer[0]).read_text(encoding="utf-8"))
    c = Corpus(W / "tajik_corpus")
    ids = {p["id"] for p in c.data["poems"]}
    weg = [i for i in liste.get("weg", {}) if i in ids]
    kurz = [i for i in liste.get("fussnote_weg", {}) if i in ids]
    hashes = {p["id"]: p["text_sha256"] for p in c.data["poems"]}
    schnitt = {i: e for i, e in liste.get("zeilen_weg", {}).items() if hashes.get(i) == e["vorher"]}
    gelesen = [i for i in [*schnitt, *kurz, *weg] if hashes[i] in reading_records()]
    print("Zeilen ab", len(schnitt), "von", len(liste.get("zeilen_weg", {})), "| davon mit Handlesung", gelesen)
    print("weg", len(weg), "von", len(liste.get("weg", {})), "| Fußnote ab", len(kurz), "von", len(liste.get("fussnote_weg", {})))
    vers = {i for i, e in liste.get("titel_ist_vers", {}).items() if hashes.get(i) == e["vorher"]}
    fein = {i: e for i, e in liste.get("feinschnitt", {}).items() if hashes.get(i) == e["vorher"]}
    print("Titel ist Vers", len(vers), "von", len(liste.get("titel_ist_vers", {})),
          "| Feinschnitt", len(fein), "von", len(liste.get("feinschnitt", {})),
          "| davon mit Lesung", [i for i in hashes if i in {*vers, *fein} and hashes[i] in reading_records()])
    if "--ausfuehren" in sys.argv:
        an = EnhancedTajikPoemAnalyzer(enable_corpus=False)
        for p in c.data["poems"]:
            if p["id"] in kurz:
                z = p["text"].rstrip("\n").split("\n")
                # the last block after an empty line is the footnote; without one it is the last line
                z = z[:len(z) - 1 - z[::-1].index("")] if "" in z else z[:-1]
                alt, p["text"] = p["text"], "\n".join(z).rstrip()
            elif p["id"] in schnitt:
                alt, p["text"] = p["text"], ohne_zeilen(p["text"], schnitt[p["id"]]["zeilen"])
            elif p["id"] in fein or p["id"] in vers:
                if p["id"] in fein:
                    p["text"], heraus = feinschnitt(p["text"], fein[p["id"]])
                    p.setdefault("beitext", []).extend(heraus)
                if p["id"] in vers:
                    p["text"] = f"{p['title'].strip()}\n{p['text']}"
                p["incipit"], p["text_sha256"] = Corpus._incipit(p["text"]), text_hash(p["text"])
                analyse_eintragen(p, an)
                continue
            else:
                continue
            kopf_angleichen(p, alt)
            p["text_sha256"] = text_hash(p["text"])
            analyse_eintragen(p, an)
        c.data["poems"] = [p for p in c.data["poems"] if p["id"] not in set(weg)]
        apply_reading_check(c.data)
        c.save()
        print("Korpus", len(c.data["poems"]))


if __name__ == "__main__":
    main()
