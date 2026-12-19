"""goldmenge_pruefen.py [AUSGABE.json] [--gegen STAND.json] [--menge ORDNER] -- measure wazan on the public gold set.

Reads data/goldmenge/ (built by goldmenge_bauen.py from ParsTranslit and the Ganjoor export) and reports:
  Halbverse  correct basic measure (best metre >= 0.85 in the family of the Ganjoor metre), any metre,
             'scansion fits': the syllable symbols reach >= 0.85 against the Ganjoor pattern or one of
             its usual variants (the patterns of the same family in wazan's list),
             'catalogue': the Ganjoor pattern is in wazan's metre list; per metre and per poet
  Silben     under the best of those patterns: share of the syllables the weighing fixed (L, S) that the
             metre confirms, and share left open (u, o)
  Gedichte   8-line pseudo-poems: status identified, with the right basic measure
  Prosa      null model: prose stretches with some metre (lines), prose 'poems' found bound
With --gegen the run is compared to a stored result (data/goldmenge/stand.json in CI): the script fails
when a headline value gets worse, and names values that got better, so the stored result can be renewed
on purpose (python scripts/pruefung/goldmenge_pruefen.py data/goldmenge/stand.json).
With --menge another set of the same layout inside the repository is measured, e.g. the unseen set
data/goldmenge_halteteil (built by halteteil_bauen.py); a set without prosa.tsv has no null model."""
import csv
import json
import logging
import os
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, os.environ.get("WAZAN_SRC") or str(W / "src"))
logging.disable(logging.WARNING)
G = W / "data" / "goldmenge"
# headline values: higher is better, except those marked False
# ('irgendein Maß' has no good direction: more is better for verse and worse for prose, see prosa.*)
KOPF = {"halbverse.richtig": True, "halbverse.skansion_passt": True, "halbverse.im_verzeichnis": True,
        "silben.richtig": True, "silben.ausgerichtet": True, "silben.offen": False,
        "gedichte.richtig": True, "prosa.zeilen_mit_mass": False, "prosa.gedichte_gebunden": False}


def lesen(datei):
    with open(G / datei, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def familie_von_muster(m, MUSTER, grundmass):
    """wazan family of a Ganjoor pattern (last syllable free), or None if the pattern is not listed."""
    for nm, p in MUSTER:
        if len(p) == len(m) and p[:-1] == m[:-1]:
            return grundmass(nm)
    return None


def rechnen():
    from wazan.analyzer import AruzMeterAnalyzer, EnhancedTajikPoemAnalyzer
    from wazan.corpus_core import extract_features
    from wazan.persian_meters import MUSTER, _passung, aufloesen, grundmass
    a = AruzMeterAnalyzer()
    an = EnhancedTajikPoemAnalyzer(enable_corpus=False)

    def zeile(text):
        r = a.analyze_meter(text)
        ok = r.identified_meter not in (None, "unknown") and r.pattern_accuracy >= 0.85
        return (r.identified_meter if ok else None), tuple(getattr(a, "_letzte_symbole", None) or ())

    h = Counter()
    je_mass, je_dichter = defaultdict(Counter), defaultdict(Counter)
    sil = Counter()
    for z in lesen("halbverse.tsv"):
        soll = familie_von_muster(z["muster"], MUSTER, grundmass)
        name, sym = zeile(z["text"])
        richtig = bool(name) and soll is not None and grundmass(name) == soll
        # the Ganjoor label names one pattern; its usual variants (faʿlun for faʿilun at the end,
        # fāʿilātun for faʿilātun at the start, the 24 rubāʿī forms) are the family's patterns in wazan
        varianten = [z["muster"]] + [m for nm, m in MUSTER if soll is not None and grundmass(nm) == soll]
        guete = {m: (_passung(sym, m) or 0) / len(m) for m in varianten} if sym else {}
        bestes = max(varianten, key=lambda m: guete.get(m, 0))
        passt = guete.get(bestes, 0) >= 0.85
        for c in (h, je_mass[z["rhythmus"]], je_dichter[z["dichter"]]):
            c["n"] += 1
            c["richtig"] += richtig
            c["irgendein"] += bool(name)
            c["skansion_passt"] += passt
            c["im_verzeichnis"] += soll is not None
        lesung = aufloesen(sym, bestes, mit_soll=True) if sym else None
        fest = sum(x in ("L", "S") for x in sym)
        sil["fest"] += fest
        if lesung:
            sil["fest_ausgerichtet"] += fest
            # one entry per input symbol; only syllables the weighing fixed (L, S) count
            for roh, (ist, s) in zip(sym, lesung):
                if roh not in ("L", "S") or ist == "X" or s == "":
                    continue
                sil["n"] += 1
                sil["richtig"] += roh == s
        # syllables left open by the weighing (u = i/u open, o = optional overlength)
        sil["offen"] += sum(x in ("u", "a", "o") for x in sym)
        sil["alle"] += len(sym)

    def status(ls):
        text = "\n".join(t[:1].upper() + t[1:] for t in ls)
        try:
            f = extract_features(json.loads(json.dumps(asdict(an.analyze_poem(text)), default=str)))
        except ValueError:
            return "too_short", None
        m = f.get("meter")
        return f["meter_status"], (grundmass(m) if m not in (None, "unknown") else None)

    gd = defaultdict(list)
    for z in lesen("gedichte.tsv"):
        gd[z["gedicht"]].append(z)
    g, g_status = Counter(), Counter()
    for gid in sorted(gd):
        ls = gd[gid]
        soll = familie_von_muster(ls[0]["muster"], MUSTER, grundmass)
        s, fam = status([z["text"] for z in ls])
        g["n"] += 1
        g_status[s] += 1
        g["richtig"] += s == "identified" and fam is not None and fam == soll
    pr = [z["text"] for z in lesen("prosa.tsv")] if (G / "prosa.tsv").is_file() else []
    p = Counter(n=len(pr))
    for t in pr:
        p["zeilen_mit_mass"] += zeile(t)[0] is not None
    p_status = Counter(status(pr[k:k + 8])[0] for k in range(0, len(pr) - 7, 8))

    def anteil(c, k):
        return round(c[k] / c["n"], 4) if c["n"] else None
    try:
        from wazan.corpus_core import regelstand
        regeln = regelstand()
    except ImportError:  # an older checkout (WAZAN_SRC) without regelstand
        regeln = {"commit": subprocess.run(["git", "-C", str(W), "rev-parse", "--short", "HEAD"],
                                           capture_output=True, text=True).stdout.strip() or None,
                  "schalter": {k: v for k, v in sorted(os.environ.items()) if k.startswith("TPA_")}}
    out = {"regeln": regeln,
           "goldmenge": json.loads((G / "quellen.json").read_text(encoding="utf-8"))["sha256"],
           "halbverse": {"n": h["n"], **{k: anteil(h, k) for k in
                                         ("richtig", "irgendein", "skansion_passt", "im_verzeichnis")}},
           # richtig: among the syllables of lines that align with the metre at all; ausgerichtet: share
           # of all fixed syllables that stand in such lines
           "silben": {"n": sil["n"], "richtig": round(sil["richtig"] / sil["n"], 4) if sil["n"] else None,
                      "fest": sil["fest"],
                      "ausgerichtet": round(sil["fest_ausgerichtet"] / sil["fest"], 4) if sil["fest"] else None,
                      "alle": sil["alle"], "offen": round(sil["offen"] / sil["alle"], 4) if sil["alle"] else None},
           "gedichte": {"n": g["n"], "richtig": anteil(g, "richtig"), "status": dict(sorted(g_status.items()))},
           "prosa": {"n": p["n"], "zeilen_mit_mass": anteil(p, "zeilen_mit_mass"),
                     "gedichte_gebunden": (round(p_status["identified"] / sum(p_status.values()), 4)
                                           if p_status else None),
                     "status": dict(sorted(p_status.items()))},
           "je_mass": {k: {"n": c["n"], "richtig": c["richtig"], "skansion_passt": c["skansion_passt"],
                           "im_verzeichnis": c["im_verzeichnis"] == c["n"]} for k, c in sorted(je_mass.items())},
           "je_dichter": {k: {"n": c["n"], "richtig": c["richtig"], "skansion_passt": c["skansion_passt"]}
                          for k, c in sorted(je_dichter.items())}}
    return out


def wert(d, k):
    a, b = k.split(".")
    return d[a][b]


def bericht(r):
    print("| Prüfmenge | n | Wert |\n|---|---|---|")
    h, s, g, p = r["halbverse"], r["silben"], r["gedichte"], r["prosa"]
    for name, n, v in (("Halbverse: richtiges Grundmaß", h["n"], h["richtig"]),
                       ("Halbverse: irgendein Maß", h["n"], h["irgendein"]),
                       ("Halbverse: Skansion passt zum Ganjoor-Maß", h["n"], h["skansion_passt"]),
                       ("Halbverse: Ganjoor-Maß im Verzeichnis", h["n"], h["im_verzeichnis"]),
                       ("Silben: festes Gewicht wie im Maß (ausrichtbare Verse)", s["n"], s["richtig"]),
                       ("Silben: fest gewogene in ausrichtbaren Versen", s["fest"], s["ausgerichtet"]),
                       ("Silben: offen gelassen (u, o)", s["alle"], s["offen"]),
                       ("Gedichte (8 Zeilen): gebunden mit richtigem Grundmaß", g["n"], g["richtig"]),
                       ("Prosa: Stücke mit irgendeinem Maß (↓)", p["n"], p["zeilen_mit_mass"]),
                       ("Prosa: Pseudogedichte gebunden (↓)", sum(p["status"].values()), p["gedichte_gebunden"])):
        print(f"| {name} | {n} | {v:.1%} |".replace(".", ",", 1) if v is not None else f"| {name} | {n} | - |")


def json_pfad(arg):
    """A .json file inside the working folder or the repository (results are written only there)."""
    p = os.path.realpath(arg)
    for basis in (os.path.realpath(os.getcwd()), os.path.realpath(W)):
        if p.startswith(basis + os.sep) and p.endswith(".json"):
            return p
    sys.exit(f"{arg}: nur .json-Dateien im Arbeitsordner oder im Repository")


def main():
    global G
    args = sys.argv[1:]
    gegen = None
    if "--menge" in args:
        i = args.index("--menge")
        ordner = os.path.realpath(args[i + 1])
        if not ordner.startswith(os.path.realpath(W) + os.sep) or not os.path.isfile(os.path.join(ordner, "halbverse.tsv")):
            sys.exit(f"{args[i + 1]}: kein Ordner mit halbverse.tsv im Repository")
        G = Path(ordner)
        del args[i:i + 2]
    if "--gegen" in args:
        i = args.index("--gegen")
        with open(json_pfad(args[i + 1]), encoding="utf-8") as f:
            gegen = json.load(f)
        del args[i:i + 2]
    aus = json_pfad(args[0]) if args else None
    r = rechnen()
    if aus:
        with open(aus, "w", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False, indent=1) + "\n")
    bericht(r)
    if gegen:
        if gegen.get("goldmenge") != r["goldmenge"]:
            sys.exit("Die Goldmenge hat sich geändert: Stand neu schreiben.")
        schlechter, besser = [], []
        for k, hoch in KOPF.items():
            alt, neu = wert(gegen, k), wert(r, k)
            if neu != alt:
                (besser if (neu > alt) == hoch else schlechter).append(f"{k}: {alt} -> {neu}")
        for t in besser:
            print("besser:", t)
        for t in schlechter:
            print("SCHLECHTER:", t)
        if schlechter:
            sys.exit(1)


if __name__ == "__main__":
    main()
