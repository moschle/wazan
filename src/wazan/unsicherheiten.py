"""Places in a poem whose wording is not certain. Stored with the poem in the local corpus (field "unsicher"), shown in
the app, and listed per volume so that a better scan can be checked against them. No entry quotes the text: a place is
the line and the word in it, both counted from 1. An entry reported by a reader has the same form, with
herkunft "gemeldet:<hash>"."""
import re
from collections import Counter

ARTEN = ("unscharfer Druck", "Scanlücke", "Lesung strittig", "verdächtig, nicht am Bild geklärt", "Seite fehlt")
STAND = ("offen", "geprüft", "verworfen")
FELD = "unsicher"
WORT = re.compile(r"[^\W_]+(?:[-’'][^\W_]+)*")


def eintrag(zeile, art, datum, wer, wort=None, herkunft="intern", status="offen"):
    """One checked entry; zeile None = the whole poem (a missing page), wort None = the whole line."""
    if art not in ARTEN or status not in STAND:
        raise ValueError(f"unbekannt: {art} / {status}")
    if herkunft != "intern" and not re.fullmatch(r"gemeldet:[0-9a-f]{8,64}", herkunft):
        raise ValueError(f"unbekannte Herkunft: {herkunft}")
    return {"zeile": zeile, "wort": wort, "art": art, "datum": datum, "geprueft_von": wer, "herkunft": herkunft,
            "status": status}


def vermerken(gedicht, neu):
    """Adds an entry; the same place and kind is kept once, the newer entry replaces the older one."""
    alt = [e for e in gedicht.get(FELD) or [] if (e["zeile"], e["wort"], e["art"]) != (neu["zeile"], neu["wort"], neu["art"])]
    gedicht[FELD] = sorted(alt + [neu], key=lambda e: (e["zeile"] or 0, e["wort"] or 0, e["art"]))


def offen(gedicht):
    return [e for e in gedicht.get(FELD) or [] if e["status"] == "offen"]


def stelle(gedicht, e):
    """The printed word or line of an entry, "" if the text no longer has it."""
    zeilen = gedicht["text"].split("\n")
    if not e["zeile"] or e["zeile"] > len(zeilen):
        return ""
    if not e["wort"]:
        return zeilen[e["zeile"] - 1].strip()
    w = WORT.findall(zeilen[e["zeile"] - 1])
    return w[e["wort"] - 1] if e["wort"] <= len(w) else ""


def je_band(gedichte):
    """{source folder: {"gedichte", "stellen", "arten"}} over the open entries."""
    aus = {}
    for p in gedichte:
        if o := offen(p):
            b = aus.setdefault((p.get("contributor") or {}).get("source_filename"), {"gedichte": 0, "stellen": 0, "arten": Counter()})
            b["gedichte"] += 1
            b["stellen"] += len(o)
            b["arten"].update(e["art"] for e in o)
    return aus


def gegenpruefen(gedichte, zeilen, aehnlich):
    """Looks up every open place in the lines of a second scan. aehnlich(a, b) -> 0..1.
    Returns [(poem id, entry, our line, best line of the new scan or None)]; nothing is changed."""
    aus = []
    for p in gedichte:
        text = p["text"].split("\n")
        for e in offen(p):
            if not e["zeile"] or e["zeile"] > len(text):
                aus.append((p["id"], e, "", None))
                continue
            t = text[e["zeile"] - 1]
            b = max(zeilen, key=lambda z: aehnlich(t, z), default=None)
            aus.append((p["id"], e, t, b if b is not None and aehnlich(t, b) >= .7 else None))
    return aus
