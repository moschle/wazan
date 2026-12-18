"""altkodierung_berichtigen.py -- Ergebnis der Durchsicht alter Kodierungszeichen (њ ќ љ ї ѓ ...)
am Seitenbild in das Korpus übernehmen. Ohne --ausfuehren nur zählen.

Eingaben (lokal, nicht im Repo, weil sie Verstext enthalten):
  data/dushanbe_neu_2026-12-17/altkodierung_durchsicht.json  Fundstellen (Index = Zeile)
  data/dushanbe_neu_2026-12-17/altkodierung_entscheid.tsv    Index, alt, neu, Art, Bemerkung
    neu leer = Rauschen streichen; neu "=" = unentschieden, bleibt; alt "<zeile>" = ganze Zeile
    ist Rauschen (Zierrahmen, Punktreihe) und wird gestrichen. Spätere Zeilen gelten vor früheren.

Gedichte des verschlossenen Testanteils werden übersprungen. text_sha256 bleibt die Prüfsumme des
erfassten Textes, damit Lesungen und Testanteil zugeordnet bleiben; jede Berichtigung steht im
Feld typografie.durchsicht. Geänderte Gedichte werden neu analysiert; das Korpus wird vorher gesichert.

Aufruf: python scripts/import/altkodierung_berichtigen.py [--ausfuehren]
"""
import collections
import json
import re
import shutil
import sys
from dataclasses import asdict
from datetime import date
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WURZEL / "src"))
from wazan.analyzer import EnhancedTajikPoemAnalyzer  # noqa: E402
from wazan.corpus_core import Corpus, apply_reading_check, extract_features, software_version  # noqa: E402
from wazan.typografie import DATUM  # noqa: E402

ORDNER = WURZEL / "data" / "dushanbe_neu_2026-12-17"
SCHLUESSEL = WURZEL / "data" / "validierung" / "testanteil_2026_12" / "schluessel.json"


def entscheidungen():
    e = {}
    for zeile in (ORDNER / "altkodierung_entscheid.tsv").read_text(encoding="utf-8").splitlines():
        if zeile.strip():
            i, alt, neu, art, bem = (zeile.split("\t") + [""] * 5)[:5]
            e[int(i)] = {"alt": alt, "neu": neu, "art": art, "bemerkung": bem}
    return e


def anwenden(text, fund, ent):
    """Return the new text, or None if the place cannot be found."""
    zeilen = text.split("\n")
    if ent["alt"] == "<zeile>":
        treffer = [k for k, z in enumerate(zeilen) if fund["zeichen"] in z]
        if not treffer:  # dieselbe Rauschzeile, schon mit einer früheren Fundstelle gestrichen
            return text
        if len(treffer) != 1:
            return None
        del zeilen[treffer[0]]
        return "\n".join(zeilen)
    alt = next((a for a in (ent["alt"], fund["zeichen"]) if a and a in text), None)
    if alt is None:
        return None
    k = next(k for k, z in enumerate(zeilen) if alt in z)
    z = zeilen[k]
    if ent["neu"]:
        zeilen[k] = z.replace(alt, ent["neu"], 1)
    else:  # Rauschen streichen, samt einem angrenzenden Leerzeichen
        pos = z.find(alt)
        vor, nach = z[:pos], z[pos + len(alt):]
        if vor.endswith(" "):
            vor = vor[:-1]
        elif nach.startswith(" "):
            nach = nach[1:]
        zeilen[k] = vor + nach
        if not zeilen[k].strip():  # die Zeile bestand nur aus Rauschen
            del zeilen[k]
    return "\n".join(zeilen)


def main():
    ausfuehren = "--ausfuehren" in sys.argv
    funde = json.loads((ORDNER / "altkodierung_durchsicht.json").read_text(encoding="utf-8"))
    ent = entscheidungen()
    verschlossen = set(json.loads(SCHLUESSEL.read_text(encoding="utf-8"))["ids"])
    c = Corpus(WURZEL / "tajik_corpus")
    gedichte = {p["id"]: p for p in c.data["poems"]}
    zaehl, nicht, geaendert = collections.Counter(), [], {}
    for i, fund in enumerate(funde):
        e = ent.get(i)
        if fund["id"] in verschlossen:
            zaehl["verschlossen, übersprungen"] += 1
            continue
        if e is None or e["neu"] == "=" or e["art"] == "unklar":
            zaehl["unklar, bleibt"] += 1
            continue
        p = gedichte[fund["id"]]
        text = geaendert.get(p["id"], p["text"])
        neu = anwenden(text, fund, e)
        if neu is None:
            nicht.append((i, fund["id"], e["alt"]))
            continue
        zaehl[e["art"]] += 1
        geaendert[p["id"]] = neu
        if ausfuehren:
            v = p.setdefault("typografie", {"datum": DATUM, "berichtigt": {}})
            v.setdefault("durchsicht", []).append(
                {"alt": e["alt"] if e["alt"] != "<zeile>" else fund["zeichen"],
                 "neu": e["neu"] if e["alt"] != "<zeile>" else "",
                 "art": e["art"] + (" (ganze Zeile)" if e["alt"] == "<zeile>" else ""),
                 "datum": date.today().isoformat()})
    print(f"{len(geaendert)} Gedichte, {dict(zaehl)}")
    for n in nicht:
        print("nicht gefunden:", *n)
    if not ausfuehren:
        return
    sicherung = c.path.with_name(f"corpus_vor_altkodierung_{date.today().isoformat()}.json")
    shutil.copy2(c.path, sicherung)
    an = EnhancedTajikPoemAnalyzer(enable_corpus=False)
    for pid, text in geaendert.items():
        p = gedichte[pid]
        p["text"] = text
        try:
            p["analysis"] = json.loads(json.dumps(asdict(an.analyze_poem(text)), default=str))
        except Exception as ex:  # noqa: BLE001
            p["analysis"] = {"error": str(ex)[:200]}
        p["features"] = extract_features(p["analysis"])
        p["analysed_with"] = software_version()
        p["incipit"] = c._incipit(text)
    apply_reading_check(c.data)
    c.save()
    print("gesichert:", sicherung.name)


if __name__ == "__main__":
    main()
