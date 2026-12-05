"""The app starts and every page renders without an exception."""
import sys
from pathlib import Path
import pytest

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W))
from streamlit.testing.v1 import AppTest

SEITEN = ["start", "korpus", "vergleich", "methode", "daten_seite", "hinzufuegen", "gedicht"]


def test_app():
    at = AppTest.from_file(str(W / "app.py"), default_timeout=120)
    at.run()
    assert not at.exception


@pytest.mark.parametrize("seite", SEITEN)
@pytest.mark.parametrize("lang", ["de", "en", "tg"])
def test_seite(seite, lang):
    at = AppTest.from_file(str(W / "ansichten" / f"{seite}.py"), default_timeout=120)
    at.session_state["lang"] = lang
    at.run()
    assert not at.exception
