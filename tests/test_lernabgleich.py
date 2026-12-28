"""Learned choice of pattern (src/wazan/lernabgleich.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from wazan import lernabgleich as la
from wazan.persian_meters import MUSTER, alle_metren


def test_gewichte_vollstaendig():
    g = la.gewichte()
    for s in ("L", "S", "u", "o"):
        assert (s, "L") in g["emission"] and (s, "S") in g["emission"]
    assert ("o", "skip") in g["emission"]
    assert 0 < g["schwelle"] < 2 and g["spanne"] > 0


def test_ordnen_behaelt_die_kandidaten():
    # every pattern scanned exactly is accepted by the rule; ordnen only reorders the candidates
    for name, m in MUSTER[:20]:
        k = alle_metren(tuple(m), 0.85)
        o = la.ordnen(tuple(m), k)
        assert sorted(o) == sorted(k)


def test_genaues_muster_wird_angenommen():
    name, m = MUSTER[0]
    assert any(n == name for n, _ in la.bewerten(tuple(m)))


def test_raster_mit_lexikonlaengen(monkeypatch):
    """TPA_LAENGEN=weich: one field per symbol; an open syllable whose length the lexicon names is l or s, the
    rest stands as weighed without the lexicon. Without the switch there is no grid."""
    from wazan.analyzer import AruzMeterAnalyzer
    zeile = "Бишнав аз най чун ҳикоят мекунад"
    a = AruzMeterAnalyzer()
    ohne = a.analyze_meter(zeile)
    assert ohne.raster == ""
    monkeypatch.setenv("TPA_LAENGEN", "weich")
    mit = a.analyze_meter(zeile)
    assert mit.identified_meter == ohne.identified_meter
    assert len(mit.raster) == len(mit.full_pattern)
    assert all(r == f or (f == "u" and r in "ls") for r, f in zip(mit.raster, mit.full_pattern))
    assert set(mit.raster) & set("ls")


def test_raster_zaehlt_im_gelernten_abgleich():
    """A lexicon length on the matching position scores higher than an open syllable, on the other lower."""
    from wazan.lernabgleich import loglik
    m = tuple("LSLL")
    assert loglik(tuple("lSLX"), m) > loglik(tuple("uSLX"), m) > loglik(tuple("sSLX"), m)
