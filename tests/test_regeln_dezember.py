"""Regeln vom 18.12.2026, gefunden an der Entwicklungshälfte der großen Prüfmenge (ParsTranslit + P3R)."""
import logging

from wazan.analyzer import AruzMeterAnalyzer, angleichen

logging.disable(logging.WARNING)


def symbole(text):
    a = AruzMeterAnalyzer()
    a.analyze_meter(text)
    return "".join(a._letzte_symbole)


def test_e_mit_gravis_als_jo(monkeypatch):
    assert angleichen("пиѐда, Ѐр") == "пиёда, Ёр"
    monkeypatch.setenv("TPA_OHNE_IO_ANGLEICH", "1")
    assert angleichen("пиѐда") == "пиѐда"


def test_jo_ueberlang_vor_konsonant(monkeypatch):
    # ёр wie кор: lang + kurz vor einem Konsonanten (hazaj musaddas: SLLL SLLL SLL)
    assert symbole("назар бар ёр медошт") == symbole("назар бар кор медошт")
    monkeypatch.setenv("TPA_OHNE_JO_UEBERLAENGE", "1")
    assert len(symbole("назар бар ёр медошт")) == len(symbole("назар бар кор медошт")) - 1


def test_diphthong_mit_langem_vokal_ueberlang(monkeypatch):
    # сӯй (sūy) vor Konsonant: lang + kurz wie кор
    mit = symbole("Ҳар сӯй ҷаҳад, лек баночор бисояд")
    monkeypatch.setenv("TPA_OHNE_DIPHTHONG_UEBERLAENGE", "1")
    assert len(mit) == len(symbole("Ҳар сӯй ҷаҳад, лек баночор бисояд")) + 1


def test_ki_chi_einsilbig_offen(monkeypatch):
    assert symbole("баҳри чӣ бисёр")[2] == "u"
    monkeypatch.setenv("TPA_OHNE_KICHI_OFFEN", "1")
    assert symbole("баҳри чӣ бисёр")[2] == "L"


def test_prior_nach_versen(monkeypatch):
    import wazan.lernabgleich as L
    L._G = None
    vers = L.gewichte()["prior"]
    monkeypatch.setenv("TPA_PRIOR", "gedichte")
    L._G = None
    gedichte = L.gewichte()["prior"]
    L._G = None
    # counted by poems the rubāʿī (four lines) weighed far more than counted by lines
    assert gedichte["rubāʿī"] - vers["rubāʿī"] > 1
