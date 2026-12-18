#!/usr/bin/env python3
"""Nachkorrektur der Texterkennung niedrig aufgelöster Scans (kitobkhon.net: Seitenbilder um 96 ppi, keine
Textschicht). Tesseract liest dort tadschikische Sonderzeichen oft als russische Grundbuchstaben: қ als к, ӯ als у
oder ў, ҳ als х, ғ als г, ҷ als ч.

Ein Wort wird nur geändert, wenn es in den Vergleichsbänden (digital gesetzt, also ohne Erkennungsfehler) nicht
vorkommt und genau eine Form mit ein oder zwei solchen Sonderzeichen dort mindestens dreimal belegt ist. и → ӣ
bleibt aus, weil die Schreibung von ӣ sich seit den 1950er Jahren geändert hat. Wörter unter vier Buchstaben bleiben
unverändert. Jede Änderung steht beim Gedicht im Feld nachkorrektur.

Aufruf: WAZAN_OCR_BASIS=<basis> nachkorrektur.py ORDNER... --lexikon ORDNER... [--ausfuehren]"""
import collections
import itertools
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import basis  # noqa: E402

FREMD = str.maketrans("њќљїѓўЊЌЉЇЃЎ", "ҳқҷӣғӯҲҚҶӢҒӮ")   # Zeichen anderer kyrillischer Sprachen, die Tesseract setzt
PAARE = [("к", "қ"), ("у", "ӯ"), ("х", "ҳ"), ("г", "ғ"), ("ч", "ҷ")]
WORT = re.compile(r"[^\W\d_]+")


def lexikon(ordner):
    voc = collections.Counter()
    for v in ordner:
        for l in open(basis.OUT / "gedichte" / f"{v}.jsonl", encoding="utf-8"):
            voc.update(w.lower() for w in WORT.findall(" ".join(json.loads(l)["lines"])))
    return voc


def kandidaten(w):
    stellen = [(i, b) for i, ch in enumerate(w) for a, b in PAARE if ch == a]
    for n in (1, 2):
        for wahl in itertools.combinations(stellen, n):
            s = list(w)
            for i, b in wahl:
                s[i] = b
            yield "".join(s)


def wort(w, voc):
    lw = w.lower()
    if len(lw) < 4 or voc[lw]:
        return w
    belegt = sorted({k for k in kandidaten(lw) if voc[k] >= 3}, key=lambda k: -voc[k])
    if len(belegt) != 1:
        return w
    return "".join(b.upper() if a.isupper() else b for a, b in zip(w, belegt[0]))


def zeile(z, voc):
    return WORT.sub(lambda m: wort(m.group(), voc), z.translate(FREMD))


def main():
    a = sys.argv[1:]
    i = a.index("--lexikon")
    ziel, lex = a[:i], [x for x in a[i + 1:] if not x.startswith("--")]
    voc = lexikon(lex)
    for v in ziel:
        f = basis.OUT / "gedichte" / f"{v}.jsonl"
        gedichte, woerter, n = [], 0, 0
        for l in open(f, encoding="utf-8"):
            pm = json.loads(l)
            aend = []
            for j, z in enumerate(pm["lines"]):
                k = zeile(z, voc)
                woerter += len(WORT.findall(z))
                aend += [[x, y] for x, y in zip(WORT.findall(z), WORT.findall(k)) if x != y]
                pm["lines"][j] = k
            if aend:
                pm["nachkorrektur"] = pm.get("nachkorrektur", []) + aend
                n += len(aend)
            gedichte.append(pm)
        print(f"{v}: {n} von {woerter} Wörtern geändert ({100 * n / max(woerter, 1):.1f} %)")
        if "--ausfuehren" in sys.argv:
            with open(f, "w", encoding="utf-8") as out:
                for pm in gedichte:
                    out.write(json.dumps(pm, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
