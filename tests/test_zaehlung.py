"""Zähleinheit: Abschnitte und Reihenstücke zählen einzeln, tragen teil_von; Anteile nach Gedichten und Verszeilen."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts" / "import"))

from wazan.corpus_core import free_verse_shares  # noqa: E402


def _p(status, zeilen):
    return {"features": {"meter_status": status, "lines": zeilen}}


def test_anteile_nach_gedichten_und_zeilen():
    s = free_verse_shares([_p("free_verse", 4), _p("identified", 36)])
    # without an end-rhyme field the second reading equals the first
    assert s == {"poems": 2, "lines": 40, "by_poems": 0.5, "by_lines": 0.1,
                 "without_continuous_rhyme_by_poems": 0.5, "without_continuous_rhyme_by_lines": 0.1}


def test_anteile_leer():
    assert free_verse_shares([]) == {"poems": 0, "lines": 0, "by_poems": None, "by_lines": None,
                                     "without_continuous_rhyme_by_poems": None,
                                     "without_continuous_rhyme_by_lines": None}


def test_teil_von_bei_abschnitten_und_reihen():
    from trennen import bloecke
    gedichte = [
        {"page": 10, "title": "Оғоз", "lines": ["а", "б"], "lpages": [10, 10]},
        {"page": 11, "title": "Боби дуюм", "lines": ["в", "г"], "lpages": [11, 11]},
        {"page": 20, "title": "ДУБАЙТИҲО", "lines": ["1", "2", "3", "4", "5", "6", "7", "8"], "lpages": [20] * 8},
    ]
    korr = [{"s": 10, "bis": 11, "a": "block", "titel": "Достон", "abschnitte": True},
            {"s": 20, "a": "je", "n": 4}]
    out = bloecke(gedichte, korr)
    assert [p.get("teil_von") for p in out] == ["Достон", "Достон", "ДУБАЙТИҲО", "ДУБАЙТИҲО"]
    assert len(out) == 4


def test_block_ohne_abschnitte_ohne_teil_von():
    from trennen import bloecke
    gedichte = [{"page": 5, "title": "Як", "lines": ["а"], "lpages": [5]},
                {"page": 6, "title": "Ду", "lines": ["б"], "lpages": [6]}]
    out = bloecke(gedichte, [{"s": 5, "bis": 6, "a": "block", "titel": "Достон"}])
    assert len(out) == 1 and "teil_von" not in out[0]


def test_aphorismen_zaehlen_nicht(tmp_path, monkeypatch):
    """Ein als Aphorismus markiertes Stück bleibt im Korpus, zählt aber in keiner Zahl und
    steht im öffentlichen Export nur als gekennzeichneter Eintrag ohne Wortlaut."""
    import json

    from wazan import knowledge_export as ke
    from wazan.corpus_core import Corpus, counted

    c = Corpus(tmp_path / "korpus")
    for i, text in enumerate(["Як мисраъ ҳаст,\nДигар мисраъ ҳаст.", "Хандаи гул марги гулро мекунад наздик."]):
        c.add_poem(title=f"Т{i}", text=text, author="Шоир", work_title="Китоб",
                   analysis={"meter_analysis": {}}, contributor={"anonymous": True})
    c.data["poems"][1]["form"] = "aphorismus"
    assert len(counted(c.data["poems"])) == 1
    s = c.statistics()
    assert s["poems"] == 1 and s["not_counted"] == 1 and sum(s["by_meter_status"].values()) == 1
    c.save()
    master = next((tmp_path / "korpus").rglob("corpus.json"))
    monkeypatch.setattr(ke, "ROOT", tmp_path / "nichts")
    aus = ke.export_public_features(master, tmp_path / "export.json").read_text(encoding="utf-8")
    daten = json.loads(aus)
    assert len(daten["poems"]) == 1 and "Хандаи гул" not in aus and "Т1" not in aus
    e, = daten["not_counted"]
    assert e["form"] == "aphorismus" and e["work_id"] in daten["works"]
    assert set(e) == {"id", "form", "author_id", "work_id", "attestations", "lines", "text_sha256"}
