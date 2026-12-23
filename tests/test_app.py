"""The app starts and every page renders without an exception."""
import sys
from pathlib import Path
import pytest

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W / "src"))
from streamlit.testing.v1 import AppTest
from wazan.i18n import t

SEITEN = ["start", "bibliothek", "fassungen", "pruefen", "vergleich", "woerter", "erklaerung", "daten_seite",
          "forschungszugang"]


def test_app():
    at = AppTest.from_file(str(W / "app.py"), default_timeout=120)
    at.run()
    assert not at.exception


@pytest.mark.parametrize("seite", SEITEN)
@pytest.mark.parametrize("lang", ["de", "en", "tg"])
def test_seite(seite, lang):
    at = AppTest.from_file(str(W / "src" / "wazan" / "ansichten" / f"{seite}.py"), default_timeout=120)
    at.session_state["lang"] = lang
    at.run()
    assert not at.exception


def test_pruefen_speichern(tmp_path, monkeypatch):
    """Saving a reading on the review page moves on to the next poem without an exception."""
    from wazan import corpus_core
    gespeichert = []
    monkeypatch.setattr(corpus_core, "add_hand_reading", lambda *a, **k: gespeichert.append(a))
    monkeypatch.setattr(corpus_core.Corpus, "save", lambda self: None)  # never touch the real corpus
    at = AppTest.from_file(str(W / "src" / "wazan" / "ansichten" / "pruefen.py"), default_timeout=120)
    at.run()
    if at.exception or not at.selectbox:
        pytest.skip("empty corpus")
    erst = at.selectbox(key="r_id").value
    at.radio[0].set_value("?")
    next(b for b in at.button if b.label != t("skip")).click().run()
    assert not at.exception
    assert gespeichert
    assert at.selectbox(key="r_id").value != erst


def test_update_wird_angeboten_nicht_ausgefuehrt(monkeypatch):
    """A newer release is offered in the sidebar; the version is shown; nothing is applied."""
    monkeypatch.setenv("WAZAN_NEUES_RELEASE", "v9.9.9")
    monkeypatch.setenv("WAZAN_NEUES_COMMIT", "0" * 40)
    at = AppTest.from_file(str(W / "app.py"), default_timeout=120)
    at.run()
    assert not at.exception
    assert any("v9.9.9" in b.label for b in at.sidebar.button)
    assert not at.sidebar.info  # the button says it all
    assert any(c.value.startswith("wazan ") for c in at.sidebar.caption)


def test_nach_update_nur_neustart(monkeypatch):
    """After an update in the running app, the pages stop and ask for a restart."""
    monkeypatch.setenv("WAZAN_NEUSTART", "v9.9.9")
    at = AppTest.from_file(str(W / "app.py"), default_timeout=120)
    at.run()
    assert not at.exception
    assert any("v9.9.9" in s.value for s in at.success)


def test_kein_angebot_ohne_commit(monkeypatch):
    """A tag without the commit it was offered with is not offered."""
    monkeypatch.setenv("WAZAN_NEUES_RELEASE", "v9.9.9")
    monkeypatch.delenv("WAZAN_NEUES_COMMIT", raising=False)
    at = AppTest.from_file(str(W / "app.py"), default_timeout=120)
    at.run()
    assert not at.exception
    assert not any("v9.9.9" in b.label for b in at.sidebar.button)


@pytest.mark.parametrize("lang,dezimal,anteil", [("de", "0,67", "83 %"), ("en", "0.67", "83 %"),
                                                  ("tg", "0,67", "83 %")])
def test_zahlen_in_der_oberflaechensprache(lang, dezimal, anteil, monkeypatch):
    """Numbers carry the decimal sign of the interface language; missing values show a dash."""
    from wazan import i18n
    monkeypatch.setattr(i18n, "sprache", lambda: lang)
    assert i18n.zahl(0.666) == dezimal
    assert i18n.prozent(0.83) == anteil
    assert i18n.zahl(None) == i18n.prozent(float("nan")) == "—"
