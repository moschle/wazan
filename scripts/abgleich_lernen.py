#!/usr/bin/env python3
"""Fits data/abgleich_gewichte.json for the learned metre matching (src/wazan/lernabgleich.py).

    python scripts/abgleich_lernen.py PARSTRANSLIT GANJOOR

PARSTRANSLIT and GANJOOR as for scripts/pruefung/goldmenge_bauen.py (clones of ParsTranslit and of the
Ganjoor export). Training material: the Tajik hemistichs whose Persian spelling Ganjoor names a metre
for, without the poems of the gold set data/goldmenge (kept for measuring), at most 1,500 per metre;
prose stretches of 10-15 vowels from ParsTranslit prose_parts, without the gold set's prose.
Every line is weighed by the analyzer as it stands (symbols L, S, u, a, o, X) and aligned with the best
pattern of its Ganjoor metre family. Fitted, with add-one smoothing:
  emission   P(position of the metre | symbol): how often a symbol stands on a long or short position,
             and how often an optional overlength 'o' is left out
  null       P(symbol) in prose: the model of symbols outside verse
  prior      share of Ganjoor poems per metre family (weighted by prior_gewicht, chosen on held-out lines)
  schwelle   log-likelihood ratio per syllable a metre must reach: the strictest value at which the
             held-out fifth of the training poems is still recognised as often as by the 85 % rule
The same inputs give the same file."""
import collections
import json
import logging
import math
import random
import re
import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W / "src"))
sys.path.insert(0, str(W / "scripts" / "pruefung"))
logging.disable(logging.WARNING)
from goldmenge_bauen import VOKALE, ganjoor_verzeichnis, muster, norm  # noqa: E402
from wazan.analyzer import AruzMeterAnalyzer  # noqa: E402
from wazan.persian_meters import MUSTER, _passung, aufloesen, bestes_metrum, grundmass  # noqa: E402

PRO_MASS, N_PROSA = 1500, 1500


def familie(m):
    for nm, p in MUSTER:
        if len(p) == len(m) and p[:-1] == m[:-1]:
            return grundmass(nm)
    return None


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    pt, gj = Path(sys.argv[1]), Path(sys.argv[2])
    roh = pt / "data" / "raw"
    gold_url, gold_text = set(), set()
    for f in sorted((W / "data" / "goldmenge").glob("*.tsv")):
        zeilen = f.read_text(encoding="utf-8").splitlines()
        kopf = zeilen[0].split("\t")
        for z in zeilen[1:]:
            t = dict(zip(kopf, z.split("\t")))
            gold_text.add(t["text"])
            if "ganjoor" in t:
                gold_url.add(t["ganjoor"].replace("https://ganjoor.net", ""))
    idx = ganjoor_verzeichnis(gj)
    gedichte = collections.Counter()
    gesehen = set()
    for _, url, r in sorted(idx.values()):
        if url not in gesehen:
            gesehen.add(url)
            m = muster(r)
            if m and familie(m):
                gedichte[familie(m)] += 1
    verse, doppelt = [], set()
    for f in ("stibiumghost_updated/poetry_parts.tsv", "shahnameh/shahnameh.tsv", "masnavi/masnavi.tsv"):
        for z in (roh / f).read_text(encoding="utf-8").splitlines():
            t = z.split("\t")
            if len(t) < 2 or not t[0].strip():
                continue
            k = norm(t[1])
            if k not in idx or t[0].strip() in doppelt or t[0].strip() in gold_text:
                continue
            _, url, r = idx[k]
            m = muster(r)
            if url in gold_url or not m or not familie(m):
                continue
            doppelt.add(t[0].strip())
            verse.append((url, r, m, t[0].strip()))
    random.Random(11).shuffle(verse)
    je, wahl = collections.Counter(), []
    for v in verse:
        if je[v[1]] < PRO_MASS:
            je[v[1]] += 1
            wahl.append(v)
    a = AruzMeterAnalyzer()

    def symbole(text):
        a.analyze_meter(text)
        return tuple(a._letzte_symbole or ())
    daten = [(url, m, symbole(t)) for url, _, m, t in wahl]
    daten = [d for d in daten if d[2]]
    saetze = [z.split("\t")[0] for z in (roh / "stibiumghost_updated" / "prose_parts.tsv").read_text(
        encoding="utf-8").splitlines()]
    random.Random(99).shuffle(saetze)
    prosa = []
    for s in saetze:
        stueck, k = [], 0
        for w in re.sub(r"[^\w\s-]", "", s).split():
            if w.isdigit():
                stueck, k = [], 0
                continue
            stueck.append(w)
            k += sum(c in VOKALE for c in w.lower())
            if k >= 10:
                if k <= 15 and " ".join(stueck) not in gold_text:
                    prosa.append(" ".join(stueck))
                stueck, k = [], 0
        if len(prosa) >= N_PROSA:
            break
    p_sym = [s for s in (symbole(t) for t in prosa) if s]

    urls = sorted({d[0] for d in daten})
    random.Random(3).shuffle(urls)
    dev_urls = set(urls[:len(urls) // 5])
    lern = [d for d in daten if d[0] not in dev_urls]
    dev = [d for d in daten if d[0] in dev_urls]

    zaehl = collections.Counter()
    for _, m, sym in lern:
        fam = familie(m)
        varianten = [m] + [p for nm, p in MUSTER if grundmass(nm) == fam]
        beste = max(varianten, key=lambda p: (_passung(sym, p) or -1) / len(p))
        lesung = aufloesen(sym, beste, mit_soll=True)
        for s, (_, soll) in zip(sym, lesung or []):
            zaehl[(s, soll or "skip")] += 1
    emission = {}
    for s in "LSuao":
        ziele = ("L", "S", "skip") if s == "o" else ("L", "S")
        n = sum(zaehl[(s, z)] for z in ziele) + len(ziele)
        for z in ziele:
            emission[f"{s}>{z}"] = round(math.log((zaehl[(s, z)] + 1) / n), 6)
    rand = collections.Counter(s for sym in p_sym for s in sym if s != "X")
    null = {s: round(math.log((rand[s] + 1) / (sum(rand.values()) + 5)), 6) for s in "LSuao"}
    gesamt = sum(gedichte.values())
    prior = {f: round(math.log((c + 1) / (gesamt + len(gedichte))), 6) for f, c in sorted(gedichte.items())}
    out = {"beschreibung": "Gewichte des lernenden Abgleichs (src/wazan/lernabgleich.py), gebaut mit "
                           "scripts/abgleich_lernen.py aus ParsTranslit (MIT) und dem Ganjoor-Export; "
                           "die Gedichte der Goldmenge sind ausgelassen.",
           "emission": emission, "null": null, "prior": prior,
           "prior_rest": round(math.log(1 / (gesamt + len(gedichte))), 6),
           "prior_gewicht": 0.0, "schwelle": 0.0, "spanne": 1.0,
           "lernzeilen": len(lern), "pruefzeilen": len(dev), "prosa": len(p_sym)}
    datei = W / "data" / "abgleich_gewichte.json"
    import wazan.lernabgleich as la

    def setzen(**k):
        out.update(k)
        datei.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        la._G = None

    alt = sum(1 for _, m, s in dev if (lambda r: r[0] and r[1] >= 0.85 and grundmass(r[0]) == familie(m))(
        bestes_metrum(s))) / len(dev)
    alt_prosa = sum(1 for s in p_sym if bestes_metrum(s)[1] >= 0.85) / len(p_sym)
    ergebnis = []
    for w in (0.0, 0.5, 1.0):
        for t in [x / 20 for x in range(0, 21)]:
            setzen(prior_gewicht=w, schwelle=t)
            richtig = sum(1 for _, m, s in dev if (lambda r: r[0] and grundmass(r[0]) == familie(m))(
                la.bestes_metrum(s))) / len(dev)
            fp = sum(1 for s in p_sym if la.bestes_metrum(s)[0]) / len(p_sym)
            ergebnis.append((w, t, richtig, fp))
    ok = [e for e in ergebnis if e[2] >= alt]
    w, t, richtig, fp = max(ok, key=lambda e: (e[1], e[2]))   # strictest threshold that keeps verse
    verse_v = sorted(((la.loglik(s, m) or 0) - la._null(s)) / len(s) for _, m, s in dev
                     if la.loglik(s, m) is not None)
    spanne = round(max(0.1, verse_v[int(0.9 * len(verse_v))] - t), 4)
    setzen(prior_gewicht=w, schwelle=t, spanne=spanne,
           pruefung={"regel_85": {"vers_richtig": round(alt, 4), "prosa_mit_mass": round(alt_prosa, 4)},
                     "gelernt": {"vers_richtig": round(richtig, 4), "prosa_mit_mass": round(fp, 4)}})
    print(f"Prüfteil: 85-%-Regel {alt:.1%} Verse richtig, {alt_prosa:.1%} Prosa mit Maß; "
          f"gelernt (Gewicht {w}, Schwelle {t}) {richtig:.1%} und {fp:.1%}")


if __name__ == "__main__":
    main()
