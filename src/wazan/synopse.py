"""Two printings of a poem side by side, verse by verse, with every change marked.

The words are aligned over the whole text (wazan.abgleich), not verse by verse, because a later
volume often breaks its lines differently. From the aligned words follows which verses belong
together; a verse printed over two lines stands beside the whole one. Every row says what
happened to the verse:

    gleich       the same words
    lesung       differs only where the text recognition may have misread
    geaendert    wording changed
    umgestellt   stands at another place of the poem (its wording may have changed as well)
    entfallen    not in the later printing
    neu          not in the earlier printing
    beitext      a line that frames the poem (name, date, dedication, note) differs; no change of the poem
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Callable, Dict, Iterable, List, Optional

from wazan.abgleich import _GLEICH, _aehnlich, _ausrichten, beitext

ARTEN = ("geaendert", "umgestellt", "entfallen", "neu")   # what counts as a change
ANTEIL = 1 / 3          # aligned words of the shorter verse from which on two verses belong together
UMGESTELLT = 0.75       # letters agreeing from which on a dropped and a new verse are the same verse, moved


class _Text:
    def __init__(self, text: str):
        self.verse = [z.strip() for z in (text or "").splitlines() if z.strip()]
        self.woerter, self.vers, self.orte = [], [], []
        for i, z in enumerate(self.verse):
            for m in re.finditer(r"[^\W\d_]+", z):
                self.woerter.append(m.group().lower().translate(_GLEICH))
                self.vers.append(i)
                self.orte.append(m.span())
        self.art = ["gleich"] * len(self.woerter)
        self.von = {}
        for k, i in enumerate(self.vers):
            self.von.setdefault(i, []).append(k)

    def zahl(self, i):
        return len(self.von.get(i, ()))

    def norm(self, i):
        return "".join(self.woerter[k] for k in self.von.get(i, ()))

    def teile(self, i, art=None):
        """The verse cut into (text, kind) pieces; art overrides the kind of every word."""
        z, aus, ende, letzte = self.verse[i], [], 0, "gleich"
        for k in self.von.get(i, ()):
            a, b = self.orte[k]
            jetzt = art or self.art[k]
            if a > ende:                       # a gap belongs to a change only between two changed words
                aus.append((z[ende:a], jetzt if jetzt == letzte and ende else "gleich"))
            aus.append((z[a:b], jetzt))
            ende, letzte = b, jetzt
        if ende < len(z):
            aus.append((z[ende:], "gleich"))
        fertig = []
        for text, x in aus:
            if fertig and fertig[-1][1] == x:
                fertig[-1] = (fertig[-1][0] + text, x)
            else:
                fertig.append((text, x))
        return fertig


def _markieren(a: _Text, b: _Text, ia, ib, bekannt):
    """Mark the words ia of a and ib of b by an alignment of their own (for one row or a moved verse)."""
    _, gruppen = _ausrichten([a.woerter[k] for k in ia], [b.woerter[k] for k in ib], bekannt)
    for art, i1, i2, j1, j2 in gruppen:
        for k in ia[i1:i2]:
            a.art[k] = art
        for k in ib[j1:j2]:
            b.art[k] = art


def gegenueberstellen(frueher: str, spaeter: str, bekannt: Optional[Callable[[str], bool]] = None,
                      namen: Iterable[str] = ()) -> List[Dict]:
    """The rows of the synopsis: {'art', 'a': [(verse number, pieces)], 'b': [...], 'ziel'}.

    pieces are (text, kind) with kind 'gleich', 'lesung' or 'anders'; ziel is, for a moved verse, its
    number in the other printing. Every verse of both texts stands in exactly one row.
    """
    a, b = _Text(frueher), _Text(spaeter)
    rand = {"a": beitext(frueher, namen), "b": beitext(spaeter, namen)}
    _, gruppen = _ausrichten(a.woerter, b.woerter, bekannt)
    gewicht: Counter = Counter()
    for art, i1, i2, j1, j2 in gruppen:
        for k in range(i1, i2):
            a.art[k] = art
        for k in range(j1, j2):
            b.art[k] = art
        if art == "gleich":
            gewicht.update((a.vers[i1 + n], b.vers[j1 + n]) for n in range(i2 - i1))
        elif i2 > i1 and j2 > j1:              # misread or replaced words stand for each other in their order
            laenge = max(i2 - i1, j2 - j1)
            paare = {(i1 + n * (i2 - i1) // laenge, j1 + n * (j2 - j1) // laenge) for n in range(laenge)}
            if art == "lesung":
                gewicht.update((a.vers[i], b.vers[j]) for i, j in paare)

    # verses that share enough aligned words belong together; a chain of them forms one row
    zu_a, zu_b = {}, {}
    for (i, j), n in sorted(gewicht.items()):
        if n >= ANTEIL * min(a.zahl(i), b.zahl(j)):
            zu_a.setdefault(i, []).append(j)
            zu_b.setdefault(j, []).append(i)

    # what is left on both sides: the same verse at another place?
    offen_a = [i for i in range(len(a.verse)) if i not in zu_a and a.zahl(i)]
    offen_b = [j for j in range(len(b.verse)) if j not in zu_b and b.zahl(j)]
    kandidaten = sorted(((_aehnlich(a.norm(i), b.norm(j)), -i, -j) for i in offen_a for j in offen_b
                         if min(a.zahl(i), b.zahl(j)) > 1), reverse=True)
    ziel_a, ziel_b = {}, {}
    for r, i, j in kandidaten:
        if r >= UMGESTELLT and -i not in ziel_a and -j not in ziel_b:
            ziel_a[-i], ziel_b[-j] = -j, -i
            _markieren(a, b, a.von[-i], b.von[-j], bekannt)

    def einzeln(seite, i):
        t_, ziel = (a, ziel_a) if seite == "a" else (b, ziel_b)
        if i in ziel:
            return {"art": "umgestellt", "a": [], "b": [], seite: [(i + 1, t_.teile(i))], "ziel": ziel[i] + 1}
        if i in rand[seite]:
            art = "beitext"
        elif all(t_.art[k] == "lesung" for k in t_.von[i]):   # stray letters or debris of the text recognition
            return {"art": "lesung", "a": [], "b": [], seite: [(i + 1, t_.teile(i))], "ziel": None}
        else:
            art = "entfallen" if seite == "a" else "neu"
        return {"art": art, "a": [], "b": [], seite: [(i + 1, t_.teile(i, "anders"))], "ziel": None}

    reihen, i, j = [], 0, 0
    while i < len(a.verse) or j < len(b.verse):
        if i < len(a.verse) and i not in zu_a:
            reihen.append(einzeln("a", i))
            i += 1
        elif j < len(b.verse) and j not in zu_b:
            reihen.append(einzeln("b", j))
            j += 1
        else:
            bis_i, bis_j = i, j
            while True:                        # the whole chain; the alignment never crosses itself
                nj = max([bis_j] + [x for k in range(i, bis_i + 1) for x in zu_a.get(k, ())])
                ni = max([bis_i] + [x for k in range(j, nj + 1) for x in zu_b.get(k, ())])
                if (ni, nj) == (bis_i, bis_j):
                    break
                bis_i, bis_j = ni, nj
            # The alignment of the whole text can break off at a moved verse and miss equal words beside it;
            # that of the row alone misses words the other volume carries over to the next line. The better counts.
            ia = [k for v in range(i, bis_i + 1) for k in a.von.get(v, ())]
            ib = [k for v in range(j, bis_j + 1) for k in b.von.get(v, ())]
            vorher = [a.art[k] for k in ia], [b.art[k] for k in ib]
            _markieren(a, b, ia, ib, bekannt)
            worte = [a.art[k] for k in ia] + [b.art[k] for k in ib]
            if (vorher[0] + vorher[1]).count("anders") <= worte.count("anders"):
                for t_, ks, alt in ((a, ia, vorher[0]), (b, ib, vorher[1])):
                    for k, x in zip(ks, alt):
                        t_.art[k] = x
                worte = vorher[0] + vorher[1]
            art = "geaendert" if "anders" in worte else "lesung" if "lesung" in worte else "gleich"
            if art == "geaendert" and set(range(i, bis_i + 1)) <= rand["a"] and set(range(j, bis_j + 1)) <= rand["b"]:
                art = "beitext"
            reihen.append({"art": art, "a": [(v + 1, a.teile(v)) for v in range(i, bis_i + 1)],
                           "b": [(v + 1, b.teile(v)) for v in range(j, bis_j + 1)], "ziel": None})
            i, j = bis_i + 1, bis_j + 1
    return reihen


def zaehlen(reihen: List[Dict]) -> Dict[str, int]:
    """Rows per kind of change; a moved verse counts once, at its new place."""
    z = Counter(r["art"] for r in reihen if not (r["art"] == "umgestellt" and r["a"]))
    return {k: z[k] for k in ARTEN}


def wortlaut(seite) -> str:
    """The verse or verses of one side of a row as plain text."""
    return " / ".join("".join(x for x, _ in teile) for _, teile in seite)
