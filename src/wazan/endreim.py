"""End rhyme as a feature of a poem (decided 18 Dec 2026: rhyme does not change the classification free
or bound, which follows the metre alone; it is reported beside it, and free-verse shares are also given
in the reading 'free = no metre and no continuous end rhyme').

The rule, as measured on the corpus on 18 Dec 2026:
  lines      non-empty printed lines; a line that begins with a lowercase letter is joined to the line
             before (stepped lines).
  radīf      a closing word group of 1 to 3 words that ends at least half of the lines (or of the even
             lines, the ends of the bayts), at least twice, is cut off before rhymes are compared.
  rhyme key  from the last vowel of the last word to its end; if that is a single vowel (open syllable),
             with the consonant before it.
  share      'partner': share of lines with a line of the same key among the three lines before or after
             (couplets, cross rhyme, stanza rhyme); 'mono': share of the even lines carrying the most
             frequent key among them (monorhyme of ghazal and qasida).
  class      continuous: partner or mono >= 0.8; partial: >= 0.6; none: below; None under 4 lines.
Known limits (measured 18 Dec 2026): chance rhymes are rare (1 of 1,643 poems with shuffled line ends
reach 0.8), but grammatical endings alone (-ад, -ам, -ид) count as rhyme, so about a quarter of the free
poems classed 'continuous' are doubtful; and the rule finds continuous rhyme in only 63 % of bound poems
(hemistichs printed as lines, stepped lines, OCR), so it misses rhymes more often than it invents them."""
import re
from collections import Counter
from typing import Dict, List, Optional

VOKALE = set("аеиоуэӣӯяюё")
STRENG, LOCKER = 0.8, 0.6


def zeilen(text: str) -> List[str]:
    from wazan.analyzer import angleichen
    out: List[str] = []
    for z in angleichen(text or "").splitlines():
        z = re.sub(r"[^\w\s-]", " ", z).strip()
        if not z:
            continue
        from wazan.versgliederung import aktiv
        if out and z[0].isalpha() and z[0].islower() and not aktiv():
            out[-1] += " " + z
        else:
            out.append(z)
    return [z.lower() for z in out]


def _radif(enden: List[str]) -> Optional[str]:
    for n in (3, 2, 1):
        c = Counter(" ".join(e.split()[-n:]) for e in enden if len(e.split()) > n)
        if c:
            k, m = c.most_common(1)[0]
            if m >= max(2, 0.5 * len(enden)):
                return k
    return None


def schluessel(zeile: str, radif: Optional[str] = None) -> str:
    if radif and zeile.endswith(" " + radif):
        zeile = zeile[: -len(radif)].strip()
    w = zeile.split()[-1] if zeile.split() else ""
    pos = max((i for i, ch in enumerate(w) if ch in VOKALE), default=-1)
    if pos < 0:
        return w[-2:]
    k = w[pos:]
    return w[pos - 1:] if len(k) == 1 and pos > 0 else k


def endreim(text: str) -> Dict:
    """{'class': 'continuous'|'partial'|'none'|None, 'form': 'monorhyme'|'partner'|None,
    'share': max of the two shares, 'partner': ..., 'mono': ..., 'radif': bool}."""
    zs = zeilen(text)
    if len(zs) < 4:
        return {"class": None, "form": None, "share": None, "partner": None, "mono": None, "radif": None}
    rad = _radif(zs) or _radif(zs[1::2])
    ks = [schluessel(z, rad) for z in zs]
    partner = sum(any(ks[j] == ks[i] for j in range(max(0, i - 3), min(len(ks), i + 4)) if j != i)
                  for i in range(len(ks))) / len(ks)
    gerade = ks[1::2]
    mono = Counter(gerade).most_common(1)[0][1] / len(gerade)
    anteil = max(partner, mono)
    klasse = "continuous" if anteil >= STRENG else "partial" if anteil >= LOCKER else "none"
    form = None if klasse == "none" else ("monorhyme" if mono >= partner else "partner")
    return {"class": klasse, "form": form, "share": round(anteil, 2), "partner": round(partner, 2),
            "mono": round(mono, 2), "radif": rad is not None}
