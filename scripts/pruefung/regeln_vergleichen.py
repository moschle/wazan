"""regeln_vergleichen.py -- measure a rule change on the local corpus against the readings.

    python scripts/pruefung/regeln_vergleichen.py rechnen AUSGABE.json     (switches via TPA_* variables)
    python scripts/pruefung/regeln_vergleichen.py vergleichen ALT.json NEU.json [...]

`rechnen` analyses every poem of tajik_corpus/corpus/corpus.json without readings and writes, per text
hash, the computed status, basic measure, metre share and the share of words with и/у/е/э that the
vowel-length lexicon knows. No text is written. `vergleichen` reports, per file, the agreement with the
readings (free vs. not free), split by source (hand / machine) and share (development / held-out: hash
beginning with e or f, and the Farzona sample seed 7 for machine readings), and lists the poems whose
status changed between the first file and each further one."""
import json
import logging
import os
import re
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(W / "src"))
logging.disable(logging.WARNING)
V = W / "data" / "validierung"


def rechnen(aus):
    from wazan.analyzer import EnhancedTajikPoemAnalyzer
    from wazan.corpus_core import extract_features
    from wazan.persian_meters import grundmass
    korpus = W / "tajik_corpus" / "corpus" / "corpus.json"
    if not korpus.exists():
        sys.exit(f"{korpus} fehlt: der Vergleich braucht den lokalen Korpus mit Gedichttexten.")
    lex = {}
    lexdatei = W / "data" / "vokallaengen.json"
    if lexdatei.exists():
        lex = json.loads(lexdatei.read_text(encoding="utf-8"))["woerter"]
    an = EnhancedTajikPoemAnalyzer(enable_corpus=False)
    out = {"schalter": {k: v for k, v in sorted(os.environ.items()) if k.startswith("TPA_")}, "gedichte": {}}
    for p in json.loads(korpus.read_text(encoding="utf-8"))["poems"]:
        try:
            f = extract_features(json.loads(json.dumps(asdict(an.analyze_poem(p["text"])), default=str)))
        except ValueError:
            f = {"meter_status": "too_short", "meter": None, "meter_share": None}
        w = [x for x in re.findall(r"[а-яёӣӯҳқғҷъ]+", p["text"].lower()) if any(c in "иуеэ" for c in x)]
        out["gedichte"][p["text_sha256"]] = {
            "status": f["meter_status"], "mass": grundmass(f["meter"]) if f.get("meter") not in (None, "unknown") else "",
            "anteil": f.get("meter_share"), "fuss": f.get("foot_base"), "fussanteil": f.get("foot_share"), "lexikon": round(sum(x in lex for x in w) / len(w), 3) if w else None}
    Path(aus).write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(len(out["gedichte"]), "Gedichte gerechnet")


def lesungen():
    from wazan.corpus_core import reading_records
    gold7 = {x["sha256"] for x in json.loads((V / "farzona_metrum_gold.json").read_text(encoding="utf-8"))
             ["stichproben"].get("7", [])}
    out = {}
    for sha, (lab, quelle) in reading_records().items():
        if lab in ("?", "ocr"):
            continue
        test = sha[0] in "ef" or (quelle != "human" and sha in gold7)
        out[sha] = (lab == "frei", "hand" if quelle == "human" else "maschine", "test" if test else "entwicklung")
    return out


def vergleichen(dateien):
    L = lesungen()
    daten = [json.loads(Path(d).read_text(encoding="utf-8")) for d in dateien]
    print("| Datei | Schalter | Teil | n | Übereinstimmung | frei: Präzision | frei: Trefferquote | frei gesamt | nicht analysierbar |")
    print("|---|---|---|---|---|---|---|---|---|")
    for name, d in zip(dateien, daten):
        g = d["gedichte"]
        sch = " ".join(f"{k}={v}" for k, v in d["schalter"].items()) or "-"
        for quelle in ("hand", "maschine"):
            for teil in ("entwicklung", "test"):
                teil_shas = [s for s, (_, q, t) in L.items() if q == quelle and t == teil and s in g]
                ohne = sum(1 for s in teil_shas if g[s]["status"] == "too_short")
                paare = [(g[s]["status"] == "free_verse", L[s][0]) for s in teil_shas if g[s]["status"] != "too_short"]
                n = len(paare)
                tp = sum(a and b for a, b in paare); fp = sum(a and not b for a, b in paare)
                fn = sum(b and not a for a, b in paare)
                ok = sum(a == b for a, b in paare)
                pr = f"{tp / (tp + fp):.1%}" if tp + fp else "-"
                rc = f"{tp / (tp + fn):.1%}" if tp + fn else "-"
                print(f"| {Path(name).name} | {sch} | {quelle} {teil} | {n} | {ok} ({ok / n:.1%}) | {pr} | {rc} | "
                      f"{sum(1 for x in g.values() if x['status'] == 'free_verse')} | {ohne} |" if n else
                      f"| {Path(name).name} | {sch} | {quelle} {teil} | 0 | - | - | - | - | {ohne} |")
    basis = daten[0]["gedichte"]
    for name, d in zip(dateien[1:], daten[1:]):
        g = d["gedichte"]
        wechsel = Counter((basis[s]["status"], g[s]["status"]) for s in basis if s in g and basis[s]["status"] != g[s]["status"])
        mass = sum(1 for s in basis if s in g and basis[s]["mass"] != g[s]["mass"])
        print(f"\n{Path(name).name} gegen {Path(dateien[0]).name}: Status geändert {sum(wechsel.values())}, "
              f"Grundmaß geändert {mass}")
        for (a, b), k in wechsel.most_common():
            gel = Counter(("frei" if L[s][0] else "gebunden") + f" ({L[s][1]})" for s in basis
                          if s in g and basis[s]["status"] == a and g[s]["status"] == b and s in L)
            print(f"  {a} -> {b}: {k}; davon gelesen: {dict(gel)}")
    lx = [x["lexikon"] for x in daten[-1]["gedichte"].values() if x.get("lexikon") is not None]
    if lx:
        print(f"\nLexikonabdeckung (Wörter mit и/у/е/э) je Gedicht, Mittel: {sum(lx) / len(lx):.1%}")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "rechnen":
        rechnen(sys.argv[2])
    elif len(sys.argv) >= 4 and sys.argv[1] == "vergleichen":
        vergleichen(sys.argv[2:])
    else:
        sys.exit(__doc__)
