"""Check of the whole poem against chance matches (lernabgleich.passung_gedicht) and the metres of 27 Dec 2026."""
import csv
import json
import sys
from dataclasses import asdict
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W / "src"))
from wazan import lernabgleich as la
from wazan.analyzer import EnhancedTajikPoemAnalyzer
from wazan.corpus_core import extract_features
from wazan.persian_meters import grundmass

RAMAL = "LSLLLSLLLSX"
AN = EnhancedTajikPoemAnalyzer(enable_corpus=False)


def status(zeilen):
    text = "\n".join(z[:1].upper() + z[1:] for z in zeilen)
    return extract_features(json.loads(json.dumps(asdict(AN.analyze_poem(text)), default=str)))


def test_reiner_vers_passt_besser_als_zufall():
    rein = la.passung_gedicht([RAMAL] * 4, "ramal musaddas")
    halb = la.passung_gedicht([RAMAL, RAMAL, "SSSSLSSSSSX", "SSSSLSSSSSX"], "ramal musaddas")
    assert rein > -0.1 and halb < rein
    assert la.passung_zeile("SSSSLSSSSSX", "ramal musaddas") == la._ZEILE_OHNE


def test_ganzer_bayt_in_einer_zeile():
    assert la.passung_zeile(RAMAL[:-1] + "L" + RAMAL, "ramal musaddas") > -0.1


def test_zu_kurze_zeilen_zaehlen_nicht():
    assert la.passung_zeile("LX", "ramal musaddas") is None
    assert la.passung_gedicht(["LX", ""], "ramal musaddas") is None


def test_kehrreim_anderer_laenge_zaehlt_nicht_gegen_das_mass():
    kehrreim = "SSSSX"
    strophen = ([RAMAL] * 2 + [kehrreim] * 2) * 3
    assert la.passung_gedicht(strophen, "ramal musaddas") > -0.1
    # too few lines in the measure, or misses of the same length: they count
    assert la.passung_gedicht([RAMAL] * 4 + [kehrreim] * 4, "ramal musaddas") < -0.7
    assert la.passung_gedicht(([RAMAL] * 2 + ["SSSSLSSSSSX"] * 2) * 3, "ramal musaddas") < -0.7


def test_prosa_wird_seltener_gebunden(monkeypatch):
    with open(W / "data/goldmenge/prosa.tsv", encoding="utf-8", newline="") as f:
        prosa = [z["text"] for z in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)][:320]
    stuecke = [prosa[i:i + 8] for i in range(0, 320, 8)]
    mit = sum(status(s)["meter_status"] == "identified" for s in stuecke)
    monkeypatch.setenv("TPA_GEDICHTPASSUNG", "-9")
    ohne = sum(status(s)["meter_status"] == "identified" for s in stuecke)
    assert mit < ohne / 2


def test_neue_masse():
    # mafāʿilun faʿ and mafʿūlu fāʿilun, each doubled
    assert la.bewerten(tuple("SLSLLSLSLX"))[0][0].startswith("mutaqārib musamman maqbūḍ athlam")
    assert any(grundmass(n) == "muḍāriʿ musamman akhrab" for n, _ in la.bewerten(tuple("LLSLSLLLSLSX")))
