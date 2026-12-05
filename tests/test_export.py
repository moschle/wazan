"""The public export follows the current feature schema and contains no poem texts."""
import json, sys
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
