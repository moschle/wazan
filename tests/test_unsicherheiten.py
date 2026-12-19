"""Uncertain places are kept with the poem, listed without wording, and never reach the public export."""
import sys
from pathlib import Path

import pytest

from wazan import unsicherheiten as U
from wazan.corpus_core import without_single_verses
from wazan.knowledge_export import PRIVATE_POEM_FIELDS

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts/import"))


def gedicht():
    return {"id": "P1", "work_id": "W1", "text": "як ду се\nчор панҷ", "contributor": {"source_filename": "a"}}


def test_eintrag_nur_bekannte_arten():
    with pytest.raises(ValueError):
        U.eintrag(1, "vielleicht", "2026-12-19")
    with pytest.raises(ValueError):
        U.eintrag(1, "text", "2026-12-19", gemeldet="Leser")


def test_gleiche_stelle_nur_einmal():
    p = gedicht()
    for wer in ("a", "b"):
        U.vermerken(p, U.eintrag(2, "Lesung strittig", "2026-12-19", wer, wort=2))
    assert len(p[U.FELD]) == 1 and p[U.FELD][0]["notiz"] == "b" and p[U.FELD][0]["art"] == "lesung"
    assert U.stelle(p, p[U.FELD][0]) == "панҷ"
    assert U.je_band([p, gedicht()])["a"]["stellen"] == 1


def test_liste_ohne_verstext():
    import unsicherheiten_liste as L
    p = gedicht()
    U.vermerken(p, U.eintrag(1, "Lesung strittig", "2026-12-19", wort=1))
    z = L.baende([p, gedicht()], {"a": {"dpi": "300", "quelle": "a.pdf"}}, {"W1": {"title": "T"}})
    assert z[0][:6] == ["a", "T", "", 1, 1, 100.0] and "як" not in str(z)


def test_gegenpruefung_findet_die_zeile():
    import unsicherheiten_liste as L
    p = gedicht()
    U.vermerken(p, U.eintrag(1, "Lesung strittig", "2026-12-19", wort=1))
    assert U.gegenpruefen([p], ["чор панҷ", "йак ду се"], L.aehnlich)[0][3] == "йак ду се"
    assert U.gegenpruefen([p], ["чизи дигар"], L.aehnlich)[0][3] is None


def test_nicht_im_oeffentlichen_export():
    assert U.FELD in PRIVATE_POEM_FIELDS


def test_ohne_einzelverse():
    assert without_single_verses([{"form": "einzelvers"}, {"form": None}, {}]) == [{"form": None}, {}]
