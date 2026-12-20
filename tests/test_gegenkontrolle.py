"""Gegenkontrolle: the model only chooses, both orders must agree, and no run without a good measurement."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts" / "import"))
import gegenkontrolle as G  # noqa: E402


def ki(monkeypatch, waehlen):
    import wazan
    m = SimpleNamespace(lesart_waehlen=lambda bild, k: {"wahl": waehlen(k), "pruefart": "Test"},
                        erreichbar=lambda: "Test", pruefart=lambda name, modell: "Test")
    monkeypatch.setattr(wazan, "ki", m, raising=False)
    monkeypatch.setitem(sys.modules, "wazan.ki", m)


def test_beide_reihenfolgen(monkeypatch):
    ki(monkeypatch, lambda k: k.index("ҳар"))
    assert G.fragen(None, "ҳар", "хар")[0] == "a"
    assert G.fragen(None, "хар", "ҳар")[0] == "b"
    ki(monkeypatch, lambda k: 0)                      # always the first one: no reading of the image
    assert G.fragen(None, "ҳар", "хар")[0] == "unklar"
    ki(monkeypatch, lambda k: None)
    assert G.fragen(None, "ҳар", "хар")[0] == "unklar"


def test_tauschen():
    assert G.tauschen("Ҳар рӯз", "ҳ", "х") == "Хар рӯз"
    assert G.tauschen("Ҳар рӯз", "ӯ", "у") == "Ҳар руз"
    assert G.tauschen("дил", "ӯ", "у") is None


@pytest.mark.parametrize("falsch, frei", [(1, True), (9, False)])
def test_lauf_nur_nach_messung(monkeypatch, tmp_path, falsch, frei):
    monkeypatch.setattr(G, "AUS", tmp_path)
    ki(monkeypatch, lambda k: 0)
    with pytest.raises(SystemExit):
        G.lauf()
    G.anhaengen(tmp_path / "messung.tsv", G.KOPF_MESSUNG,
                {"paar": "alle", "zeilen": 100, "richtig": 90, "falsch": falsch, "unklar": 0, "pruefart": "Test"})
    assert G.freigegeben() == ({"Test"} if frei else set())
