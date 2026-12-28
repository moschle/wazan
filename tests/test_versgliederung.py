"""Versgliederung (Schicht A gelesen, Schicht B errechnet), Stand 28.12.2026.

Die Entscheidung der Schicht B wird hier mit erfundenen Zwischenergebnissen geprüft, ohne Korpustext:
erst die gedruckten Zeilen, die Fügung nur als zweiter Versuch, nie ein gefundenes Maß abgeben."""
import logging
from types import SimpleNamespace

import pytest

from wazan import versgliederung as VG
from wazan.analyzer import EnhancedTajikPoemAnalyzer

logging.disable(logging.WARNING)
TEXT = "Зеро ки дар ин ҷо ҳама гул хандаву гирён,\nАз боғ гузаштему ба сӯи ту расидем.\n" * 3


def ergebnis(maß="unknown", anteil=0.0, abweichung=0.0, zeilen=10, frei=False):
    s = SimpleNamespace(aruz_analysis=SimpleNamespace(identified_meter=maß), meter_share=anteil,
                        line_deviation=abweichung, lines=zeilen, is_free_verse=frei)
    return SimpleNamespace(structural=s, name=maß)


@pytest.fixture
def an(monkeypatch):
    monkeypatch.setenv("TPA_VERSGLIEDERUNG", "1")
    return EnhancedTajikPoemAnalyzer(enable_corpus=False)


def mit(an, r0, r1, aufrufe):
    echt = an.analyze_poem

    def ersatz(text, verse=None, _gliedern=None):
        if _gliedern is None:
            return echt(text, verse)
        aufrufe.append(_gliedern)
        return r1 if _gliedern else r0
    an.analyze_poem = ersatz
    return an


def test_nach_gruppen_fuegt_und_laesst_strophen():
    text = "а б\nв г\n\nд е\nж"
    assert VG.nach_gruppen(text, [[1, 2], [3], [4]]) == "а б в г\n\nд е\nж"
    assert VG.nach_gruppen(text, [[3, 4]]) == "а б\nв г\n\nд е ж"


def test_schalter_ist_standardmaessig_aus(monkeypatch):
    monkeypatch.delenv("TPA_VERSGLIEDERUNG", raising=False)
    assert VG.schalter() is False


def test_tragendes_maß_bleibt_ohne_zweiten_versuch(an):
    aufrufe = []
    r0 = ergebnis("ramal musamman maḥdhūf", 0.95, 0.05)
    assert mit(an, r0, ergebnis("hazaj musaddas"), aufrufe).analyze_poem(TEXT) is r0
    assert aufrufe == [False]


def test_fuegung_gewinnt_wo_kein_maß_war(an):
    # wie P20123: gedruckt kein Maß, gefügt fünfmal mafāʿīlun
    aufrufe = []
    r1 = ergebnis("hazaj 5×mafāʿīlun", 0.98, zeilen=6)
    assert mit(an, ergebnis(), r1, aufrufe).analyze_poem(TEXT) is r1
    assert aufrufe == [False, True]


def test_nie_ein_gefundenes_maß_abgeben(an):
    r0 = ergebnis("ramal musamman maḥdhūf", 0.7, 0.3)
    assert mit(an, r0, ergebnis(), []).analyze_poem(TEXT) is r0


def test_anderes_grundmaß_oder_kaum_besser_bleibt_gedruckt(an):
    r0 = ergebnis("ramal musamman maḥdhūf", 0.7, 0.3)
    assert mit(an, r0, ergebnis("hazaj musaddas", 0.99), []).analyze_poem(TEXT) is r0
    assert mit(an, r0, ergebnis("ramal musaddas", 0.8), []).analyze_poem(TEXT) is r0
    r1 = ergebnis("ramal musaddas maḥdhūf", 0.9)
    assert mit(an, r0, r1, []).analyze_poem(TEXT) is r1


def test_verszahl_nicht_unter_die_haelfte(an):
    r0 = ergebnis(zeilen=10)
    assert mit(an, r0, ergebnis("hazaj musaddas", 1.0, zeilen=4), []).analyze_poem(TEXT) is r0


def test_freivers_befund_geht_vor_halber_fuegung(an):
    # Nimāʾī: gefügte Zeilen gleichen wechselnde Fußzahlen nur teilweise aus
    r0 = ergebnis(frei=True)
    assert mit(an, r0, ergebnis("ramal murabbaʿ sālim", 0.8), []).analyze_poem(TEXT) is r0
    r1 = ergebnis("ramal murabbaʿ sālim", 0.9)
    assert mit(an, r0, r1, []).analyze_poem(TEXT) is r1


def test_gelesene_gliederung_geht_vor(an):
    aufrufe = []
    mit(an, ergebnis(), ergebnis("hazaj musaddas", 1.0), aufrufe)
    EnhancedTajikPoemAnalyzer.analyze_poem(an, TEXT, verse=[[1, 2]])
    assert True not in aufrufe          # keine errechnete Fügung neben der gelesenen


@pytest.mark.parametrize("zahl, erwartet", [(2.5, "Maß unsicher 2.5×mustafʿilun"), (4, "rajaz 4×mustafʿilun")])
def test_halber_fuss_heisst_maß_unsicher(an, monkeypatch, zahl, erwartet):
    import wazan.persian_meters as PM
    monkeypatch.setattr(PM, "fuss_der_zeile", lambda sym: ("mustafʿilun", 1.0, zahl))
    sa = an.structural_analyzer
    monkeypatch.setattr(sa.aruz_analyzer, "analyze_meter", lambda l: None)
    sa.aruz_analyzer._letzte_symbole = list("LLSL")
    assert sa._fussmass(["x"] * 5).identified_meter == erwartet


def test_paarregel_bleibt_im_ersten_versuch(an, monkeypatch):
    # Der Versuch mit den gedruckten Zeilen rechnet wie ohne Schalter: die alte Paarregel (zwei kurze Druckzeilen
    # = ein Halbvers) und das Anfügen klein beginnender Zeilen bleiben dort in Kraft.
    gesehen = []
    echt = an.structural_analyzer.aruz_analyzer.analyze_meter
    monkeypatch.setattr(an.structural_analyzer.aruz_analyzer, "analyze_meter",
                        lambda l: gesehen.append(VG.aktiv()) or echt(l))
    EnhancedTajikPoemAnalyzer.analyze_poem(an, TEXT, None, _gliedern=False)
    assert gesehen and not any(gesehen)
    gesehen.clear()
    EnhancedTajikPoemAnalyzer.analyze_poem(an, TEXT, None, _gliedern=True)
    assert gesehen and all(gesehen)


def _gelesen(an, ra, rb):
    echt = an.analyze_poem

    def ersatz(text, verse=None, _gliedern=None):
        if verse or _gliedern is None:
            return echt(text, verse)
        return ra if _gliedern == "gelesen" else rb
    an.analyze_poem = ersatz
    return an


def test_gelesene_gliederung_gilt_ohne_paarregel(an):
    ra, rb = ergebnis("hazaj 5×mafāʿīlun", 1.0), ergebnis("unknown")
    assert _gelesen(an, ra, rb).analyze_poem(TEXT, [[1, 2]]) is ra


@pytest.mark.parametrize("ra,rb", [
    (ergebnis("unknown"), ergebnis("ramal musamman", 0.9)),                           # Maß ginge verloren
    (ergebnis("ramal", 0.5, frei=True), ergebnis("ramal musamman", 0.9)),             # gebunden würde frei
])
def test_gelesene_gliederung_verschlechtert_nicht(an, ra, rb):
    assert _gelesen(an, ra, rb).analyze_poem(TEXT, [[1, 2]]) is rb
