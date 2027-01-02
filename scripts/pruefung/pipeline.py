"""pipeline.py [--oeffentlich] [--neu-rechnen] [--gegen ALT/zusammenfassung.json] [--ausgabe ORDNER]
-- every check of wazan in one run, with one report.

Stages (each one is skipped with a reason when what it needs is missing, never silently):
  regelstand      the rules hash now (corpus_core.regelstand: switches, analysis code, data files);
                  which rules the corpus and the public export were computed with. Mixed or old rules
                  are reported, and with --streng they fail the run.
  neu_rechnen     (only with --neu-rechnen, local corpus) back up the corpus (compressed), analyse every poem again
                  with the current rules, apply the readings, save. Status changes are counted; in the
                  sealed test share (data/validierung/testanteil_*/schluessel.json) only how many changed,
                  never which way. Then the public export and the public page are written anew.
  tests           pytest
  validierung     computed status against the readings, public files only, joined by SHA-256
                  (validierung.py), with Wilson intervals; human and language-model readings apart
  goldmenge       classics in Cyrillic with their Ganjoor metre and prose as a null model
                  (goldmenge_pruefen.py, compared with data/goldmenge/stand.json)
  lernabgleich    the gold set once more without the learned choice between patterns (TPA_LERNABGLEICH=0)
  nullmodell      local corpus: lines of poems read by a person as free verse, sent through the metre
                  matching; share of lines that some metre accepts, by syllable count (chance matches).
                  The null model from prose (data/goldmenge/prosa.tsv) is part of the stage goldmenge.
  methode         computation without readings against the readings by hand, development and test share
                  (methode_pruefen.py)
  skansion        scansion line by line against the lines scanned by hand (skansion_pruefen.py)
  persisch        metre names against the reading of the Persian versions (persisch_gegenpruefung.py)
  klassiker, shahname, p3r
                  external sets, only if their path is given: WAZAN_PARSTRANSLIT (clone of
                  ParsTranslit), WAZAN_SHAHNAME (aligned_verse_and_chapters.json), WAZAN_P3R_TSV
                  (output of p3r_kyrillisch.py). ParsTranslit needs only its raw data:
                  git clone --depth 1 --filter=blob:none --sparse https://github.com/merchantrayyan/ParsTranslit
                  data/extern/ParsTranslit, then in it: git sparse-checkout set data/raw/shahnameh
                  data/raw/masnavi data/raw/stibiumghost_updated
  testanteil      the sealed test share: counted, not evaluated
  fehler          poems whose analysis failed, lines whose metre analysis raised an error

--oeffentlich runs only what needs no local corpus (as in CI); --nur a,b runs only the named stages.
In GitHub Actions a finding of the stage regelstand is shown as a warning. Output: ORDNER/bericht.md (no verse text)
and ORDNER/zusammenfassung.json; ORDNER defaults to pruefung/<date>_<rules hash>. With --gegen the
numbers are set beside those of an earlier run. Exit code 1 if a stage failed."""
import json
import math
import os
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(W / "src"))
PY = sys.executable
KORPUS = W / "tajik_corpus" / "corpus" / "corpus.json"
EXPORT = W / "tajik_corpus" / "exports" / "features_public.json"
PRUEF = W / "scripts" / "pruefung"


def wilson(k, n, z=1.96):
    """95 % Wilson interval of k out of n, in per cent."""
    if not n:
        return None
    p = k / n
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    return round(100 * (c - m), 1), round(100 * (c + m), 1)


def versiegelt():
    """IDs of the sealed test shares (not evaluated anywhere in this pipeline)."""
    ids = set()
    for f in (W / "data" / "validierung").glob("testanteil_*/schluessel.json"):
        ids |= set(json.loads(f.read_text(encoding="utf-8")).get("ids", []))
    return ids


def lauf(befehl, ordner, name, umgebung=None, zeit=3600, cwd=W):
    """Run a check script, keep its output in ORDNER/name.txt; return (ok, output, seconds)."""
    env = {**os.environ, "PYTHONPATH": str(W / "src"), **(umgebung or {})}
    t = time.time()
    r = subprocess.run(befehl, cwd=cwd, env=env, capture_output=True, text=True, timeout=zeit)
    aus = r.stdout + ("\n" + r.stderr if r.returncode else "")
    (ordner / f"{name}.txt").write_text(aus, encoding="utf-8")
    return r.returncode == 0, aus, round(time.time() - t)


def letzte(aus, n=25):
    zeilen = [z for z in aus.strip().splitlines() if z.strip() and "WARNING" not in z and "INFO" not in z]
    return "\n".join(zeilen[-n:])


# ---------------------------------------------------------------- stages

def st_regelstand(e, korpus):
    from wazan.corpus_core import regelstand
    r = regelstand()
    e["regelstand"] = r
    aus = {"hash": r["hash"]}
    befund = []
    if EXPORT.exists():
        exp = json.loads(EXPORT.read_text(encoding="utf-8"))
        er = (exp.get("metadata") or {}).get("exported_with_rules") or {}
        poems = Counter(p.get("analysed_rules") for p in exp["poems"])
        aus["export"] = {"gedichte": len(exp["poems"]), "geschrieben_mit": (exp.get("metadata") or {}).get("exported_with"),
                         "regelstand_beim_export": er.get("hash"),
                         "gedichte_mit_aktuellen_regeln": poems.get(r["hash"], 0),
                         "gedichte_ohne_regelstand": poems.get(None, 0)}
        if poems.get(r["hash"], 0) < len(exp["poems"]):
            befund.append(f"öffentliche Daten: {len(exp['poems']) - poems.get(r['hash'], 0)} von "
                          f"{len(exp['poems'])} Gedichten nicht mit den aktuellen Regeln gerechnet")
    if korpus:
        k = Counter(p.get("analysed_rules") for p in korpus["poems"] if p.get("analysis"))
        v = Counter(p.get("analysed_with") for p in korpus["poems"] if p.get("analysis"))
        aus["korpus"] = {"gedichte": len(korpus["poems"]), "mit_aktuellen_regeln": k.get(r["hash"], 0),
                         "regelstaende": len(k), "softwarestaende": len(v),
                         "ohne_regelstand": k.get(None, 0)}
        if k.get(r["hash"], 0) < sum(k.values()):
            befund.append(f"Korpus: {sum(k.values()) - k.get(r['hash'], 0)} Gedichte mit älteren Regeln "
                          f"({len(v)} verschiedene Softwarestände): mit --neu-rechnen angleichen")
    aus["befund"] = befund
    if os.environ.get("GITHUB_ACTIONS"):
        for b in befund:
            print(f"::warning title=Regelstand::{b}")
    return (not befund) or not e["streng"], aus


def st_neu_rechnen(e, korpus):
    from wazan.analyzer import EnhancedTajikPoemAnalyzer
    from wazan.corpus_core import Corpus, analyse_eintragen, apply_reading_check
    from wazan.sicherung import sichern
    import logging
    logging.disable(logging.WARNING)
    c = Corpus(W / "tajik_corpus")
    sicherung = sichern(c.path, "neuberechnung", f"{datetime.now():%Y-%m-%d_%H%M}")
    zu = versiegelt()
    vorher = {p["id"]: (p.get("features") or {}).get("meter_status") for p in c.data["poems"]}
    vorher_auto = {p["id"]: (p.get("features") or {}).get("meter_status_auto") for p in c.data["poems"]}
    an = EnhancedTajikPoemAnalyzer(enable_corpus=False)
    for p in c.data["poems"]:
        analyse_eintragen(p, an)
    apply_reading_check(c.data)
    c.save()
    wechsel, wechsel_auto, im_test = Counter(), 0, 0
    for p in c.data["poems"]:
        neu = p["features"].get("meter_status")
        if p["id"] in zu:
            im_test += neu != vorher[p["id"]]
            continue
        if neu != vorher[p["id"]]:
            wechsel[f"{vorher[p['id']]} → {neu}"] += 1
        wechsel_auto += p["features"].get("meter_status_auto") != vorher_auto[p["id"]]
    ok1, a1, _ = lauf([PY, "-m", "wazan.knowledge_export", "features"], e["ordner"], "export")
    ok2, a2, _ = lauf([PY, "scripts/werkstatt/webseite_bauen.py"], e["ordner"], "webseite")
    return ok1 and ok2, {"sicherung": str(sicherung.relative_to(W)), "gedichte": len(c.data["poems"]),
                         "status_geaendert_ausserhalb_testanteil": dict(wechsel),
                         "automatik_geaendert_ausserhalb_testanteil": wechsel_auto,
                         "testanteil_status_geaendert_anzahl": im_test}


def st_tests(e, korpus):
    ok, aus, s = lauf([PY, "-m", "pytest", "-q", "-p", "no:cacheprovider"], e["ordner"], "tests")
    return ok, {"ergebnis": letzte(aus, 1), "sekunden": s}


def st_validierung(e, korpus):
    ok, aus, _ = lauf([PY, "scripts/pruefung/validierung.py"], e["ordner"], "validierung")
    zeilen = {}
    for z in aus.splitlines():
        t = [x.strip() for x in z.strip().strip("|").split("|")]
        if len(t) == 5 and t[1].isdigit() and "(" in t[2]:
            n, k = int(t[1]), int(t[2].split()[0])
            zeilen[t[0]] = {"n": n, "richtig": k, "wilson_95": wilson(k, n), "praezision_frei": t[3],
                            "trefferquote_frei": t[4]}
    return ok, {"tabelle": zeilen, "text": letzte(aus, 4)}


def st_goldmenge(e, korpus):
    ziel = e["ordner"] / "goldmenge.json"
    # goldmenge_pruefen.py writes only inside the working folder or the repository: run it in ORDNER
    ok, aus, s = lauf([PY, str(PRUEF / "goldmenge_pruefen.py"), ziel.name, "--gegen", str(W / "data/goldmenge/stand.json")],
                      e["ordner"], "goldmenge", cwd=e["ordner"])
    d = json.loads(ziel.read_text(encoding="utf-8")) if ziel.exists() else {}
    hv, pr = d.get("halbverse", {}), d.get("prosa", {})
    aus2 = {"halbverse": hv.get("n"), "richtiges_grundmass": hv.get("richtig"),
            "irgendein_mass": hv.get("irgendein"), "skansion_passt": hv.get("skansion_passt"),
            "prosazeilen_mit_mass": pr.get("zeilen_mit_mass"),
            "prosastuecke_gebunden": pr.get("gedichte_gebunden"), "sekunden": s}
    if hv.get("n") and hv.get("richtig") is not None:
        aus2["richtiges_grundmass_wilson_95"] = wilson(round(hv["richtig"] * hv["n"]), hv["n"])
    return ok, aus2


def st_lernabgleich(e, korpus):
    """What the learned choice between patterns adds: the gold set once more without it (TPA_LERNABGLEICH=0)."""
    ziel = e["ordner"] / "goldmenge_ohne_lernabgleich.json"
    ok, aus, s = lauf([PY, str(PRUEF / "goldmenge_pruefen.py"), ziel.name], e["ordner"], "lernabgleich",
                      {"TPA_LERNABGLEICH": "0"}, cwd=e["ordner"])
    mit = e["ordner"] / "goldmenge.json"
    if not (ok and ziel.exists() and mit.exists()):
        return ok, {"text": letzte(aus, 5)}
    a, b = (json.loads(x.read_text(encoding="utf-8")) for x in (ziel, mit))
    return True, {"richtiges_grundmass_ohne": a["halbverse"]["richtig"], "richtiges_grundmass_mit": b["halbverse"]["richtig"],
                  "prosastuecke_gebunden_ohne": a["prosa"]["gedichte_gebunden"],
                  "prosastuecke_gebunden_mit": b["prosa"]["gedichte_gebunden"], "sekunden": s}


def st_nullmodell(e, korpus):
    """Lines of poems that a person read as free verse: how many does some metre accept?"""
    from wazan.analyzer import AruzMeterAnalyzer, angleichen
    from wazan.corpus_core import reading_records
    import logging
    logging.disable(logging.WARNING)
    zu = versiegelt()
    lesung = reading_records()
    frei = [p for p in korpus["poems"] if p["id"] not in zu
            and (lesung.get(p.get("text_sha256")) or ("", ""))[0] == "frei"
            and (lesung.get(p.get("text_sha256")) or ("", ""))[1] == "human"]
    an = AruzMeterAnalyzer()
    je = defaultdict(lambda: [0, 0])
    for p in frei:
        for z in angleichen(p["text"]).splitlines():
            z = z.strip()
            if len(z) < 8:
                continue
            a = an.analyze_meter(z)
            n = len(a.line_scansion or [])
            if not n:
                continue
            b = 8 if n <= 8 else 16 if n >= 16 else n
            je[b][0] += 1
            je[b][1] += a.identified_meter not in ("unknown", "", None)
    zeilen = sum(v[0] for v in je.values())
    treffer = sum(v[1] for v in je.values())
    return True, {"gedichte": len(frei), "zeilen": zeilen,
                  "zeilen_mit_mass_prozent": round(100 * treffer / zeilen, 1) if zeilen else None,
                  "wilson_95": wilson(treffer, zeilen),
                  "nach_silbenzahl": {("≤8" if k == 8 else "≥16" if k == 16 else str(k)):
                                      {"zeilen": v[0], "mit_mass_prozent": round(100 * v[1] / v[0], 1)}
                                      for k, v in sorted(je.items())}}


# Reading rounds that were read to decide a rule: their poems were chosen by that rule, so they
# are reported on their own and stay out of the figures that rule changes are compared on. The round
# opus_2026-12-28 was chosen by script from uncertain statuses and damage suspects, not at random.
RUNDEN_GETRENNT = ("strittig_2026-12-28", "opus_2026-12-28")


def st_methode(e, korpus):
    """Computation without readings against the readings: by hand, and by a language model, each split into
    development and test share (hash e/f); free against bound, with Wilson intervals."""
    aus2 = {}
    ok_alle = True
    for name, mehr in (("hand", []), ("mit_maschine", ["--mit-maschine"])):
        ziel = e["ordner"] / f"methode_{name}.json"
        ok, aus, s = lauf([PY, "scripts/pruefung/methode_pruefen.py", str(ziel), *mehr], e["ordner"], f"methode_{name}")
        ok_alle &= ok
        if not (ok and ziel.exists()):
            continue
        zeilen = json.loads(ziel.read_text(encoding="utf-8"))
        for quelle in sorted({z["quelle"] for z in zeilen}):
            if name == "mit_maschine" and quelle == "human":
                continue
            for teil, test in (("entwicklung", False), ("test", True)):
                alle = [z for z in zeilen if z["quelle"] == quelle and bool(z["test"]) == test]
                for runde in (None, *RUNDEN_GETRENNT):
                    zs = [z for z in alle if (z.get("runde") if z.get("runde") in RUNDEN_GETRENNT else None) == runde]
                    if runde and not zs:
                        continue
                    k = sum(z["frei"] == (z["auto"] == "free_verse") for z in zs)
                    aus2[f"{quelle}_{teil}" + (f"_{runde}" if runde else "")] = {
                        "n": len(zs), "richtig": k, "wilson_95": wilson(k, len(zs))}
    return ok_alle, aus2


def st_skansion(e, korpus):
    ok, aus, s = lauf([PY, "scripts/pruefung/skansion_pruefen.py"], e["ordner"], "skansion")
    return ok, {"text": letzte(aus, 6), "sekunden": s}


def st_persisch(e, korpus):
    ok, aus, s = lauf([PY, "scripts/pruefung/persisch_gegenpruefung.py"], e["ordner"], "persisch")
    return ok, {"text": letzte(aus, 6), "sekunden": s}


def extern(skript, var, *mehr):
    def st(e, korpus):
        pfad = os.environ.get(var)
        ok, aus, s = lauf([PY, f"scripts/pruefung/{skript}", pfad, *mehr], e["ordner"], skript[:-3])
        return ok, {"text": letzte(aus, 40), "sekunden": s}
    st.braucht = var
    return st


def st_testanteil(e, korpus):
    zu = versiegelt()
    da = sum(p["id"] in zu for p in korpus["poems"])
    from wazan.corpus_core import reading_records
    gelesen = sum(1 for p in korpus["poems"] if p["id"] in zu and p.get("text_sha256") in reading_records())
    return True, {"versiegelt": len(zu), "im_korpus": da, "mit_lesung": gelesen,
                  "hinweis": "nur gezählt; ausgewertet wird er erst nach der Blindlesung"}


def st_fehler(e, korpus):
    zu = versiegelt()
    fehl = [p for p in korpus["poems"] if "error" in (p.get("analysis") or {})]
    zeilen = sum((p.get("features") or {}).get("meter_errors") or 0 for p in korpus["poems"])
    gezaehlt = sum((p.get("features") or {}).get("meter_errors") is not None for p in korpus["poems"])
    gruende = Counter((p["analysis"]["error"] or "")[:60] for p in fehl)
    return True, {"gedichte_ohne_analyse": len(fehl), "davon_im_testanteil": sum(p["id"] in zu for p in fehl),
                  "gruende": dict(gruende.most_common(5)),
                  "zeilen_mit_programmfehler_im_metrum": zeilen,
                  "gedichte_mit_fehlerzaehlung": gezaehlt}


STUFEN = [  # name, function, needs local corpus
    ("regelstand", st_regelstand, False),
    ("neu_rechnen", st_neu_rechnen, True),
    ("tests", st_tests, False),
    ("validierung", st_validierung, False),
    ("goldmenge", st_goldmenge, False),
    ("lernabgleich", st_lernabgleich, False),
    ("nullmodell", st_nullmodell, True),
    ("methode", st_methode, True),
    ("skansion", st_skansion, True),
    ("persisch", st_persisch, True),
    ("klassiker", extern("klassiker_pruefen.py", "WAZAN_PARSTRANSLIT"), False),
    ("shahname", extern("shahname_pruefen.py", "WAZAN_SHAHNAME"), False),
    ("p3r", extern("p3r_pruefen.py", "WAZAN_P3R_TSV"), False),
    ("testanteil", st_testanteil, True),
    ("fehler", st_fehler, True),
]


def flach(d, pre=""):
    """Numbers of a summary as 'stage.key' -> value, for the comparison with an earlier run."""
    out = {}
    for k, v in (d or {}).items():
        if isinstance(v, dict):
            out.update(flach(v, f"{pre}{k}."))
        elif isinstance(v, (int, float)) and not isinstance(v, bool) and "sekunden" not in k:
            out[pre + k] = v
    return out


def bericht(e, ergebnis, alt):
    r = e["regelstand"]
    z = [f"# wazan: Prüflauf {datetime.now():%Y-%m-%d %H:%M}", "",
         f"Regelstand **{r['hash']}** (Version {r['version']}, Commit {r['commit']}, Schalter: "
         f"{', '.join(f'{k}={v}' for k, v in r['schalter'].items()) or 'keine'}). "
         "Der Bericht enthält keinen Verstext.", "",
         "| Stufe | Ergebnis | Kurz |", "|---|---|---|"]
    for name, d in ergebnis.items():
        kurz = d.get("grund") or ""
        a = d.get("ausgabe") or {}
        if name == "tests":
            kurz = a.get("ergebnis", "")
        elif name == "goldmenge" and a.get("halbverse"):
            kurz = (f"{a['halbverse']} Halbverse, richtiges Grundmaß {100 * a['richtiges_grundmass']:.1f} % "
                    f"(95 %: {a.get('richtiges_grundmass_wilson_95')}); Prosa: {100 * (a.get('prosazeilen_mit_mass') or 0):.1f} % "
                    f"der Zeilen mit Maß, {100 * (a.get('prosastuecke_gebunden') or 0):.1f} % der Stücke gebunden")
        elif name == "nullmodell" and a.get("zeilen"):
            kurz = (f"frei gelesene Gedichte (das Prosa-Nullmodell steht bei goldmenge): {a['zeilen']} Zeilen aus {a['gedichte']} Gedichten: "
                    f"{a['zeilen_mit_mass_prozent']} % bekommen ein Maß (95 %: {a['wilson_95']})")
        elif name == "regelstand":
            kurz = "; ".join(a.get("befund") or ["alles mit den aktuellen Regeln gerechnet"])
        elif name == "lernabgleich" and a.get("richtiges_grundmass_mit") is not None:
            kurz = (f"Goldmenge richtiges Grundmaß ohne Lernabgleich {100 * a['richtiges_grundmass_ohne']:.1f} %, "
                    f"mit {100 * a['richtiges_grundmass_mit']:.1f} %; Prosastücke gebunden "
                    f"{100 * a['prosastuecke_gebunden_ohne']:.1f} → {100 * a['prosastuecke_gebunden_mit']:.1f} %")
        elif name == "methode" and a:
            kurz = "; ".join(f"{k}: {v['richtig']}/{v['n']} {v['wilson_95']}" for k, v in a.items())
        elif name == "persisch" and a.get("text"):
            kurz = a["text"].splitlines()[0]
        elif name == "skansion" and a.get("text"):
            kurz = a["text"].splitlines()[-1]
        elif name == "testanteil" and a:
            kurz = f"{a['versiegelt']} versiegelt, {a['mit_lesung']} gelesen; nicht ausgewertet"
        elif name == "fehler" and a:
            kurz = (f"{a['gedichte_ohne_analyse']} Gedichte ohne Analyse, "
                    f"{a['zeilen_mit_programmfehler_im_metrum']} Zeilen mit Programmfehler")
        elif name == "neu_rechnen" and a:
            kurz = (f"{a['gedichte']} Gedichte neu; Status geändert (ohne Testanteil): "
                    f"{sum(a['status_geaendert_ausserhalb_testanteil'].values())}; Sicherung {a['sicherung']}")
        elif name in ("klassiker", "shahname", "p3r") and a.get("text"):
            wichtig = [z.strip(" |") for z in a["text"].splitlines()
                       if any(w in z for w in ("Schāhnāme", "Masnavī", "Prosa", "line level", "poem level",
                                               "hemistichs:", "passages:"))]
            kurz = "; ".join(w.replace(" | ", " ") for w in wichtig)
        zeichen = {"ok": "✓", "fehler": "✗", "übersprungen": "–"}[d["stand"]]
        z.append(f"| {name} | {zeichen} {d['stand']} | {kurz} |")
    if "validierung" in ergebnis and (ergebnis["validierung"].get("ausgabe") or {}).get("tabelle"):
        z += ["", "## Validierung mit 95-%-Wilson-Intervall", "",
              "| Menge | n | richtig | 95 % | Präzision frei | Trefferquote frei |", "|---|---|---|---|---|---|"]
        for k, v in ergebnis["validierung"]["ausgabe"]["tabelle"].items():
            z.append(f"| {k} | {v['n']} | {v['richtig']} | {v['wilson_95']} | {v['praezision_frei']} | "
                     f"{v['trefferquote_frei']} |")
    if alt:
        a, b = flach(alt.get("stufen")), flach({k: d.get("ausgabe") for k, d in ergebnis.items()})
        diff = [(k, a[k], b[k]) for k in sorted(b) if k in a and a[k] != b[k]]
        z += ["", f"## Gegenüber dem Lauf vom {alt.get('datum')} (Regelstand {alt.get('regelstand', {}).get('hash')})", ""]
        z += [f"- {k}: {x} → {y}" for k, x, y in diff] or ["- keine Zahl geändert"]
    z += ["", "Ausgaben der einzelnen Skripte: die .txt-Dateien in diesem Ordner."]
    return "\n".join(z) + "\n"


def im_arbeitsbereich(arg, endung=None):
    """A path given on the command line, only inside the working folder or the repository
    (and with the given ending): results are read and written only there."""
    p = Path(os.path.realpath(arg))
    for basis in (Path(os.path.realpath(os.getcwd())), Path(os.path.realpath(W))):
        if p.is_relative_to(basis) and p != basis and (endung is None or p.suffix == endung):
            return p
    sys.exit(f"{arg}: nur {'.json-Dateien' if endung else 'Ordner'} im Arbeitsordner oder im Repository")


def main():
    args = sys.argv[1:]
    oeff = "--oeffentlich" in args
    e = {"streng": "--streng" in args}
    alt = None
    if "--gegen" in args:
        alt = json.loads(im_arbeitsbereich(args[args.index("--gegen") + 1], ".json").read_text(encoding="utf-8"))
    from wazan.corpus_core import regelstand
    ordner = im_arbeitsbereich(args[args.index("--ausgabe") + 1]) if "--ausgabe" in args else \
        W / "pruefung" / f"{date.today().isoformat()}_{regelstand()['hash']}"
    ordner.mkdir(parents=True, exist_ok=True)
    e["ordner"] = ordner.resolve()
    e["regelstand"] = regelstand()
    korpus = None if oeff or not KORPUS.exists() else json.loads(KORPUS.read_text(encoding="utf-8"))
    ergebnis = {}
    nur = set(args[args.index("--nur") + 1].split(",")) if "--nur" in args else None
    for name, f, braucht_korpus in STUFEN:
        grund = None
        if nur and name not in nur:
            grund = "nicht ausgewählt (--nur)"
        elif name == "neu_rechnen" and "--neu-rechnen" not in args:
            grund = "nur mit --neu-rechnen"
        elif braucht_korpus and korpus is None:
            grund = "öffentlicher Lauf" if oeff else "kein lokales Korpus"
        elif getattr(f, "braucht", None) and not os.environ.get(f.braucht):
            grund = f"{f.braucht} nicht gesetzt"
        if grund:
            ergebnis[name] = {"stand": "übersprungen", "grund": grund}
            continue
        print(f"… {name}", flush=True)
        try:
            ok, aus = f(e, korpus)
        except Exception as ex:  # noqa: BLE001 - a broken stage is reported, the others still run
            ok, aus = False, {"ausnahme": f"{type(ex).__name__}: {ex}"[:300]}
        ergebnis[name] = {"stand": "ok" if ok else "fehler", "ausgabe": aus}
        if name == "neu_rechnen" and ok:
            korpus = json.loads(KORPUS.read_text(encoding="utf-8"))
            ergebnis["regelstand"] = dict(zip(("stand", "ausgabe"), (lambda r: ("ok" if r[0] else "fehler", r[1]))(
                st_regelstand(e, korpus))))
    zus = {"datum": datetime.now().isoformat(timespec="seconds"), "regelstand": e["regelstand"],
           "oeffentlich": oeff, "stufen": {k: d.get("ausgabe") for k, d in ergebnis.items()},
           "stand": {k: d["stand"] for k, d in ergebnis.items()}}
    (ordner / "zusammenfassung.json").write_text(json.dumps(zus, ensure_ascii=False, indent=1), encoding="utf-8")
    (ordner / "bericht.md").write_text(bericht(e, ergebnis, alt), encoding="utf-8")
    print((ordner / "bericht.md").read_text(encoding="utf-8"))
    sys.exit(1 if any(d["stand"] == "fehler" for d in ergebnis.values()) else 0)


if __name__ == "__main__":
    main()
