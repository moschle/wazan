"""Holds the wording of every reprint beside the poem it belongs to, so that each version can be shown.

The import used to note a reprint as an attestation (volume, page) and drop its wording. This script fetches the
wording from the split volumes (data/<basis>/gedichte/<ordner>.jsonl), compares it in full with the text of the poem
(wazan.abgleich.beleg_vergleichen) and stores relation, changed share, text and both hashes at the attestation. A
printing compared with an older state of the poem's text (since corrected) is compared again. Relations decided by a
reading stay. No poem is added or removed.

Aufruf: python3 nachdrucke_wortlaut.py                nur zählen, je Band
        python3 nachdrucke_wortlaut.py --ausfuehren   eintragen
Vorher das Korpus sichern und die Sperre IMPORT.lock nehmen."""
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(W / "src"))
from wazan.abgleich import beleg_vergleichen, beleg_veraltet  # noqa: E402
from wazan.corpus_core import Corpus  # noqa: E402


def bandtitel(daten: Path) -> dict:
    """ordner -> title of the volume, from every baende.csv and from the list of the Farzona volumes."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from importieren import ALLE
    titel = {o: x[0] for o, x in ALLE.items()}
    for f in [*daten.glob("*/baende.csv"), *(daten / "import").glob("*/baende.csv")]:
        with open(f, encoding="utf-8") as fh:
            titel.update({r["ordner"]: r["titel"] for r in csv.DictReader(fh) if r.get("ordner")})
    return titel


def stuecke(daten: Path) -> dict:
    """(page, title as the import writes it) -> [(ordner, text)] of all split volumes."""
    aus = defaultdict(list)
    for f in sorted(daten.glob("*/gedichte/*.jsonl")):
        with open(f, encoding="utf-8") as fh:
            for zeile in fh:
                pm = json.loads(zeile)
                if pm.get("lines") and not pm.get("uebersetzung"):
                    aus[pm["page"], pm.get("title") or pm["lines"][0][:50]].append((f.stem, "\n".join(pm["lines"]).strip()))
    return aus


def nachtragen(data: dict, teile: dict, titel: dict) -> Counter:
    """Fill the attestations of data; returns counts per (volume, result)."""
    zahl = Counter()
    for p in data["poems"]:
        for a in p.get("attestations") or []:
            if a.get("work_id") == p["work_id"]:
                continue
            band = data["works"].get(a["work_id"], {}).get("title", a["work_id"])
            if a.get("text"):
                if beleg_veraltet(p, a):
                    beleg_vergleichen(p, a, a["text"])
                    zahl[band, "neu verglichen"] += 1
                else:
                    zahl[band, "liegt vor"] += 1
                continue
            # only the volume the attestation names; two pieces of the same page and title are not decidable
            texte = {t for o, t in teile.get((a.get("page"), a.get("title_as_given")), ()) if titel.get(o) == band}
            if len(texte) != 1:
                zahl[band, "mehrdeutig" if texte else "ohne Wortlaut"] += 1
                continue
            zahl[band, beleg_vergleichen(p, a, texte.pop())["beziehung"]] += 1
    return zahl


def main():
    c = Corpus(W / "tajik_corpus")
    zahl = nachtragen(c.data, stuecke(W / "data"), bandtitel(W / "data"))
    je_band = defaultdict(dict)
    for (band, was), n in zahl.items():
        je_band[band][was] = n
    for band, z in sorted(je_band.items(), key=lambda x: -sum(x[1].values())):
        print(f"{band[:40]:42}", z)
    print("zusammen", dict(sum((Counter({was: n}) for (_, was), n in zahl.items()), Counter())))
    if "--ausfuehren" in sys.argv:
        c.save()
        print("gespeichert")


if __name__ == "__main__":
    main()
