"""Verse structure: which printed lines form one verse (hemistich).

The printed line break stays in the stored text; the analysis counts on verses. Two layers:

A. Read verse structure (poem field ``verse``): a list of groups of line numbers (non-empty lines of the stored
   text, counted from 1), e.g. [[1, 2], [3], [4, 5]], read by a person or a model, ideally at the page image.
   If present it is taken as it stands, before any heuristic.
B. Computed verse structure for every other poem (switch TPA_VERSGLIEDERUNG=1): neighbouring printed lines are
   joined into one verse if the joined line scans in the metre of the poem while a part on its own does not
   (or the next part begins in lower case), and the joined length stays within the usual verse length in
   metrical positions (overlong syllable = long + short, as the analyzer scans). A line about twice the usual
   length that does not scan is split at the word boundary that halves it, if both halves scan. Lines are
   never joined across an empty line (stanza break).

While a verse structure is in force (``aktiv()``), the older rules that append lower-case continuation lines
(analyzer, endreim) step back, so that the joining is done once, here."""
from __future__ import annotations

import os
import statistics
from contextlib import contextmanager
from typing import List, Optional, Sequence

VOKALE = set("аеиоуӯӣяюёэ")
_AKTIV = False
FUSS_FAMILIE = {"fāʿilātun": "ramal", "mafāʿīlun": "hazaj", "mustafʿilun": "rajaz", "faʿūlun": "mutaqārib",
                "fāʿilun": "mutadārik", "mutafāʿilun": "kāmil"}
OBERGRENZE_OHNE_MASS = 22          # positions of a joined verse when the poem has no metre yet
GENAUIGKEIT = 0.85                 # a joined verse must scan at least this well


def schalter() -> bool:
    return os.environ.get("TPA_VERSGLIEDERUNG") == "1"


def aktiv() -> bool:
    return _AKTIV


@contextmanager
def in_kraft(an: bool = True):
    global _AKTIV
    alt, _AKTIV = _AKTIV, an
    try:
        yield
    finally:
        _AKTIV = alt


def nach_gruppen(text: str, gruppen: Sequence[Sequence[int]]) -> str:
    """Layer A: the text with the printed lines of each group joined (numbers of non-empty lines, from 1).
    Lines not named keep their place; empty lines (stanza breaks) stay."""
    roh = text.split("\n")
    nr = [k for k, z in enumerate(roh) if z.strip()]
    erste = {}
    weg = set()
    for g in gruppen:
        g = [b for b in g if 1 <= b <= len(nr)]
        if len(g) > 1:
            erste[g[0]] = " ".join(roh[nr[b - 1]].strip() for b in g)
            weg |= set(g[1:])
    out = []
    for k, z in enumerate(roh):
        if not z.strip():
            out.append(z)
            continue
        b = nr.index(k) + 1
        if b in weg:
            continue
        out.append(erste.get(b, z))
    return "\n".join(out)


def _familie(name: Optional[str]) -> Optional[str]:
    if not name or name in ("unknown", ""):
        return None
    return name.split()[0]


class _Zeile:
    __slots__ = ("text", "familie", "genau", "stellen", "klein")

    def __init__(self, text, ar):
        self.text = text.strip()
        a = ar.analyze_meter(self.text)
        self.familie = _familie(a.identified_meter)
        self.genau = a.pattern_accuracy or 0.0
        sym = list(getattr(ar, "_letzte_symbole", None) or [])
        if self.familie is None and sym:
            # no classical pattern (e.g. five feet of hazaj): a line of repetitions of one foot still scans
            from wazan.persian_meters import fuss_der_zeile
            f = fuss_der_zeile(sym)
            if f and f[2] >= 2:
                self.familie, self.genau = FUSS_FAMILIE.get(f[0], f[0]), f[1]
        self.stellen = sum(1 for x in sym if x != "o") or sum(c in VOKALE for c in self.text.lower())
        erst = next((c for c in self.text if c.isalpha()), "")
        self.klein = bool(erst) and erst.islower()


def _wertung(zeilen: List[_Zeile]) -> float:
    """How verse-like a sequence of lines is: share of lines that scan well in the most common metre family,
    less half the spread of their length in metrical positions (coefficient of variation)."""
    from collections import Counter
    if not zeilen:
        return 0.0
    fam = Counter(z.familie for z in zeilen if z.familie and z.genau >= GENAUIGKEIT)
    if not fam:
        return 0.0
    f = fam.most_common(1)[0][0]
    anteil = fam[f] / len(zeilen)
    st = [z.stellen for z in zeilen]
    cv = statistics.pstdev(st) / statistics.mean(st) if len(st) > 1 and statistics.mean(st) else 0.0
    return anteil - 0.5 * cv


def _fuegen(s: List[_Zeile], ar, grenze) -> List[_Zeile]:
    """Join a line with the following ones that continue it (begin in lower case, or one of the parts does not scan
    while the next begins in lower case), if the joined verse scans well and stays within the limit."""
    out, i = [], 0
    while i < len(s):
        genommen = False
        for k in (2, 3):
            teile = s[i:i + k]
            if len(teile) < k or sum(t.stellen for t in teile) > grenze:
                break
            if not all(t.klein for t in teile[1:]):
                break
            j = _Zeile(" ".join(t.text for t in teile), ar)
            if j.familie and j.genau >= GENAUIGKEIT:
                out.append(j); i += k; genommen = True
                break
        if not genommen:
            out.append(s[i]); i += 1
    return out


def _teilen(z: _Zeile, n, f, ar):
    w = z.text.split()
    best = None
    for k in range(1, len(w)):
        a = _Zeile(" ".join(w[:k]), ar)
        d = abs(a.stellen - n)
        if best is None or d < best[0]:
            best = (d, k, a)
    if not best:
        return None
    a, b = best[2], _Zeile(" ".join(w[best[1]:]), ar)
    if a.familie == f and b.familie == f and a.genau >= GENAUIGKEIT and b.genau >= GENAUIGKEIT:
        return [a, b]
    return None


def _kurze_anfuegen(strophen: List[List[_Zeile]], ar) -> List[List[_Zeile]]:
    """Second pass, once the verse length is known: a short line (under 60 % of the usual verse) that begins in lower
    case goes to the line before it, otherwise a short line takes a following line that begins in lower case, if the
    joined verse scans in the poem's metre family and keeps the usual length."""
    from collections import Counter
    alle = [z for x in strophen for z in x]
    fam = Counter(z.familie for z in alle if z.familie and z.genau >= GENAUIGKEIT)
    if not fam:
        return strophen
    f = fam.most_common(1)[0][0]
    n = statistics.median([z.stellen for z in alle if z.familie == f])
    tol = max(2, round(0.12 * n))
    return [_kurze_in_strophe(x, ar, f, n, tol) for x in strophen]


def _kurze_in_strophe(s, ar, f, n, tol):
    out = list(s)
    i = 0
    while i < len(out):
        z = out[i]
        if z.stellen < 0.6 * n:
            for a, b in ((i - 1, i), (i, i + 1)):
                if a < 0 or b >= len(out) or not out[b].klein:
                    continue
                j = _Zeile(out[a].text + " " + out[b].text, ar)
                if j.familie == f and j.genau >= GENAUIGKEIT and abs(j.stellen - n) <= tol:
                    out[a:b + 1] = [j]
                    i = a
                    break
        i += 1
    return out


MEHR = 0.1                         # the joined version must be this much more verse-like to be taken


def errechnen(text: str, ar) -> str:
    """Layer B: the text with printed lines joined (or an overlong line split) into verses, if that makes the
    poem clearly more verse-like (_wertung); otherwise the text as it is."""
    strophen, s = [], []
    for z in text.split("\n"):
        if z.strip():
            s.append(_Zeile(z, ar))
        elif s:
            strophen.append(s); s = []
    if s:
        strophen.append(s)
    alle = [z for x in strophen for z in x]
    gut = sorted(z.stellen for z in alle if z.familie and z.genau >= GENAUIGKEIT)
    grenze = max(OBERGRENZE_OHNE_MASS, round(1.3 * gut[int(0.9 * (len(gut) - 1))])) if gut else OBERGRENZE_OHNE_MASS
    neu = [_fuegen(x, ar, grenze) for x in strophen]
    if _wertung([z for x in neu for z in x]) < _wertung(alle) + MEHR:
        neu = strophen
    if neu is not strophen:
        neu = _kurze_anfuegen(neu, ar)
    # an overlong line about twice the usual verse that does not scan: split where both halves scan
    from collections import Counter
    flach = [z for x in neu for z in x]
    fam = Counter(z.familie for z in flach if z.familie and z.genau >= GENAUIGKEIT)
    if fam:
        f = fam.most_common(1)[0][0]
        n = statistics.median([z.stellen for z in flach if z.familie == f])
        tol = max(2, round(0.12 * n))
        neu = [[t for z in x for t in ((_teilen(z, n, f, ar) or [z]) if z.familie != f and abs(z.stellen - 2 * n) <= tol else [z])]
               for x in neu]
    return "\n\n".join("\n".join(z.text for z in x) for x in neu)
