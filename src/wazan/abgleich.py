"""Full comparison of two printings of a poem, tolerant of OCR noise.

Two printings of the same poem rarely give the same string once they have
been read by OCR: letters are misread, words split or run together. A plain
word match therefore cannot tell a reprint from a revision. Here the texts
are aligned word by word. A differing stretch counts as a reading error if
its letters still largely agree, if two words differ in a single letter or
one is cut off, or if it holds words the lexicon does not know (OCR debris);
otherwise it
counts as a change of wording. The result is computed, not read: it errs on
both sides and is stored as provisional.
"""
from __future__ import annotations

import csv
import difflib
import json
import re
from functools import lru_cache
from typing import Callable, Dict, Iterable, List, Optional

from wazan import WURZEL
from wazan.corpus_core import text_hash
from wazan.wortfelder import ENDUNGEN

_GLEICH = str.maketrans("ҷҳӯӣғқёў", "чхуигкеу")
OCR_AEHNLICH = 0.7      # letters agreeing in a differing stretch: still the same words, misread
KURZ = 6                # words in a differing stretch up to which every word must be known
RAUSCHEN = 3            # an inserted or dropped stretch of at most this many letters is noise
# share of changed words: the thresholds used for the versions of the hand-made concordance
SCHWELLEN = ((0.0, "wiederabdruck"), (0.4, "ueberarbeitung"), (0.65, "starke_ueberarbeitung"))


def woerter(text: str) -> List[str]:
    """Words for the comparison: lower case, no punctuation, spelling variants levelled."""
    return re.findall(r"[^\W\d_]+", (text or "").lower().translate(_GLEICH))


@lru_cache(maxsize=1)
def lexikon() -> frozenset:
    """The word list of the analyzer (data/tajik_lexicon.json), levelled like the texts."""
    pfad = WURZEL / "data" / "tajik_lexicon.json"
    if not pfad.exists():
        return frozenset()
    return frozenset(w for e in json.loads(pfad.read_text(encoding="utf-8")) for w in woerter(e))


HAEUFIG = 10            # occurrences in the corpus from which on a word outside the lexicon is taken for a word


@lru_cache(maxsize=1)
def _haeufige() -> frozenset:
    """Words (three letters or more) the corpus holds often, from the word index shipped with the app."""
    pfad = WURZEL / "data" / "wortindex" / "formen.tsv"
    zahl: Dict[str, int] = {}
    if pfad.exists():
        with open(pfad, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                w = r["wort"].translate(_GLEICH)
                zahl[w] = zahl.get(w, 0) + int(r["n"])
    return frozenset(w for w, n in zahl.items() if n >= HAEUFIG and len(w) > 2)


@lru_cache(maxsize=1)
def _endungen() -> frozenset:
    return frozenset(e.translate(_GLEICH) for e in ENDUNGEN)


def _ist_endung(rest: str, tiefe: int = 0) -> bool:
    return not rest or (tiefe < 4 and any(rest.startswith(e) and _ist_endung(rest[len(e):], tiefe + 1)
                                          for e in _endungen()))


@lru_cache(maxsize=200_000)
def ist_wort(w: str) -> bool:
    """Whether w (levelled) is a word and not debris of the text recognition: it stands in the lexicon, is an
    inflected form of a word that does (хатоям, ҳаштуми), or is frequent in the corpus."""
    lex = lexikon()
    return (not lex or w in lex or w in _haeufige()
            or any(w[:i] in lex and _ist_endung(w[i:]) for i in range(len(w) - 1, 2, -1)))


def _ein_buchstabe(x: str, y: str) -> bool:
    return len(x) == len(y) and sum(a != b for a, b in zip(x, y)) == 1


def _abgeschnitten(x: str, y: str) -> bool:
    kurz, lang = sorted((x, y), key=len)
    return lang.startswith(kurz) or lang.endswith(kurz)


def _aehnlich(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def _ausrichten(wa: List[str], wb: List[str], bekannt: Optional[Callable[[str], bool]] = None):
    """Align two word lists: the matcher and its stretches as (kind, i1, i2, j1, j2).

    kind: 'gleich' the same words, 'lesung' a difference taken for a reading error of the
    text recognition, 'anders' a change of wording.
    """
    if bekannt is None:
        bekannt = ist_wort

    def lesung(op, i1, i2, j1, j2):
        x, y = "".join(wa[i1:i2]), "".join(wb[j1:j2])
        if op == "replace" and _aehnlich(x, y) >= OCR_AEHNLICH:
            return True                                # misread letters, split or joined words
        if op != "replace" and len(x or y) <= RAUSCHEN:
            return True                                # stray letters
        seg = wa[i1:i2] + wb[j1:j2]
        if i2 - i1 == 1 and j2 - j1 == 1 and (_ein_buchstabe(x, y) or _abgeschnitten(x, y)):
            return True                                # one letter (б/з, о/е) or a cut-off word: not decidable
        # debris of the text recognition; a longer stretch only one printing has (a verse) may hold a rare word
        alle = len(seg) <= (KURZ if op == "replace" else 2)
        return sum(map(bekannt, seg)) < (len(seg) if alle else len(seg) / 2)
    sm = difflib.SequenceMatcher(None, wa, wb, autojunk=False)
    return sm, [("gleich" if op == "equal" else "lesung" if lesung(op, *g) else "anders", *g)
                for op, *g in sm.get_opcodes()]


_JAHR = re.compile(r"\b(1[89]|20)\d\d\b")
_WIDMUNG = re.compile(r"(Ба|Барои|Бахшида ба|Эҳдо ба|Ба ёди|Ба хотираи)\s+[А-ЯЁҒӢҚӮҲҶ]")
RAND = 3                # lines at the start and the end of a text in which a frame line is looked for


def beitext(text: str, namen: Iterable[str] = ()) -> set:
    """Numbers (from 0) of the lines that frame a poem and are no verses: the poet's name, place and date,
    a dedication or a heading in capitals at the edge of the text, notes and lines without a word.

    namen: the names of the poet. Volumes differ in these lines without the poem having been revised.
    """
    zeilen = [z.strip() for z in (text or "").splitlines() if z.strip()]
    teile = {w for n in namen for w in woerter(n)}
    aus = set()
    for i, z in enumerate(zeilen):
        w, vorn, hinten = woerter(z), i < RAND, i >= len(zeilen) - RAND
        if (not w or z.startswith("*") or (z.startswith("(") and z.rstrip(".").endswith(")"))
                or ((vorn or hinten) and w and len(w) <= 3 and teile
                    and all(any(_aehnlich(x, n) >= OCR_AEHNLICH for n in teile) for x in w))
                or (hinten and len(w) <= 5 and _JAHR.search(z))
                or (vorn and len(w) <= 6 and not z.endswith(",") and (_WIDMUNG.match(z) or z.isupper()))):
            aus.add(i)
    return aus if len(aus) < len(zeilen) else set()


def ohne_beitext(text: str, namen: Iterable[str] = ()) -> str:
    """The verses of a text without the lines that frame it (beitext)."""
    zeilen, weg = [z for z in (text or "").splitlines() if z.strip()], beitext(text, namen)
    return "\n".join(z for i, z in enumerate(zeilen) if i not in weg)


def dichternamen(data: Dict, poem: Dict) -> tuple:
    """The names under which the poet of a poem appears in the volumes."""
    a = data.get("authors", {}).get(poem.get("author_id"), {})
    return tuple(n for n in [a.get("name"), *(a.get("name_variants") or [])] if n)


def vergleiche(a: str, b: str, bekannt: Optional[Callable[[str], bool]] = None) -> Dict:
    """Compare text a (earlier printing) with text b (later printing).

    Returns the share of words whose wording changed ('geaendert', 0..1, of the
    longer text), the changed stretches as pairs of (earlier, later) wording,
    the raw word match including reading errors, and the relation derived from
    the share: wiederabdruck (nothing changed), ueberarbeitung,
    starke_ueberarbeitung or neufassung. bekannt(word) says whether a word is
    a word of the language; by default the lexicon decides (no lexicon: every
    word counts as known).
    """
    wa, wb = woerter(a), woerter(b)
    sm, gruppen = _ausrichten(wa, wb, bekannt)
    stellen, n = [], 0
    for art, i1, i2, j1, j2 in gruppen:
        if art == "anders":
            n += max(i2 - i1, j2 - j1)
            stellen.append((" ".join(wa[i1:i2]), " ".join(wb[j1:j2])))
    laenge = max(len(wa), len(wb))
    anteil = min(1.0, n / laenge) if laenge else 0.0
    beziehung = "neufassung"
    for grenze, name in reversed(SCHWELLEN):
        if anteil <= grenze:
            beziehung = name
    return {"geaendert": round(anteil, 3), "woerter_geaendert": n, "stellen": stellen,
            "wortuebereinstimmung": round(sm.ratio(), 2), "beziehung": beziehung}


def kandidaten(texte: Dict[str, str], schwelle: float = 0.5, haeufig: int = 20) -> List[tuple]:
    """Pairs of texts that share much of their wording, whatever their opening.

    texte: id -> text. Compared are runs of three words; runs found in more
    than `haeufig` texts are formulae and are skipped. Returns (id_a, id_b,
    share of the shorter text's runs found in the other), share >= schwelle.
    """
    from collections import Counter, defaultdict
    from itertools import combinations
    folgen, wo = {}, defaultdict(list)
    for k, text in texte.items():
        w = woerter(text)
        folgen[k] = set(zip(w, w[1:], w[2:]))
        for f in folgen[k]:
            wo[f].append(k)
    gemeinsam: Counter = Counter()
    for ks in wo.values():
        if 1 < len(ks) <= haeufig:
            gemeinsam.update(combinations(ks, 2))
    out = []
    for (a, b), n in gemeinsam.items():
        kurz = min(len(folgen[a]), len(folgen[b]))
        if kurz >= 6 and n / kurz >= schwelle:
            out.append((a, b, round(n / kurz, 2)))
    return sorted(out, key=lambda x: -x[2])


FELDER = ("beziehung", "geaendert", "wortuebereinstimmung", "stellen", "entschieden", "text",
          "text_sha256", "verglichen_mit")


def beleg_vergleichen(poem: Dict, beleg: Dict, text: str, namen: Iterable[str] = ()) -> Dict:
    """Compare a later printing with the poem's own text and note the result at its attestation.

    The corpus keeps a reprint as an attestation without its wording. Whoever builds a corpus
    passes the text of the later printing here; the attestation then carries the relation,
    the share of changed words, up to twelve changed stretches, the text itself (local, never
    exported) and entschieden: False, since the result is computed and not read. text_sha256 is the
    hash of this printing, verglichen_mit the hash of the poem text it was compared with: if the poem
    is corrected later, the two no longer agree and the comparison is due again (beleg_veraltet).
    A relation decided by a reading is kept. Lines that only frame the poem (beitext, namen: names of
    the poet) do not count for the relation.
    """
    r = vergleiche(ohne_beitext(poem.get("text", ""), namen), ohne_beitext(text, namen))
    if beleg.get("entschieden"):
        r["beziehung"] = beleg["beziehung"]
    beleg.update({"beziehung": r["beziehung"], "geaendert": r["geaendert"],
                  "wortuebereinstimmung": r["wortuebereinstimmung"], "stellen": r["stellen"][:12],
                  "entschieden": bool(beleg.get("entschieden")), "text": text,
                  "text_sha256": text_hash(text), "verglichen_mit": text_hash(poem.get("text", ""))})
    return r


def beleg_veraltet(poem: Dict, beleg: Dict) -> bool:
    """Whether a printing with its own wording was compared with another state of the poem's text."""
    return bool(beleg.get("text")) and beleg.get("verglichen_mit") != text_hash(poem.get("text", ""))


def fassungen_suchen(data: Dict, schwelle: float = 0.5) -> List[tuple]:
    """Link poems of one author in different works that share much of their wording.

    Finds what a comparison of openings misses. Each pair is linked in both poems under
    'fassungen' with quelle 'vollabgleich' and entschieden: False; the same wording gives the
    relation 'wiederabdruck', so that the later poem is not counted as a first printing.
    Earlier links of this function are replaced; poems with links from another source (a
    hand-made concordance) are left alone. Returns (earlier id, later id, relation).
    """
    werke = data.get("works", {})
    for p in data.get("poems", []):
        if p.get("fassungen"):
            p["fassungen"] = [v for v in p["fassungen"] if v.get("quelle") != "vollabgleich"]
            if not p["fassungen"]:
                del p["fassungen"]
    gedichte = {p["id"]: p for p in data.get("poems", [])}

    def jahr(p):
        w = werke.get(p["work_id"], {})
        return w.get("publication_year") or w.get("composition_year") or 0
    out = []
    frei = {k: p["text"] for k, p in gedichte.items() if not p.get("fassungen")}
    for ia, ib, _ in kandidaten(frei, schwelle):
        a, b = sorted((gedichte[ia], gedichte[ib]), key=lambda p: (jahr(p), p["id"]))
        if a["work_id"] == b["work_id"] or a.get("author_id") != b.get("author_id"):
            continue
        r = vergleiche(a["text"], b["text"])
        for x, y in ((a, b), (b, a)):
            x.setdefault("fassungen", []).append({
                "poem_id": y["id"], "werk": werke.get(y["work_id"], {}).get("title", ""),
                "beziehung": r["beziehung"], "entschieden": False,
                "wortuebereinstimmung": r["wortuebereinstimmung"], "geaendert": r["geaendert"],
                "quelle": "vollabgleich"})
        out.append((a["id"], b["id"], r["beziehung"]))
    return out
