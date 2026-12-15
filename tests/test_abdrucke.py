"""Reprints and versions in the statistics: a poem printed again is one poem, counted at its first
printing; counted by printing it enters every volume that carries it, and then without a test."""
import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W / "src"))
from wazan.corpus_analysis import compare_groups, group_poems  # noqa: E402
from wazan.corpus_core import Corpus, abdrucke, fassung_frueheren_drucks  # noqa: E402

TEXT = "якум мисраъ\nдуюм мисраъ\nсеюм мисраъ"


def korpus(tmp_path):
    c = Corpus(tmp_path)
    for i in range(5):
        c.add_poem(title=f"Шеър {i}", text=f"{TEXT}\n{i}", author="А", work_title="Аввал",
                   work_kw={"publication_year": 1990})
    for i in range(3):  # reprinted in the second volume
        c.add_poem(title=f"Шеър {i}", text=f"{TEXT}\n{i}", author="А", work_title="Дуюм",
                   work_kw={"publication_year": 2000})
    nav = c.add_poem(title="Нав", text=f"{TEXT}\nтағйир", author="А", work_title="Дуюм",
                     work_kw={"publication_year": 2000})
    p = next(x for x in c.data["poems"] if x["id"] == nav)
    p["fassungen"] = [{"poem_id": "P0001", "werk": "Аввал", "beziehung": "neufassung"}]
    return c, p


def test_wiederabdruck_ist_kein_neues_gedicht(tmp_path):
    c, _ = korpus(tmp_path)
    assert len(c.data["poems"]) == 6
    assert abdrucke(c.data["poems"][0])[0].endswith("1990")
    assert c.statistics()["reprints"] == 3


def test_zaehlung_nach_erstdruck_und_nach_abdruck(tmp_path):
    c, _ = korpus(tmp_path)
    erst = {k: len(v) for k, v in group_poems(c, "work").items()}
    alle = {k: len(v) for k, v in group_poems(c, "work", abdrucke=True).items()}
    assert erst == {"Аввал": 5, "Дуюм": 1}
    assert alle == {"Аввал": 5, "Дуюм": 4}
    assert len(group_poems(c, "author", abdrucke=True)["А"]) == 9


def test_kein_test_bei_zaehlung_nach_abdruck(tmp_path):
    c, _ = korpus(tmp_path)
    res = compare_groups(c, "work", "Аввал", "Дуюм", abdrucke=True)
    assert not any("test" in v for v in res["features"].values())


def test_fassung_eines_frueheren_drucks(tmp_path):
    c, p = korpus(tmp_path)
    assert fassung_frueheren_drucks(p, c.data)
    assert not fassung_frueheren_drucks(c.data["poems"][0], c.data)
