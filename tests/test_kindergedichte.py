"""Kindergedichte: die Liste der ausgewiesenen Bände und Abteilungen und was die App daraus macht."""
import json
from pathlib import Path

import pytest

from wazan import kindergedichte as kg
from wazan.corpus_analysis import compare_groups, group_poems
from wazan.corpus_core import Corpus

W = Path(__file__).resolve().parent.parent


def stueck(quelle, seite, **mehr):
    return {"contributor": {"source_filename": quelle, "page": seite}, **mehr}


def test_seiten_grenzen():
    atoi = "zulfiya-atoi__devoni-zulf"
    assert [kg.ist_kindergedicht(stueck(atoi, s)) for s in (453, 454, 474, 475, None)] == [False, True, True, False, False]
    assert kg.ist_kindergedicht(stueck("gulnazar-keldi__daryoi-kucha", None))   # ganzer Band
    assert not kg.ist_kindergedicht(stueck("anderer-band", 460))
    assert not kg.ist_kindergedicht({})


def test_abdruck_im_kinderteil_zaehlt():
    werk = "W_zulfiya-atoi_девони-зулф_2009"
    assert kg.ist_kindergedicht(stueck("frueherer-band", 3, attestations=[{"work_id": werk, "page": 460}]))
    assert not kg.ist_kindergedicht(stueck("frueherer-band", 3, attestations=[{"work_id": werk, "page": 100}]))
    assert not kg.ist_kindergedicht(stueck("frueherer-band", 3, attestations=[{"work_id": werk}]))


def test_liste_passt_zu_den_oeffentlichen_daten():
    """Jeder Eintrag trägt einen Beleg oder seine Grundlage, kennt sein Werk und trifft Gedichte."""
    daten = json.loads((W / "tajik_corpus/exports/features_public.json").read_text(encoding="utf-8"))
    werke = {p["work_id"] for p in daten["poems"]}
    treffer = [t["quelle"] for p in daten["poems"] if (t := kg.teil_von(p))]
    for teil in kg.teile():
        assert teil["beleg"] or teil.get("grundlage")
        assert teil["werk"] in werke
        assert treffer.count(teil["quelle"]) >= 5
        assert kg.im_werk(teil["werk"]) is teil


@pytest.fixture
def korpus(tmp_path):
    c = Corpus(tmp_path / "korpus")
    for i in range(3):
        c.add_poem(title=f"Т{i}", text=f"Як мисраъ ҳаст {'а' * (i + 1)},\nДигар мисраъ ҳаст.", author="Шоир", work_title="Китоб",
                   analysis={"meter_analysis": {}}, contributor={"anonymous": True})
    c.data["poems"][0]["contributor"].update(source_filename="gulnazar-keldi__boroni-besaranjom", page=4)
    return c


def test_gruppen(korpus):
    assert {k: len(v) for k, v in group_poems(korpus, "children").items()} == {"children": 1, "other": 2}
    r = compare_groups(korpus, "children", "children", "other")
    assert (r["n_a"], r["n_b"]) == (1, 2)
