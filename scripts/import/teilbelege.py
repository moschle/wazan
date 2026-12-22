"""Finds poems of one author that stand in the corpus twice: complete reprints that nachdrucke.py missed (it compares
only the first two verses) and halves of reprints that a page break had cut off and that were counted as poems of
their own. The double entry becomes an attestation of the poem that stays.

Aufruf: teilbelege.py --liste DATEI        schreibt die Fälle nach data/import/DATEI (nur IDs, Hashes, Anteile)
        teilbelege.py DATEI [--ausfuehren] wendet sie an, sofern beide Texte noch den geprüften Hash haben
Regel: Finden sich mindestens 70 % der Verse des kürzeren Stücks im längeren (Verse unscharf verglichen, Ähnlichkeit
über 0,72), ist es dasselbe Gedicht. Hat das kürzere weniger als 60 % der Verse des längeren, gilt es als Bruchstück
und das längere bleibt; sonst bleibt der ältere Druck. Paare aus demselben Band werden nur aufgelistet ("selber_band").
Dilorom bleibt außen vor: Dort stehen Entwurf und Druck absichtlich nebeneinander.
Vorher das Korpus sichern und die Sperre IMPORT.lock nehmen."""
import difflib
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(W / "src"))
from wazan.abgleich import beleg_vergleichen, dichternamen  # noqa: E402
from wazan.corpus_core import Corpus  # noqa: E402

IMPORT = W / "data" / "import"
DECKUNG, BRUCHSTUECK = .7, .6


def schluessel(vers):
    """Letters only, with the confusions of print and OCR levelled."""
    s = re.sub(r"[^а-яёғӣқӯҳҷў]", "", vers.lower())
    return re.sub(r"[ӯў]", "у", re.sub(r"ӣ", "и", re.sub(r"[ъьэ]", "", s)))


def deckung(kurz, lang):
    """Share of the verses of kurz (lists of keys) that also stand in lang."""
    treffer = zahl = 0
    for q in kurz:
        if len(q) < 4:
            continue
        zahl += 1
        for y in lang:
            if q == y or (len(q) > 7 and q in y):
                treffer += 1
                break
            if abs(len(y) - len(q)) <= max(8, len(q) // 2):
                m = difflib.SequenceMatcher(None, q, y)
                if m.real_quick_ratio() > .72 and m.quick_ratio() > .72 and m.ratio() > .72:
                    treffer += 1
                    break
    return treffer / zahl if zahl else 0


def paare(poems):
    """(kürzeres, längeres, Deckung) for all pairs of an author that share at least a fifth of their verses."""
    verse = {p["id"]: [k for k in map(schluessel, p["text"].split("\n")) if len(k) > 3] for p in poems}
    wer = {p["id"]: p["author_id"] for p in poems}
    wo = defaultdict(set)
    for i, vv in verse.items():
        for v in vv:
            if len(v) > 5:
                wo[wer[i], v[:14]].add(i)
    gesehen, aus = set(), []
    for i, vv in verse.items():
        gemeinsam = Counter(a for v in vv if len(v) > 5 for a in wo[wer[i], v[:14]] if a != i)
        for a, n in gemeinsam.most_common(6):
            k, l = sorted((i, a), key=lambda x: (len(verse[x]), x))
            if n < .2 * len(verse[k]) or (k, l) in gesehen or len(verse[k]) < 2:
                continue
            gesehen.add((k, l))
            d = deckung(verse[k], verse[l])
            if d >= DECKUNG:
                aus.append((k, l, round(d, 2), len(verse[k]), len(verse[l])))
    return aus


def geschuetzt():
    """IDs the validation files name; of two equally long prints these stay."""
    ids = set()
    for f in (W / "data" / "validierung").rglob("*.json*"):
        if f.name != "review.jsonl":
            ids |= set(re.findall(r"\bP\d{4,5}\b", f.read_text(encoding="utf-8")))
    return ids


def faelle(c):
    poems = [p for p in c.data["poems"] if re.fullmatch(r"P\d+", p["id"])]
    P = {p["id"]: p for p in poems}
    jahr = {w: (v.get("publication_year") or 9999) for w, v in c.data["works"].items()}
    schutz, ziel, selber = geschuetzt(), {}, []
    for k, l, d, n, m in sorted(paare(poems), key=lambda x: (-x[2], -x[4])):
        if P[k]["work_id"] == P[l]["work_id"]:
            selber.append({"kurz": k, "lang": l, "deckung": d, "verse": [n, m]})
            continue
        geht, bleibt = k, l
        if n >= BRUCHSTUECK * m:
            rang = lambda i: (i not in schutz, jahr[P[i]["work_id"]], int(i[1:]))
            bleibt, geht = sorted((k, l), key=rang)
        # the longest match decides; a piece goes only once
        if geht not in ziel or len(P[bleibt]["text"]) > len(P[ziel[geht][0]]["text"]):
            ziel[geht] = (bleibt, d, n, m)

    def ende(i):
        weg = set()
        while i in ziel and i not in weg:
            weg.add(i)
            i = ziel[i][0]
        return i if i not in weg else min(weg)
    return [{"geht": g, "bleibt": ende(b), "deckung": d, "verse": [n, m], "art": "Bruchstück" if n < BRUCHSTUECK * m else "Nachdruck",
             "vorher": [P[g]["text_sha256"], P[ende(b)]["text_sha256"]]}
            for g, (b, d, n, m) in ziel.items() if ende(b) != g], selber


def main():
    c = Corpus(W / "tajik_corpus")
    if sys.argv[1] == "--liste":
        f, selber = faelle(c)
        (IMPORT / Path(sys.argv[2]).name).write_text(json.dumps({"belege": f, "selber_band": selber}, ensure_ascii=False, indent=0), encoding="utf-8")
        print("Fälle", len(f), Counter(x["art"] for x in f), "| im selben Band", len(selber))
        return
    name = [e for e in os.listdir(IMPORT) if e == sys.argv[1]]
    if not name:
        sys.exit(f"{sys.argv[1]} gibt es in data/import nicht")
    P = {p["id"]: p for p in c.data["poems"]}
    f = [x for x in json.loads((IMPORT / name[0]).read_text(encoding="utf-8"))["belege"]
         if all(i in P and P[i]["text_sha256"] == h for i, h in zip((x["geht"], x["bleibt"]), x["vorher"]))]
    print("anwendbar", len(f))
    if "--ausfuehren" not in sys.argv:
        return
    for x in f:
        g, b = P[x["geht"]], P[x["bleibt"]]
        werke = {a["work_id"] for a in b["attestations"]}
        for a in g["attestations"]:
            if a["work_id"] not in werke:
                b["attestations"].append({**a, "match": "fuzzy_incipit"})
                if a["work_id"] == g["work_id"] and x["art"] == "Nachdruck":   # a fragment is no version
                    beleg_vergleichen(b, b["attestations"][-1], g["text"], dichternamen(c.data, b))
                werke.add(a["work_id"])
    weg = {x["geht"] for x in f}
    c.data["poems"] = [p for p in c.data["poems"] if p["id"] not in weg]
    c.save()
    print("als Beleg eingetragen", len(weg), "| Korpus", len(c.data["poems"]))


if __name__ == "__main__":
    main()
