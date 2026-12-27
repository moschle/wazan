"""The public export follows the current feature schema and contains no poem texts."""
import json
from pathlib import Path
import pytest

W = Path(__file__).resolve().parent.parent
EXPORT = W / "tajik_corpus/exports/features_public.json"
PFLICHT = {"meter", "meter_share", "meter_status", "meter_status_auto", "meter_status_source", "lines", "mtld"}
VERALTET = {"meter_accuracy", "meter_confidence", "free_verse_confidence", "prose_poetry_score",
            "primary_theme", "themes"}


@pytest.mark.skipif(not EXPORT.exists(), reason="no export")
def test_schema():
    d = json.loads(EXPORT.read_text(encoding="utf-8"))
    for p in d["poems"]:
        keys = set(p["features"])
        assert PFLICHT <= keys, p["id"]
        assert not (VERALTET & keys), p["id"]
        assert not {"text", "beitext", "motto"} & set(p), p["id"]   # wording stays local
    roh = EXPORT.read_text(encoding="utf-8")
    for w in VERALTET:
        assert w not in roh


def test_restore_sicher(tmp_path):
    """A snapshot is restored to the target; paths outside it are refused."""
    import io
    import tarfile
    from wazan.knowledge_export import restore_snapshot
    gut, boese = tmp_path / "gut.tar.gz", tmp_path / "boese.tar.gz"
    for arc, name in ((gut, "data/wortfelder.json"), (boese, "../ausserhalb")):
        with tarfile.open(arc, "w:gz") as t:
            info = tarfile.TarInfo(name)
            info.size = 2
            t.addfile(info, io.BytesIO(b"{}"))
    ziel = tmp_path / "ziel"
    ziel.mkdir()
    restore_snapshot(gut, ziel)
    assert (ziel / "data" / "wortfelder.json").read_text() == "{}"
    with pytest.raises(RuntimeError):
        restore_snapshot(boese, ziel)
    assert not (tmp_path / "ausserhalb").exists()


def test_bereinigen_behaelt_herkunft():
    """Cleaning an old export keeps who computed the classifications and records who cleaned it."""
    from wazan.knowledge_export import PUBLIC_SCHEMA_VERSION, clean_public
    from wazan.corpus_core import software_version
    alt = {"schema_version": "3.0.0", "metadata": {"software_version": "2.1.0 (3fccae9)"},
           "statistics": {"by_form": {"free_verse": 2, "no_fixed_form": 1, "rubai": 3}},
           "neologisms_by_work": {"W": {"x": 1}},
           "poems": [{"features": {"stanza_form": "free_verse", "neologism_count": 10, "meter_status": "identified"},
                      "analysis": {"structural": {"is_free_verse": True, "meter_share": 1.0},
                                   "content": {"persian_arabic_ratio": 0.1, "total_words": 5}}}]}
    d = clean_public(alt)
    assert d["metadata"]["software_version"] == "2.1.0 (3fccae9)"
    assert d["metadata"]["exported_with"] == software_version()
    assert d["schema_version"] == PUBLIC_SCHEMA_VERSION
    assert d["statistics"]["by_form"] == {"no_fixed_form": 3, "rubai": 3}
    f, a = d["poems"][0]["features"], d["poems"][0]["analysis"]
    assert f == {"stanza_form": "no_fixed_form", "meter_status": "identified"}
    assert "is_free_verse" not in a["structural"] and "persian_arabic_ratio" not in a["content"]
    assert "not_in_lexicon_by_work" in d and "neologisms_by_work" not in d
    assert clean_public(alt) == d  # idempotent
    neu = clean_public({"poems": []})
    assert neu["metadata"]["software_version"] == "unknown"


def test_version_alter_gedichte_nicht_ueberschrieben(tmp_path):
    """Poems without a stamp next to stamped ones: the export says 'mixed', not the new version."""
    from wazan.knowledge_export import export_public_features
    from wazan.corpus_core import Corpus
    c = Corpus(tmp_path / "k")
    c.add_poem(title="a", text="Як мисраъ\nДу мисраъ", author="A", work_title="W")
    assert c.data["poems"][-1]["analysed_with"] is None  # no analysis, no credit
    master = {"metadata": {"software_version": "2.1.0"},
              "poems": [{"text": "x", "analysis": {"a": 1}}, {"text": "y", "analysis": {"a": 1}, "analysed_with": "2.2.0 (abc)"},
                        {"text": "z", "analysis": {}, "analysed_with": None}]}
    p = tmp_path / "master.json"
    p.write_text(json.dumps(master), encoding="utf-8")
    out = json.loads(export_public_features(p, tmp_path / "out.json").read_text(encoding="utf-8"))
    assert out["metadata"]["software_version"].startswith("mixed")
    assert out["metadata"]["software_version_unstamped"] == "2.1.0"


def test_durchsicht_ohne_verswoerter(tmp_path):
    """The words corrected at the page image are verse text: the export keeps only counts per kind."""
    from wazan.knowledge_export import export_public_features
    master = {"poems": [{"text": "x", "typografie": {"datum": "2026-12-18", "berichtigt": {},
              "durchsicht": [{"alt": "Їаги", "neu": "Таги", "art": "ocr"},
                             {"alt": "ї", "neu": "", "art": "rauschen"},
                             {"alt": "мурѓи", "neu": "мурги", "art": "ocr"}]}}]}
    p = tmp_path / "master.json"
    p.write_text(json.dumps(master, ensure_ascii=False), encoding="utf-8")
    roh = export_public_features(p, tmp_path / "out.json").read_text(encoding="utf-8")
    assert "Таги" not in roh and "мурги" not in roh
    t = json.loads(roh)["poems"][0]["typografie"]
    assert t["durchsicht_seitenbild"] == {"ocr": 2, "rauschen": 1} and "durchsicht" not in t


def test_restore_sichert_ersetzte_dateien(tmp_path):
    """Was ein Snapshot ersetzt, liegt danach unter seinem Pfad im Sicherungsordner."""
    import tarfile

    from wazan.knowledge_export import restore_snapshot
    ziel = tmp_path / "ziel"
    (ziel / "exports").mkdir(parents=True)
    (ziel / "exports" / "a.txt").write_text("alt")
    quelle = tmp_path / "quelle" / "exports"
    quelle.mkdir(parents=True)
    (quelle / "a.txt").write_text("neu")
    (quelle / "b.txt").write_text("dazu")
    archiv = tmp_path / "s.tar.gz"
    with tarfile.open(archiv, "w:gz") as tar:
        tar.add(quelle, arcname="exports")
    assert restore_snapshot(archiv, ziel, sicherung=tmp_path / "vorher") == 1
    assert (ziel / "exports" / "a.txt").read_text() == "neu"
    assert (tmp_path / "vorher" / "exports" / "a.txt").read_text() == "alt"


def test_abweichungen_bis_zu_einem_drittel_des_gedichts():
    from wazan.knowledge_export import clean_public
    lang = "як ду се чор панҷ шаш"
    p = {"poems": [{"id": "P1", "features": {"words": 24}, "attestations": [
        {"work_id": "W", "geaendert": 0.4, "stellen": [[lang, "дил"], ["", " ".join([lang] * 2)], ["дил", "ҷон"]]},
        {"work_id": "U", "stellen": [[lang, "дил"]]}, {"work_id": "V"}]}]}
    belege = clean_public(p)["poems"][0]["attestations"]
    # a third are 8 words: 1 + 6, the passage found in two volumes counted once; the 12 words are left out
    assert belege[0]["stellen"] == [[lang, "дил"], ["дил", "ҷон"]] and belege[1]["stellen"] == [[lang, "дил"]]
    assert belege[0]["stellen_gesperrt"] == [[0, 12]] and "stellen_gesperrt" not in belege[1]
    assert belege[0]["geaendert"] == 0.4 and "stellen" not in belege[2]
    vorher = json.dumps(p["poems"])
    assert json.dumps(clean_public(p)["poems"]) == vorher  # repeatable


def test_abweichung_wird_zitiert_wie_gedruckt():
    from wazan.knowledge_export import _im_wortlaut
    text = "Эй дил,\nДар чашми Ту нур аст!"
    assert _im_wortlaut("дил дар чашми", text) == "дил, / Дар чашми"
    assert _im_wortlaut("ту", text) == "Ту" and _im_wortlaut("", text) == "" and _im_wortlaut("ҷон", text) == "ҷон"

