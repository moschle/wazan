#!/usr/bin/env python3
"""Builds data/vokallaengen.json: the length of и, у, е and э in Tajik words, read off their Persian spelling.

    python scripts/vokallaengen_bauen.py PARSTRANSLIT [--ohne-modell]

PARSTRANSLIT is a clone of https://github.com/merchantrayyan/ParsTranslit (Merchant & Tang 2026, MIT).
Tajik Cyrillic writes ī and ū as и and у, like short i and u, and е also stands for short i (меҳр).
Persian script writes long vowels as letters (ی, و) and short ones not at all. For every Tajik-Persian
word pair the two spellings are aligned letter by letter; an и/у/е/э that meets ی or و is long, one that
meets nothing is short. Sources, in this order:
  1. the word list and the aligned lines of poetry, blogs (ParsTranslit data/raw: stibiumghost_updated
     words.tsv and poetry_parts.tsv, blogs/*.tsv); lines of the Shahnameh and the Masnavi are left out,
     because they are the public test set (scripts/pruefung/klassiker_pruefen.py), and so are the lines
     of the gold set data/goldmenge/ (scripts/pruefung/goldmenge_pruefen.py);
  2. for the words of data/tajik_lexicon.json still missing: the ParsTranslit model (ct2_tgfa, needs
     `pip install ctranslate2`); its word-final и/у are not used (the model writes the iżāfa).
A word enters with one sign per и/у/е/э: L long, S short, ? undecided (sources disagree, or ху + خو,
which the spelling does not decide: xwad vs xūb). Word-final и/у are always left to the metre in the
analyzer (iżāfa, conjunction, ту, чу)."""
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

W = Path(__file__).resolve().parent.parent
VOKALE = "иуеэ"
FA_LET = "آابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهیيكةأإؤئءى"
K = {"б": "ب", "п": "پ", "т": "تط", "ҷ": "ج", "ч": "چ", "х": "خ", "д": "د", "р": "ر", "з": "زذضظ", "ж": "ژ",
     "с": "سصث", "ш": "ش", "ғ": "غق", "ф": "ف", "қ": "قغ", "к": "ک", "г": "گ", "л": "ل", "м": "م", "н": "ن",
     "в": "و", "ҳ": "هح", "й": "یئ", "ъ": "عءئأؤ"}
INF = float("inf")


def woerter_tg(s):
    s = unicodedata.normalize("NFC", s.lower())
    return re.findall(r"[а-яёӣӯҳқғҷъ]+(?:-[а-яёӣӯҳқғҷъ]+)*", s)


def woerter_fa(s):
    s = s.replace("\u200c", "").replace("ي", "ی").replace("ك", "ک").replace("ى", "ی").replace("ة", "ه")
    s = re.sub("[\u064b-\u065f\u0670]", "", s)
    return re.findall(f"[{FA_LET}]+", s)


def ausrichten(tg, fa):
    """Cheapest alignment of the two spellings; {index in tg: 'L'|'S'} for и/у/е/э, None if too costly."""
    n, m = len(tg), len(fa)
    D = [[INF] * (m + 1) for _ in range(n + 1)]
    B = [[None] * (m + 1) for _ in range(n + 1)]
    D[0][0] = 0
    for i in range(n + 1):
        for j in range(m + 1):
            d = D[i][j]
            if d == INF:
                continue

            def go(i2, j2, kosten, art):
                if i2 <= n and j2 <= m and d + kosten < D[i2][j2]:
                    D[i2][j2], B[i2][j2] = d + kosten, (i, j, art)

            if j < m:
                go(i, j + 1, 1.0, "fa")                  # silent Persian letter (و in خوا, ع, ه)
            if i == n:
                continue
            c, anf, ende = tg[i], i == 0, i == n - 1
            f = fa[j] if j < m else "#"
            f2 = fa[j + 1] if j + 1 < m else "#"
            if c in K:
                if f in K[c]:
                    go(i + 1, j + 1, 0, "k")
                if c == "ъ":
                    go(i + 1, j, 0.3, "k")
                go(i + 1, j, 1.5, "tg")
            elif c in "аиуэе":
                if anf and f in "اعآ":
                    go(i + 1, j + 1, 0, "S")              # vowel carrier at the word start
                else:
                    go(i + 1, j, 0, "S")                  # short vowel: not written
                if c == "а" and ende and f == "ه":
                    go(i + 1, j + 1, 0, "S")
                if c == "а" and not anf and f in "عا":
                    go(i + 1, j + 1, 0.2, "S")
                if c in "иеэ" and f == "ی" and not (c == "э" and anf):
                    go(i + 1, j + 1, 0, "L")
                if c in "иеэ" and anf and f == "ا" and f2 == "ی":
                    go(i + 1, j + 2, 0, "L")
                if c == "у" and f == "و":
                    # خو: و is a silent w (хуш, хурд), not a length
                    go(i + 1, j + 1, 1.2 if (i and tg[i - 1] == "х" and j and fa[j - 1] == "خ") else 0, "L")
                if c == "у" and anf and f == "ا" and f2 == "و":
                    go(i + 1, j + 2, 0, "L")
                if c == "э" and f in "اع":
                    go(i + 1, j + 1, 0, "S")
                if c == "е" and ende and f == "ه":
                    go(i + 1, j + 1, 0, "S")
            elif c == "о":
                if f in "اآی":
                    go(i + 1, j + 1, 0, "L")
                if f == "و":
                    go(i + 1, j + 1, 0.5, "L")
                go(i + 1, j, 1.0, "L")
            elif c in "ӣӯ":
                if f == ("ی" if c == "ӣ" else "و"):
                    go(i + 1, j + 1, 0, "L")
                if anf and f == "ا" and f2 == ("ی" if c == "ӣ" else "و"):
                    go(i + 1, j + 2, 0, "L")
            elif c in "яюё":
                if f in "یئ":
                    go(i + 1, j + 1, 0, "j")
                    if f2 in "او":
                        go(i + 1, j + 2, 0, "j")
                if anf and f == "ا" and f2 == "ی":
                    go(i + 1, j + 2, 0, "j")
            elif c == "-":
                go(i + 1, j, 0, "k")
            else:
                go(i + 1, j, 2, "tg")
    if D[n][m] > 2.0:
        return None
    out, i, j = {}, n, m
    while (i, j) != (0, 0):
        pi, pj, art = B[i][j]
        if i != pi and tg[pi] in VOKALE and art in ("L", "S"):
            out[pi] = art
        i, j = pi, pj
    return out


def paare_aus(dateien, ohne):
    test = set()
    for f in ohne:
        for z in f.read_text(encoding="utf-8").splitlines():
            # gold set files carry the Tajik line in their last column
            test.add(" ".join(woerter_tg(z.split("\t")[-1 if f.parent.name in ("goldmenge", "goldmenge_halteteil") else 0])))
    paare = Counter()
    for f in dateien:
        liste = f.name == "words.tsv"
        for z in f.read_text(encoding="utf-8").splitlines():
            if "\t" not in z:
                continue
            tg, fa = z.split("\t")[:2]
            a = woerter_tg(tg)
            if " ".join(a) in test:
                continue
            b = woerter_fa(fa.replace(" ", "") if liste else fa)
            if len(a) == len(b) and (not liste or len(a) == 1):
                for x, y in zip(a, b):
                    paare[(x, y)] += 1
    return paare


def lexikon(paare, auslaut_offen=False):
    stimmen = defaultdict(lambda: defaultdict(Counter))
    for (tg, fa), k in paare.items():
        if not any(c in VOKALE for c in tg):
            continue
        r = ausrichten(tg, fa)
        if r is None:
            continue
        for i, v in r.items():
            if tg[i] == "у" and i and tg[i - 1] == "х" and "خو" in fa:
                v = "?"
            stimmen[tg][i][v] += k
    lex = {}
    for w, pos in stimmen.items():
        z = ""
        for i, c in enumerate(w):
            if c not in VOKALE:
                continue
            st = pos.get(i)
            if not st:
                z += "?"
                continue
            v, k = st.most_common(1)[0]
            z += v if v != "?" and k / sum(st.values()) >= 0.75 else "?"
        if auslaut_offen and w[-1] in "иу":
            z = z[:-1] + "?"
        if z.strip("?"):
            lex[w] = z
    return lex


def modell_paare(woerter, ordner):
    import ctranslate2
    tr = ctranslate2.Translator(str(ordner / "inference" / "ct2_tgfa"), inter_threads=4)
    paare = Counter()
    for i in range(0, len(woerter), 256):
        teil = woerter[i:i + 256]
        for w, r in zip(teil, tr.translate_batch([list(f"@{w}$") for w in teil], beam_size=3)):
            fa = woerter_fa("".join(t for t in r.hypotheses[0] if t not in "@$_"))
            if len(fa) == 1:
                paare[(w, fa[0])] += 1
    return paare


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    pt = Path(sys.argv[1])
    roh = pt / "data" / "raw"
    dateien = [roh / "stibiumghost_updated" / "words.tsv", roh / "stibiumghost_updated" / "poetry_parts.tsv",
               *sorted((roh / "blogs").glob("*.tsv"))]
    ohne = [roh / "shahnameh" / "shahnameh.tsv", roh / "masnavi" / "masnavi.tsv",
            *sorted((W / "data" / "goldmenge").glob("*.tsv")),
            *sorted((W / "data" / "goldmenge_halteteil").glob("*.tsv"))]
    lex = lexikon(paare_aus(dateien, ohne))
    n_text = len(lex)
    if "--ohne-modell" not in sys.argv:
        bekannt = json.loads((W / "data" / "tajik_lexicon.json").read_text(encoding="utf-8"))
        fehlt = sorted({w.lower() for w in bekannt if w.isalpha() and any(c in VOKALE for c in w.lower())} - set(lex))
        for w, z in lexikon(modell_paare(fehlt, pt), auslaut_offen=True).items():
            lex.setdefault(w, z)
    aus = {"beschreibung": "Länge von и, у, е, э je Wort (L lang, S kurz, ? offen), aus der persischen Schreibung; "
                           "gebaut mit scripts/vokallaengen_bauen.py aus ParsTranslit (Merchant & Tang 2026, MIT).",
           "woerter_aus_texten": n_text, "woerter_aus_modell": len(lex) - n_text,
           "woerter": dict(sorted(lex.items()))}
    (W / "data" / "vokallaengen.json").write_text(json.dumps(aus, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(lex)} Wörter ({n_text} aus Texten, {len(lex) - n_text} aus dem Modell)")


if __name__ == "__main__":
    main()
