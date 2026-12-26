"""Bände mit nur_lokal bleiben im Korpus auf dem Rechner und kommen in keine öffentliche Datei."""
import copy
import json
import sys
from pathlib import Path

import pytest

from wazan import knowledge_export as ke
from wazan import wortindex as wi
from wazan.corpus_core import Corpus, oeffentlich

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts" / "import"))

GEHEIM = ("Нигорахон", "Махфикитоб", "Дигаркитоб", "Танҳошоир", "махфивожа")


def _korpus(ordner, mit_lokal=True):
    c = Corpus(ordner)

    def dazu(titel, text, autor, werk):
        return c.add_poem(title=titel, text=text, author=autor, work_title=werk, analysis={"meter_analysis": {}},
                          contributor={"anonymous": True, "source_filename": werk})
    dazu("Баҳор", "Баҳор омад ба боғи мо,\nГул омад дар суроғи мо.", "Шоир", "Китоб")
    if not mit_lokal:
        return c
    dazu("Нигорахон", "Баҳор омад махфивожа,\nСухан гуфтам махфивожа.", "Шоир", "Махфикитоб")
    dazu("Нигорахон дуюм", "Шаб омад ба махфивожа,\nСаҳар рафт аз махфивожа.", "Танҳошоир", "Дигаркитоб")
    # derselbe Text wie im öffentlichen Band: ein Beleg am vorhandenen Gedicht
    dazu("Нигорахон сеюм", "Баҳор омад ба боғи мо,\nГул омад дар суроғи мо.", "Шоир", "Махфикитоб")
    lokal = {k for k, w in c.data["works"].items() if w["title"] != "Китоб"}
    for k in lokal:
        c.data["works"][k]["nur_lokal"] = True
    for p in c.data["poems"]:
        if p["work_id"] in lokal:
            p["nur_lokal"] = True
        for a in p["attestations"]:
            if a["work_id"] in lokal:
                a["nur_lokal"] = True
    return c


def _export(c, tmp_path, monkeypatch, name):
    c.save()
    monkeypatch.setattr(ke, "ROOT", c.root.parent)
    return ke.export_public_features(c.path, tmp_path / name).read_text(encoding="utf-8")


def test_export_wie_ohne_die_lokalen_baende(tmp_path, monkeypatch):
    mit = _export(_korpus(tmp_path / "a" / "tajik_corpus"), tmp_path, monkeypatch, "mit.json")
    ohne = _export(_korpus(tmp_path / "b" / "tajik_corpus", False), tmp_path, monkeypatch, "ohne.json")
    assert not [w for w in (*GEHEIM, "nur_lokal") if w.lower() in mit.lower()]
    a, b = json.loads(mit), json.loads(ohne)
    for k in ("statistics", "timeline", "works", "authors", "vocabulary", "vocabulary_by_work"):
        assert json.dumps(a[k], sort_keys=True).replace(" ", "") == json.dumps(b[k], sort_keys=True).replace(" ", ""), k
    assert [p["id"] for p in a["poems"]] == [p["id"] for p in b["poems"]]
    assert len(a["poems"][0]["attestations"]) == 1


def test_wortindex_ohne_lokale_baende(tmp_path):
    c = _korpus(tmp_path / "k")
    assert wi.schreiben(c.data, tmp_path / "index")["gedichte"] == 1
    for name in (wi.FORMEN, wi.GEDICHTE, wi.DRUCKE):
        inhalt = (tmp_path / "index" / name).read_text(encoding="utf-8").lower()
        assert not [w for w in GEHEIM if w.lower() in inhalt], name


@pytest.mark.parametrize("stelle", ["werk", "gedicht"])
def test_eine_marke_genuegt(tmp_path, stelle):
    """Fehlt die Marke an einer Stelle, bleibt der Band trotzdem draußen."""
    c = _korpus(tmp_path / "k")
    if stelle == "werk":                       # nur das Werk trägt die Marke
        for p in c.data["poems"]:
            p.pop("nur_lokal", None)
            for a in p["attestations"]:
                a.pop("nur_lokal", None)
    else:                                      # nur Gedichte und Belege tragen sie
        for w in c.data["works"].values():
            w.pop("nur_lokal", None)
    d = oeffentlich(c.data)
    assert [p["title"] for p in d["poems"]] == ["Баҳор"]
    assert len(d["poems"][0]["attestations"]) == 1
    assert [w["title"] for w in d["works"].values()] == ["Китоб"]
    assert [a["name"] for a in d["authors"].values()] == ["Шоир"]


def test_korpus_bleibt_unveraendert(tmp_path):
    c = _korpus(tmp_path / "k")
    vorher = copy.deepcopy(c.data)
    oeffentlich(c.data)
    assert c.data == vorher
    ohne = _korpus(tmp_path / "o", False).data
    assert oeffentlich(ohne) is ohne           # ohne Marke dieselben Daten


def test_bandvermerke_ohne_lokale_baende(tmp_path):
    import band_vermerke
    c = _korpus(tmp_path / "k")
    assert set(band_vermerke.vermerke(oeffentlich(c.data), {}, {}, {})) == {"Китоб"}
