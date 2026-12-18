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
