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
sys.path.insert(0, os.environ.get("WAZAN_SRC") or str(W / "src"))  # WAZAN_SRC: rules of another checkout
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
    import subprocess
    import wazan
    quelle = Path(wazan.__file__).resolve().parent.parent
    try:
        stand = subprocess.run(["git", "-C", str(quelle), "rev-parse", "--short", "HEAD"], capture_output=True,
                               text=True, check=False).stdout.strip()
    except OSError:
        stand = ""
    out = {"schalter": {k: v for k, v in sorted(os.environ.items()) if k.startswith("TPA_")},
           "regeln": {"src": str(quelle), "commit": stand,
                      "testanteil": os.environ.get("WAZAN_MIT_TESTANTEIL") == "1"}, "gedichte": {}}
    # the sealed test share (data/validierung/testanteil_2026_12) is not computed until it is read by hand
    zu = W / "data" / "validierung" / "testanteil_2026_12" / "schluessel.json"
    # WAZAN_MIT_TESTANTEIL=1 includes it once it has been read
    verschlossen = set()
    if os.environ.get("WAZAN_MIT_TESTANTEIL") != "1":
        if not zu.exists():
            sys.exit(f"{zu} fehlt: ohne Schlüssel würde der verschlossene Testanteil mitgerechnet "
                     "(WAZAN_MIT_TESTANTEIL=1 rechnet ihn bewusst mit).")
        verschlossen = set(json.loads(zu.read_text(encoding="utf-8"))["ids"])
    teil = [int(x) for x in os.environ.get("WAZAN_TEIL", "0/1").split("/")]   # k/n: only every n-th poem from k

    def gedichte():
        # read line by line (one poem per line in the compact corpus file): the whole file would need gigabytes
        with open(korpus, encoding="utf-8") as fh:
            k = 0
            for z in fh:
                if z.startswith('{"id"'):
                    k += 1
                    if k % teil[1] == teil[0]:
                        yield json.loads(z.rstrip().rstrip(","))
    for p in gedichte():
        if p.get("id") in verschlossen:
            continue
        try:
            f = extract_features(json.loads(json.dumps(asdict(an.analyze_poem(
                p["text"], verse=(p.get("verse") or {}).get("gruppen"))), default=str)))
        except ValueError:
            f = {"meter_status": "too_short", "meter": None, "meter_share": None}
        w = [x for x in re.findall(r"[а-яёӣӯҳқғҷъ]+", p["text"].lower()) if any(c in "иуеэ" for c in x)]
        out["gedichte"][p["text_sha256"]] = {
            "id": p["id"], "autor": p.get("author_id"), "meter": f.get("meter"), "status": f["meter_status"], "mass": grundmass(f["meter"]) if f.get("meter") not in (None, "unknown") else "",
            "anteil": f.get("meter_share"), "fuss": f.get("foot_base"), "fussanteil": f.get("foot_share"), "lexikon": round(sum(x in lex for x in w) / len(w), 3) if w else None}
    Path(aus).write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(len(out["gedichte"]), "Gedichte gerechnet")


def lesungen():
    from wazan.corpus_core import reading_records
    from wazan.testanteil import held_out
    gold7 = {x["sha256"] for x in json.loads((V / "farzona_metrum_gold.json").read_text(encoding="utf-8"))
             ["stichproben"].get("7", [])}
    out = {}
    for sha, (lab, quelle) in reading_records().items():
        if lab in ("?", "ocr"):
            continue
        test = held_out(sha) or (quelle != "human" and sha in gold7)
        out[sha] = (lab == "frei", "hand" if quelle == "human" else "maschine", "test" if test else "entwicklung")
    return out


def wilson(k, n, z=1.96):
    if not n:
        return 0.0, 0.0
    p, d = k / n, 1 + z * z / n
    m, h = (p + z * z / (2 * n)) / d, z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5 / d
    return m - h, m + h


def mcnemar(b, c):
    """Exact two-sided McNemar p for b improvements and c deteriorations."""
    from math import comb
    n = b + c
    if not n:
        return 1.0
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def vergleichen(dateien):
    L = lesungen()
    daten = [json.loads(Path(d).read_text(encoding="utf-8")) for d in dateien]
    print("| Datei | Schalter | Teil | n | Übereinstimmung (95 %-KI) | frei: Präzision | frei: Trefferquote | "
          "besser / schlechter als erste Datei (McNemar p) | frei gesamt | nicht analysierbar |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    g0 = daten[0]["gedichte"]
    for name, d in zip(dateien, daten):
        g = d["gedichte"]
        sch = " ".join(f"{k}={v}" for k, v in d["schalter"].items()) or "-"
        if d.get("regeln", {}).get("commit"):
            sch += f" @{d['regeln']['commit']}" + (" +Testanteil" if d["regeln"].get("testanteil") else "")
        for quelle in ("hand", "maschine"):
            for teil in ("entwicklung", "test", "alle"):
                teil_shas = [s for s, (_, q, t) in L.items() if q == quelle and teil in (t, "alle") and s in g]
                ohne = sum(1 for s in teil_shas if g[s]["status"] == "too_short")
                paare = [(g[s]["status"] == "free_verse", L[s][0]) for s in teil_shas if g[s]["status"] != "too_short"]
                n = len(paare)
                tp = sum(a and b for a, b in paare); fp = sum(a and not b for a, b in paare)
                fn = sum(b and not a for a, b in paare)
                ok = sum(a == b for a, b in paare)
                pr = f"{tp / (tp + fp):.1%}" if tp + fp else "-"
                rc = f"{tp / (tp + fn):.1%}" if tp + fn else "-"
                richtig = {s for s in teil_shas if g[s]["status"] != "too_short" and (g[s]["status"] == "free_verse") == L[s][0]}
                richtig0 = {s for s in teil_shas if s in g0 and g0[s]["status"] != "too_short"
                            and (g0[s]["status"] == "free_verse") == L[s][0]}
                gemeinsam = [s for s in teil_shas if s in g0 and g0[s]["status"] != "too_short"
                             and g[s]["status"] != "too_short"]
                b = sum(1 for s in gemeinsam if s in richtig and s not in richtig0)
                c = sum(1 for s in gemeinsam if s in richtig0 and s not in richtig)
                lo, hi = wilson(ok, n)
                print(f"| {Path(name).name} | {sch} | {quelle} {teil} | {n} | {ok} ({ok / n:.1%}; {lo:.1%}–{hi:.1%}) | {pr} | {rc} | "
                      f"{b} / {c} ({mcnemar(b, c):.2f}) | {sum(1 for x in g.values() if x['status'] == 'free_verse')} | {ohne} |" if n else
                      f"| {Path(name).name} | {sch} | {quelle} {teil} | 0 | - | - | - | - | - | {ohne} |")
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
