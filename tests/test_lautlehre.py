"""Lautlehre vom 18.12.2026: Silbentrennung ohne Anlautcluster, Elision mit Bindestrich."""
import logging

from wazan.analyzer import AruzMeterAnalyzer

logging.disable(logging.WARNING)


def silben(text):
    a = AruzMeterAnalyzer()
    a.analyze_meter(text)
    return [s for s, _ in a._letzte_silben], "".join(a._letzte_symbole)


def test_kein_anlautcluster(monkeypatch):
    s, sym = silben("Доди тараб дод шабе чандро.")
    assert "чанд" in s and "дро" not in s
    assert len(sym) == 11          # чанд = lang + kurz: das Maß (LSSLLSSLLSL) hat 11 Stellen
    monkeypatch.setenv("TPA_ANLAUTCLUSTER", "1")
    s, sym = silben("Доди тараб дод шабе чандро.")
    assert "дро" in s and len(sym) == 10


def test_drei_konsonanten():
    s, _ = silben("Ҳама размгаҳ омадӣ")
    assert "разм" in s


def test_elision_mit_bindestrich(monkeypatch):
    s, _ = silben("Чист, к- онро аз ӯ ҷабоят нест?!")
    assert "кон" in s and "к" not in s
    s, _ = silben("рав, к - он ёр")
    assert "кон" in s
    monkeypatch.setenv("TPA_OHNE_BINDESTRICH_ELISION", "1")
    s, _ = silben("рав, к - он ёр")
    assert "кон" not in s


def _zeile(mass, silben, acc=0.95):
    from wazan.analyzer import AruzAnalysis, MeterConfidence
    return AruzAnalysis(identified_meter=mass, meter_arabic="", pattern_match="", full_pattern="",
                        confidence=MeterConfidence.MEDIUM, pattern_accuracy=acc, variations_detected=[],
                        line_scansion=[None] * silben, caesura_positions=[], feet_breakdown=[],
                        alternative_meters=[])


def test_zeilenlaenge_kurze_zufallstreffer(monkeypatch):
    """40 % der Zeilen, aber nur kurze: kein Maß; gleich lange Zeilen bleiben gebunden."""
    from wazan.analyzer import StructuralAnalyzer
    monkeypatch.delenv("TPA_ZEILENLAENGE", raising=False)
    s = StructuralAnalyzer.__new__(StructuralAnalyzer)
    raj = "rajaz musamman makhbūn"
    kurz = [_zeile(raj, 8), _zeile(raj, 8), _zeile("unknown", 30, 0.0), _zeile("unknown", 30, 0.0), _zeile("unknown", 20, 0.0)]
    assert s._determine_overall_meter(kurz).identified_meter == "unknown"
    gleich = [_zeile(raj, 16), _zeile(raj, 16), _zeile("unknown", 16, 0.0), _zeile("unknown", 16, 0.0), _zeile("unknown", 16, 0.0)]
    assert s._determine_overall_meter(gleich).identified_meter == raj
    monkeypatch.setenv("TPA_ZEILENLAENGE", "0")
    assert s._determine_overall_meter(kurz).identified_meter == raj
