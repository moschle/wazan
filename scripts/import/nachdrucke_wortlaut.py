"""Holds the wording of every reprint beside the poem it belongs to, so that each version can be shown.

The import used to note a reprint as an attestation (volume, page) and drop its wording. This script fetches it, in
this order: from the split volume (data/<basis>/gedichte/<ordner>.jsonl) by page and title, by title alone where the
attestation names no page; from the recognised page itself (<ordner>/ocr/pNNNN.txt) where the volume was not split at
this poem; and last from the piece of the volume that shares the most verses with the poem. It compares the wording in full with the text of the poem (wazan.abgleich.beleg_vergleichen) and stores
relation, changed share, text and both hashes at the attestation. A printing compared with an older state of the
poem's text (since corrected) is compared again. Relations decided by a reading stay. No poem is added or removed.

Not stored, only counted: pieces cut differently in the later volume (what they lack or have in addition stands in a
neighbouring piece or in another poem), because they would pass for heavy revisions; ambiguous finds; pages on which
less than half of the verses are found again.

Aufruf: python3 nachdrucke_wortlaut.py                nur zählen, je Band
        python3 nachdrucke_wortlaut.py --ausfuehren   eintragen
        ... --neu-vergleichen                         auch Verglichenes, wenn sich die Regeln geändert haben
Vorher das Korpus sichern und die Sperre IMPORT.lock nehmen."""
import csv
import json
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(W / "src"))
from wazan.abgleich import beleg_vergleichen, beleg_veraltet, dichternamen, woerter  # noqa: E402
from wazan.corpus_core import Corpus  # noqa: E402


def bandtitel(daten: Path) -> dict:
    """ordner -> title of the volume, from every baende.csv and from the list of the Farzona volumes."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from importieren import ALLE
    titel = {o: x[0] for o, x in ALLE.items()}
    for f in [*daten.glob("*/baende.csv"), *(daten / "import").glob("*/baende.csv")]:
        with open(f, encoding="utf-8") as fh:
            titel.update({r["ordner"]: r["titel"] for r in csv.DictReader(fh) if r.get("ordner") and r.get("titel")})
    return titel


def schluessel(vers: str) -> str:
    return "".join(woerter(vers))


def verse(text: str) -> list:
    return [k for k in map(schluessel, text.splitlines()) if len(k) > 5]


class Baende:
    """The split volumes and their recognised pages, by the title of the volume."""

    def __init__(self, daten: Path, titel: dict):
        self.stuecke = defaultdict(list)       # title of the volume -> [(page, title of the piece, text)]
        self.ordner = defaultdict(list)
        self.seiten = {}
        for f in sorted(daten.glob("*/gedichte/*.jsonl")):
            band = titel.get(f.stem)
            if not band:
                continue
            self.ordner[band].append(f.parent.parent / f.stem)
            with open(f, encoding="utf-8") as fh:
                for zeile in fh:
                    pm = json.loads(zeile)
                    if pm.get("lines") and not pm.get("uebersetzung"):
                        self.stuecke[band].append((pm["page"], pm.get("title") or pm["lines"][0][:50],
                                                   "\n".join(pm["lines"]).strip()))
        self.nach_titel, self.nach_vers = defaultdict(list), defaultdict(set)
        for band, st in self.stuecke.items():
            for s, t, text in st:
                self.nach_titel[band, t].append((s, text))
                for v in verse(text):
                    self.nach_vers[band, v].add((s, text))

    def seite(self, band: str, nr: int) -> list:
        """The lines of a recognised page and the next one."""
        if (band, nr) not in self.seiten:
            zeilen = []
            for o in self.ordner[band]:
                for n in (nr, nr + 1):
                    f = next((q for q in (o / "ocr" / f"p{n:04d}.txt", o / f"p{n:04d}.txt") if q.exists()), None)
                    if f:
                        zeilen += [z.strip() for z in f.read_text(encoding="utf-8").splitlines() if z.strip()]
            self.seiten[band, nr] = zeilen
        return self.seiten[band, nr]

    def von_der_seite(self, band: str, nr: int, poem_text: str) -> str:
        """The stretch of a page that prints the poem: from the first to the last verse found again."""
        such, zeilen = verse(poem_text), self.seite(band, nr)
        keys = [schluessel(z) for z in zeilen]
        orte = []
        for v in such:
            beste, ort = max(((SequenceMatcher(None, v, k, autojunk=False).ratio(), i) for i, k in enumerate(keys)
                              if len(k) > 5), default=(0, 0))
            if beste >= 0.65:
                orte.append(ort)
        if len(such) < 2 or len(set(orte)) < max(2, len(such) / 2) or max(orte) - min(orte) >= len(such) + 3:
            return ""
        return "\n".join(zeilen[min(orte):max(orte) + 1])

    def finde(self, band: str, beleg: dict, poem_text: str):
        """(text, where it comes from); no text: the reason."""
        treffer = self.nach_titel.get((band, beleg.get("title_as_given")), [])
        if beleg.get("page") is not None:
            treffer = [x for x in treffer if x[0] == beleg["page"]]
        texte = {t for _, t in treffer}
        if len(texte) == 1:
            return texte.pop(), "stueck"
        if beleg.get("page") is not None:
            text = "" if texte else self.von_der_seite(band, beleg["page"], poem_text)
            if text:
                return text, "seite"
        text = self.nach_versen(band, beleg.get("page"), poem_text)
        return (text, "verse") if text else ("", "mehrdeutig" if texte else "nicht gefunden")

    def nach_versen(self, band: str, nr, poem_text: str) -> str:
        """The one piece that shares two verses or more, at least half of either text; else ''."""
        such = set(verse(poem_text))
        gemeinsam = Counter(st for v in such for st in self.nach_vers.get((band, v), ()))
        beste = [(n, st) for st, n in gemeinsam.most_common(2)
                 if n >= 2 and n >= max(len(such), len(set(verse(st[1])))) / 2 and (nr is None or abs(st[0] - nr) <= 1)]
        return beste[0][1][1] if len(beste) == 1 or len(beste) == 2 and beste[0][0] > beste[1][0] else ""


def anders_geschnitten(poem: dict, text: str, seite, stuecke_im_band: list, verse_der_dichterin: dict) -> bool:
    """Whether a printing lacks or adds more than four verses only because the volume was cut differently.

    What it lacks then stands in a neighbouring piece (at most three pages away), what it adds in another poem.
    """
    hier, dort = verse(poem["text"]), verse(text)
    fehlt, mehr = [v for v in hier if v not in set(dort)], [v for v in dort if v not in set(hier)]
    if len(hier) - len(dort) > 4:
        nebenan = {v for s, _, t in stuecke_im_band if t != text and (seite is None or abs(s - seite) <= 3)
                   for v in verse(t)}
        return sum(v in nebenan for v in fehlt) >= len(fehlt) / 2
    if len(dort) - len(hier) > 4:
        return sum(any(i != poem["id"] for i in verse_der_dichterin.get(v, ())) for v in mehr) >= len(mehr) / 2
    return False


def nachtragen(data: dict, baende: Baende, neu: bool = False) -> Counter:
    """Fill the attestations of data; returns counts per (volume, result). neu: compare again what is compared."""
    zahl = Counter()
    wo = defaultdict(lambda: defaultdict(set))
    for p in data["poems"]:
        for v in verse(p["text"]):
            wo[p["author_id"]][v].add(p["id"])
    for p in data["poems"]:
        namen = dichternamen(data, p)
        for a in p.get("attestations") or []:
            if a.get("work_id") == p["work_id"]:
                continue
            band = data["works"].get(a["work_id"], {}).get("title", a["work_id"])
            if a.get("text"):
                if neu or beleg_veraltet(p, a):
                    beleg_vergleichen(p, a, a["text"], namen)
                    zahl[band, "neu verglichen: " + a["beziehung"]] += 1
                else:
                    zahl[band, "liegt vor"] += 1
                continue
            text, woher = baende.finde(band, a, p["text"])
            if text and anders_geschnitten(p, text, a.get("page"), baende.stuecke[band], wo[p["author_id"]]):
                text, woher = "", "anders geschnitten"
            if not text:
                zahl[band, woher] += 1
                continue
            beleg_vergleichen(p, a, text, namen)
            a["wortlaut_aus"] = woher
            zahl[band, a["beziehung"]] += 1
    return zahl


def main():
    c = Corpus(W / "tajik_corpus")
    zahl = nachtragen(c.data, Baende(W / "data", bandtitel(W / "data")), "--neu-vergleichen" in sys.argv)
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
