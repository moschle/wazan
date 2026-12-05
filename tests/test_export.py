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
        assert "text" not in p
    roh = EXPORT.read_text(encoding="utf-8")
    for w in VERALTET:
        assert w not in roh


def test_restore_sicher(tmp_path):
    """A snapshot is restored to the target; paths outside it are refused."""
    import io
    import tarfile
    from knowledge_export import restore_snapshot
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
