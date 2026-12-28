"""Learned metre matching: probabilities instead of a fixed tolerance.

Default (TPA_LERNABGLEICH=wahl): the 85 % rule decides whether a line has a metre, and `ordnen`
chooses among the accepted patterns. TPA_LERNABGLEICH=streng lets `bewerten` also decide
acceptance (experimental: on the corpus it takes the metre from short bound poems).
TPA_LERNABGLEICH=0 restores the rule alone.

The rule-based match (persian_meters.bestes_metrum) counts hits per position: 1 for a hit, 0.9 for an
open i/u, 0 for a miss, and accepts a metre at 85 %. Here every symbol of the weighing has a learned
probability of standing on a long or a short position of the metre, e.g. how often an 'S' turns out
long in real verse, or how often an optional overlength ('o') is left out. These probabilities, a
prior over metre families and a model of symbols outside verse come from data/abgleich_gewichte.json,
which scripts/abgleich_lernen.py fits on about 23,000 classical hemistichs whose metre Ganjoor names
(the poems of the gold set data/goldmenge are left out).

For a line, every pattern gets the log-probability of its best alignment with the symbols (same
dynamic programming as aufloesen); a metre is accepted when its alignment beats the model of symbols
outside verse by at least `schwelle` per syllable (log-likelihood ratio). The threshold is fitted so
that verse is recognised at least as often as by the 85 % rule, with fewer chance matches in prose.
The result is mapped onto the old accuracy scale (accepted = 0.85 and above), so the rest of the
analysis (basic measure of a poem, alternatives) is unchanged.

Prior (since 18 Dec 2026): the share of verse lines per metre family in P3R (1.34 million couplets
from Ganjoor, data/abgleich_prior_vers.json, built by scripts/abgleich_prior_vers.py) replaces the
share of poems from abgleich_gewichte.json. A line is a line: counted by poems, the four-line rubāʿī
weighed five times as much as by lines and won ties it should lose. TPA_PRIOR=gedichte restores the
share of poems."""
import os
import json
from functools import lru_cache
from pathlib import Path

from wazan.persian_meters import MUSTER, _bayt, _passung, grundmass, zaesur

_DATEI = Path(__file__).resolve().parents[2] / "data" / "abgleich_gewichte.json"
_G = None


def gewichte():
    global _G
    if _G is None:
        g = json.loads(_DATEI.read_text(encoding="utf-8"))
        g["emission"] = {tuple(k.split(">")): v for k, v in g["emission"].items()}
        # l, s: an open syllable that the vowel-length lexicon calls long or short (TPA_LAENGEN=weich)
        g["emission"].update({tuple(k.split(">")): v for k, v in g.get("emission_lexikon", {}).items()})
        vers = _DATEI.with_name("abgleich_prior_vers.json")
        if os.environ.get("TPA_PRIOR") != "gedichte" and vers.exists():
            g["prior"] = json.loads(vers.read_text(encoding="utf-8"))["prior"]
        _G = g
    return _G


def loglik(silben, m):
    """Best log-probability of the symbols under pattern m, or None if they cannot be aligned."""
    e = gewichte()["emission"]
    silben, n, k = tuple(silben), len(silben), len(m)
    z = zaesur(m)

    @lru_cache(maxsize=None)
    def f(i, j):
        if j == k:
            return 0.0 if all(x == "o" for x in silben[i:]) else None
        if i == n:
            return None
        s, best = silben[i], None
        if s == "o" or (z and j == z and s == "S" and i and silben[i - 1] == "L"):
            r = f(i + 1, j)
            if r is not None:
                best = r + e[("o", "skip")]
        sc = 0.0 if (j == k - 1 or s == "X") else e.get((s, m[j])) or e[("u", m[j])]
        r = f(i + 1, j + 1)
        if r is not None and (best is None or r + sc > best):
            best = r + sc
        return best
    return f(0, 0)


def _null(silben):
    p = gewichte()["null"]
    return sum(p.get(s, p["u"]) for s in silben if s != "X")


# A rubāʿī hemistich has 13 positions when no pair of shorts is drawn together and loses one with every
# contraction. Among the hemistichs of the development share that wazan read as rubāʿī, the forms of 13
# and 12 positions were right 1,373 times and wrong 49 times, the form of 11 positions 81 against 71,
# the form of 10 positions 2 against 63: the short forms mostly belong to another metre of 10 or 11
# syllables. Log share of the forms among true rubāʿī lines, weight TPA_RUBAI_LAENGE (0 switches it off).
_RUBAI_LAENGE = {13: 0.0, 12: 0.0, 11: -2.1, 10: -5.8}
_RUBAI_GEWICHT = float(os.environ.get("TPA_RUBAI_LAENGE", "1"))


def _rubai_laenge(name, m):
    if not _RUBAI_GEWICHT or not name.startswith("rub"):
        return 0.0
    return _RUBAI_GEWICHT * _RUBAI_LAENGE.get(len(m), -5.8)


def _werte(silben, namen=None):
    """{name: (score, ratio)} of the patterns that can be aligned with the symbols."""
    g = gewichte()
    silben = tuple(silben)
    fest = sum(1 for x in silben if x != "o")
    opt = len(silben) - fest
    null = _null(silben)
    beste = {}
    for name, m in MUSTER:
        if namen is not None and name not in namen:
            continue
        if not fest - (1 if zaesur(m) else 0) <= len(m) <= fest + opt:
            continue
        ll = loglik(silben, m)
        if ll is None:
            continue
        verhaeltnis = (ll - null) / len(silben)
        wert = verhaeltnis + (g["prior_gewicht"] * g["prior"].get(grundmass(name), g["prior_rest"])
                              + _rubai_laenge(name, m)) / len(silben)
        if name not in beste or wert > beste[name][0]:
            beste[name] = (wert, verhaeltnis)
    return beste


def bewerten(silben):
    """[(name, accuracy)] of all accepted metres, best first; accuracy >= 0.85 means accepted."""
    g = gewichte()
    if not silben:
        return []
    beste = {n: wv for n, wv in _werte(silben).items() if wv[1] >= g["schwelle"]}
    return [(n, round(min(1.0, 0.85 + 0.15 * (v - g["schwelle"]) / g["spanne"]), 4))
            for n, (w, v) in sorted(beste.items(), key=lambda x: -x[1][0])]


def ordnen(silben, kandidaten):
    """The rule's accepted candidates [(name, accuracy)], reordered by the learned score.

    Acceptance stays with the 85 % rule; the learned model only decides which of the accepted
    patterns fits best (default, TPA_LERNABGLEICH=wahl)."""
    if len(kandidaten) < 2:
        return list(kandidaten)
    w = _werte(silben, {n for n, _ in kandidaten})
    return sorted(kandidaten, key=lambda k: -w.get(k[0], (float("-inf"),))[0])


def bestes_metrum(silben):
    """(name, accuracy) of the best accepted metre, or (None, 0.0)."""
    r = bewerten(silben)
    return r[0] if r else (None, 0.0)


# Fit of a whole poem. The 85 % rule asks line by line; in prose cut to verse length 40 % of the lines often
# reach some metre by chance. Such lines need many unlikely syllables, so their learned log-probability
# per fixed syllable is low. A line that does not carry the poem's basic measure counts _ZEILE_OHNE.
_ZEILE_OHNE = -1.5


def passung_zeile(silben, basis):
    """Learned log-probability per fixed syllable of the best pattern of the basic measure `basis`
    (one hemistich, or a whole bayt in one line); _ZEILE_OHNE without a pattern at 85 %; None for a
    line of fewer than three fixed syllables."""
    silben = tuple(silben)
    fest = sum(x not in "oX" for x in silben)
    if fest < 3:
        return None
    werte = []
    roh = tuple("u" if x in "ls" else x for x in silben)   # the rule knows no lexicon lengths
    for name, m in MUSTER:
        if grundmass(name) != basis:
            continue
        r = _passung(roh, m)
        if r is not None and r / len(m) >= 0.85:
            werte.append(loglik(silben, m))
        elif len(silben) >= 16 and (_bayt(roh, m) or 0) >= 0.85:
            for i in range(len(m) - 1, min(len(silben) - len(m) + 2, len(m) + 4)):
                a, b = loglik(silben[:i], m), loglik(silben[i:], m)
                if a is not None and b is not None:
                    werte.append(a + b)
    werte = [w / fest for w in werte if w is not None]
    return max(_ZEILE_OHNE, max(werte)) if werte else _ZEILE_OHNE


def _zwei_laengen(laengen):
    """True if two line lengths at least three syllables apart (each ±1) cover nine lines in ten and both
    occur more than once: stanzas with a refrain or closing lines of their own length."""
    beste = 0
    for a in set(laengen):
        for b in set(laengen):
            if b - a >= 3:
                kurz, lang = (sum(abs(n - x) <= 1 for n in laengen) for x in (a, b))
                if min(kurz, lang) >= 2:
                    beste = max(beste, kurz + lang)
    return beste >= 0.9 * len(laengen)


def passung_gedicht(zeilen, basis):
    """Mean of passung_zeile over the lines of a poem (symbols L, S, u, a, o, X), None without lines.

    In a poem of two line lengths, lines without the measure whose length differs from that of the measure
    (refrains) are left out, if at least five lines carry the measure and fit it well (mean ≥ −0.5)."""
    paare = [(sum(x not in "oX" for x in z), passung_zeile(z, basis)) for z in zeilen]
    paare = [(n, w) for n, w in paare if w is not None]
    if not paare:
        return None
    treffer = [(n, w) for n, w in paare if w > _ZEILE_OHNE]
    if len(treffer) >= 5 and sum(w for _, w in treffer) / len(treffer) >= -0.5 and _zwei_laengen([n for n, _ in paare]):
        mitte = sorted(n for n, _ in treffer)[len(treffer) // 2]
        paare = [(n, w) for n, w in paare if w > _ZEILE_OHNE or 0.8 * mitte <= n <= 1.25 * mitte]
    return sum(w for _, w in paare) / len(paare)
