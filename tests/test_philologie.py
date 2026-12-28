"""The prosodic rules one by one: vaṣl, hiatus, open и/у, overlength, the free-verse thresholds.

Each test names the rule as README (Method) and paper.md state it. Where the scansion is known to
go wrong, the test is marked xfail with the reason, so that a fix shows up as XPASS."""
import json
import logging
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W / "src")); logging.disable(logging.WARNING)
from wazan.analyzer import AruzMeterAnalyzer, EnhancedTajikPoemAnalyzer as E  # noqa: E402
from wazan.corpus_core import extract_features  # noqa: E402
from wazan.persian_meters import _passung, grundmass  # noqa: E402

RAMAL = "ramal musaddas maḥdhūf"
RUDAKI = (W / "examples" / "rudaki.txt").read_text(encoding="utf-8").splitlines()


def symbole(zeile: str) -> str:
    a = AruzMeterAnalyzer()
    a.analyze_meter(zeile)
    return "".join(a._letzte_symbole)


def status(text: str) -> dict:
    an = E(enable_corpus=False)
    return extract_features(json.loads(json.dumps(asdict(an.analyze_poem(text)), default=str)))


def zeilen(*silben: int) -> str:
    """Lines with the given numbers of vowels, each starting with a capital (no re-joining)."""
    return "\n".join("Ба" + " ба" * (n - 1) for n in silben)


# --- line by line: the Rūdakī example --------------------------------------------------------

@pytest.mark.parametrize("nr", [0, 2, 3, 4, 5])
def test_rudaki_zeile_ramal(nr):
    r = AruzMeterAnalyzer().analyze_meter(RUDAKI[nr])
    assert r.identified_meter == RAMAL and r.pattern_accuracy >= 0.85


def test_rudaki_zeile_2_ramal():
    """е closed by one consonant may stand for short i (меҳр = mihr): overlength stays open."""
    assert AruzMeterAnalyzer().analyze_meter(RUDAKI[1]).identified_meter == RAMAL


def test_rudaki_zeile_2_ramal_mit_lexikon(monkeypatch):
    """The optional vowel-length lexicon (TPA_LEXIKON=1) reads the line the same way."""
    monkeypatch.setenv("TPA_LEXIKON", "1")
    assert AruzMeterAnalyzer().analyze_meter(RUDAKI[1]).identified_meter == RAMAL


def test_randzeichen():
    """OCR noise from the page margin before a line is left out; the text itself is untouched."""
    from wazan.analyzer import PoemPreprocessor
    weg = PoemPreprocessor.randzeichen_weg
    assert weg("Б5 Ҳамин як туӣ\n| Дил, дило\nб) Ёдат\nб Эй маърифат") == \
        "Ҳамин як туӣ\nДил, дило\nЁдат\nЭй маърифат"
    assert weg("(Ба Валентин Распутин)\nва Ман\n[ар гоҳ") == "(Ба Валентин Распутин)\nва Ман\n[ар гоҳ"


# --- syllable rules ---------------------------------------------------------------------------
# The vowel-length lexicon and the rules for кӣ/чӣ and final -а are off by default (TPA_LEXIKON=1).


def test_vasl():
    """A final consonant binds to the vowel of the next word: дил андар = di-lan-dar."""
    assert symbole("дил андар ғам") == "uLLX"      # ди open, i/u: short or long


def test_vasl_ausgeschaltet(monkeypatch):
    monkeypatch.setenv("TPA_OHNE_VASL", "1")
    assert symbole("дил андар ғам") == "LLLX"


def test_vasl_wirkt_auf_das_metrum(monkeypatch):
    zeile = "Агар он турки шерозӣ ба даст орад дили моро"
    r = AruzMeterAnalyzer().analyze_meter(zeile)
    assert r.identified_meter == "hazaj musamman sālim" and r.pattern_accuracy >= 0.95
    monkeypatch.setenv("TPA_OHNE_VASL", "1")
    ohne = AruzMeterAnalyzer().analyze_meter(zeile)
    assert ohne.pattern_accuracy < r.pattern_accuracy


def test_hiat(monkeypatch):
    """Open short syllable before a vowel (lost ʿayn/hamza, izafat): its length stays open."""
    assert symbole("ҳама ӯ") == "SuX"
    monkeypatch.setenv("TPA_OHNE_VASL", "1")
    monkeypatch.setenv("TPA_OHNE_AUSLAUT_A", "1")
    assert symbole("ҳама ӯ") == "SSX"


def test_auslaut_a(monkeypatch):
    """Final -a of a word of two or more syllables is mostly short, may be long (ҳама, тоза: 'a');
    ба, на stay short. With the lexicon open ('u') as before."""
    assert symbole("ҳама бод") == "SaX"
    assert symbole("ба бод") == "SX"
    monkeypatch.setenv("TPA_LEXIKON", "1")
    assert symbole("ҳама бод") == "SuX"
    monkeypatch.delenv("TPA_LEXIKON")
    monkeypatch.setenv("TPA_OHNE_AUSLAUT_A", "1")
    assert symbole("ҳама бод") == "SSX"


def test_auslaut_ja_ju_schalter(monkeypatch):
    """Final -я/-ю follow the switch of final -а (TPA_OHNE_AUSLAUT_A), not the one of open э/ю inside
    a word (TPA_OHNE_E_LANG)."""
    assert symbole("соя бод") == "LaX"
    monkeypatch.setenv("TPA_OHNE_E_LANG", "1")
    assert symbole("соя бод") == "LaX"
    monkeypatch.delenv("TPA_OHNE_E_LANG")
    monkeypatch.setenv("TPA_OHNE_AUSLAUT_A", "1")
    assert symbole("соя бод") == "LSX"


def test_a_zaehlt_kurz_voll_lang_teilweise():
    """'a' scores 1 on a short and TPA_A_LANG (0.5) on a long position of the metre."""
    from wazan.persian_meters import _passung
    assert _passung(("L", "a", "X"), "LSL") == 3.0
    assert _passung(("L", "a", "X"), "LLL") == 2.5


def test_kurze_partikeln(monkeypatch):
    """ки, чу, ба are short in verse, also before a consonant; TPA_OHNE_SCHAERFUNG=1: open as before."""
    assert symbole("ки бод") == "SX"
    assert symbole("чу бод") == "SX"
    monkeypatch.setenv("TPA_OHNE_SCHAERFUNG", "1")
    assert symbole("ки бод") == "uX"


def test_offenes_e_lang(monkeypatch):
    """Open э inside a word is long (Эрон = Ērān); TPA_OHNE_E_LANG=1: short as before."""
    assert symbole("Эрон бод")[0] == "L"
    monkeypatch.setenv("TPA_OHNE_E_LANG", "1")
    assert symbole("Эрон бод")[0] == "S"


def test_ki_chi(monkeypatch):
    """One-syllable кӣ, чӣ (ki, či) are short or long (by default since 18 Dec 2026, before only with
    the lexicon); longer words keep a long ӣ."""
    assert symbole("кӣ бод") == "uX"
    monkeypatch.setenv("TPA_OHNE_KICHI_OFFEN", "1")
    assert symbole("кӣ бод") == "LX"
    monkeypatch.setenv("TPA_LEXIKON", "1")
    assert symbole("кӣ бод") == "uX"
    assert symbole("шодӣ бод") == "LLX"


def test_lexikon_laenge(monkeypatch):
    """The lexicon decides и/у/е/э by the Persian spelling: шир (šīr) long, дил short, меҳр short i,
    Эрон long ē; word-final и/у stay open (iżāfa)."""
    monkeypatch.setenv("TPA_LEXIKON", "1")
    assert symbole("ширин бод") == "LLX"          # šī-rīn: rīn closed by н, no overlength
    assert symbole("пир бод") == "LSX"             # pīr: long ī + consonant, overlong
    assert symbole("дил дар ғам") == "LLX"         # dil: short, no overlength
    assert symbole("меҳр бод") == "LSX"            # mihr: short i, overlong only by the two consonants
    assert symbole("Эрон бод") == "LLX"
    assert symbole("гули сурх") == "SuX"


def test_offenes_i_u_und_geschlossen():
    """Open и/у is ambiguous (u); closed и/у may hide ī/ū, so the overlength is optional (o)."""
    assert symbole("дил дар ғам") == "LoLX"
    assert symbole("бад бод") == "LX"             # closed а: long, no overlength


def test_ueberlaenge():
    """Long vowel + consonant (kār) or vowel + two consonants (dūst) = long + short."""
    assert symbole("кор бод") == "LSX"
    assert symbole("дӯст бод") == "LSX"


def test_offene_position_kostet_ein_zehntel():
    """An open и/у position that the metre fills differently costs 0.1, a fixed one 1.0."""
    m = "LLLLLSLLLSL"
    assert _passung(tuple("LLLLLSLLLSX"), m) == 11.0
    assert _passung(tuple("LuLLLSLLLSX"), m) == pytest.approx(10.9)
    assert _passung(tuple("LSLLLSLLLSX"), m) == 10.0


# --- free-verse rules: thresholds exactly on and next to the limit ---------------------------

def test_laengenabweichung_schwelle():
    """> 30 % from the median: 14 of median 10 deviates, 13 does not."""
    assert E._laengen_abweichung(zeilen(10, 10, 10, 10, 14)) == 0.2
    assert E._laengen_abweichung(zeilen(10, 10, 10, 10, 13)) == 0.0


def test_kurzzeilen_schwelle():
    """< 60 % of the median: 5 of median 10 is short, 6 is not."""
    assert E._kurzzeilen(zeilen(10, 10, 10, 10, 5)) == 0.2
    assert E._kurzzeilen(zeilen(10, 10, 10, 10, 6)) == 0.0


def test_kurzes_gedicht_ohne_metrum_ist_frei():
    """2-4 lines without a metre count as free verse (too few lines for a median); 5 equal lines
    without a metre are bound verse whose metre was not found."""
    vier = ["Ман имрӯз ба бозор рафтам зуд", "Ту дирӯз ба мактаб омадӣ зуд",
            "Вай пагоҳ ба хона меояд зуд", "Мо ҳамеша ба кор меравем зуд"]
    assert E._laengen_abweichung("\n".join(vier)) == 0.1
    assert status("\n".join(vier))["meter_status"] == "free_verse"
    fuenf = vier + ["Шумо ҳам ба шаҳр меоед зуд"]
    assert status("\n".join(fuenf))["meter_status"] == "detection_failed"


def test_metrum_mindestens_vierzig_prozent(monkeypatch):
    """The 40 % rule alone (without the check of the whole poem, see test_gedichtpassung.py): a poem has a metre when ≥ 40 % of its lines, and at least two, share one basic measure:
    2 of 5 lines suffice, 1 of 5 and 2 of 6 do not, and 1 of 2 does not either (fewer than two)."""
    monkeypatch.setenv("TPA_GEDICHTPASSUNG", "-9")
    ramal = [RUDAKI[0], RUDAKI[3]]
    prosa = ["Ман имрӯз ба бозор рафтам зуд", "Ту дирӯз ба мактаб омадӣ зуд",
             "Вай пагоҳ ба хона меояд зуд", "Мо ҳамеша ба кор меравем зуд"]
    f = status("\n".join(ramal + prosa[:3]))
    assert grundmass(f["meter"]).startswith("ramal") and f["meter_share"] == pytest.approx(0.4)
    assert status("\n".join(ramal[:1] + prosa))["meter"] == "unknown"
    assert status("\n".join(ramal + prosa))["meter"] == "unknown"
    assert status("\n".join([ramal[0], prosa[0]]))["meter"] == "unknown"


def test_fussbasis():
    from wazan.persian_meters import fussbasis, fuss_der_zeile
    # ramal: fāʿilātun fāʿilātun fāʿilun
    assert fuss_der_zeile("LSLLLSLLLSL")[0] == "fāʿilātun"
    # hazaj: mafāʿīlun mafāʿīlun
    assert fuss_der_zeile("SLLLSLLL")[0] == "mafāʿīlun"
    fuss, anteil = fussbasis(["LSLLLSLL", "LSLLLSL", "SLLLSLLL", "LSLLLSLLLSL"])
    assert fuss == "fāʿilātun" and anteil == 0.75
    assert fussbasis([]) == (None, 0.0)


def test_kehrreimstrophe():
    """A short refrain line that closes each strophe of equal long lines is bound; the same line at
    the opening, or a poem not ending with it, is left to the other rules (test text made up)."""
    lang = ["Ман ба сӯи дарёи дур мерафтам ҳар саҳар,", "Бодҳо аз кӯҳсори сабз меоварданд хабар,",
            "Дар канори ҷӯй гулҳо мешукуфтанд бехатар,"]
    kehr = "Баҳор омад."
    text = "\n".join(lang + [kehr] + lang + [kehr] + lang + [kehr])
    assert E()._kehrreim_strophen(text)
    assert not E()._kehrreim_strophen("\n".join([kehr] + lang + [kehr] + lang + [kehr] + lang))
    assert not E()._kehrreim_strophen("\n".join(lang[:2] + [kehr] + ["Дар"] + lang + [kehr] + ["Ҷӯй", "Об"]))


def test_jotiert_und_weichzeichen(monkeypatch):
    """ё, я, ю after a consonant bring their own onset (дарё = dar-yā); the soft sign of the older
    spelling is no sound (дарьё like дарё). TPA_JOTIERT=0: as before."""
    assert symbole("дарё бод") == symbole("дарьё бод") == "LLX"
    monkeypatch.setenv("TPA_JOTIERT", "0")
    assert symbole("дарё бод") == "SLX"


def test_ueberlaenge_vor_vokal(monkeypatch):
    """An overlong syllable may keep its extra short before a vowel (дошт андар = dāš-t-an-dar)."""
    assert symbole("дошт андар ғам") == "LoLLX"
    monkeypatch.setenv("TPA_OHNE_VASL_UEBERLAENGE", "1")
    assert symbole("дошт андар ғам") == "LLLX"


def test_auslaut_i_vor_vokal(monkeypatch):
    """Final -ӣ of a longer word before a vowel is short or long (гармӣ ар)."""
    assert symbole("гармӣ ар бод") == "LuLX"
    monkeypatch.setenv("TPA_OHNE_I_VOR_VOKAL", "1")
    assert symbole("гармӣ ар бод") == "LLLX"


def test_zaesur_im_doppelmass():
    """A doubled metre (two equal halves, not one repeated foot) lets an overlong syllable at the end
    of the first half keep its extra short outside the metre."""
    from wazan.persian_meters import _passung, zaesur
    m = "LLSLSLL" * 2
    assert zaesur(m) == 7 and zaesur("SLLL" * 4) == 0 and zaesur("LLSL" * 4) == 0
    halb = tuple("LLSLSLL")
    assert _passung(halb + ("S",) + halb[:-1] + ("X",), m) == 14.0
    assert _passung(halb + ("S",) + halb[:-1] + ("X",), "SLLL" * 4) is None


def test_athlam_ist_eigenes_grundmass():
    from wazan.persian_meters import grundmass
    assert grundmass("mutaqārib musamman athlam (faʿlun faʿūlun ×2)") == "mutaqārib musamman athlam"
    r = AruzMeterAnalyzer().analyze_meter("Рӯд аст коҳил, хуршед хаста")
    assert grundmass(r.identified_meter) == "mutaqārib musamman athlam"


@pytest.mark.parametrize("zeile", [
    "Як саҳар хандиданатро дӯст медорам,",  # Surush
    "Ишқро бедор кун. Ман дӯст медорам!",  # Gulnazar Keldi
    "Дӯст медорам хамӯшии шабонгаҳро",  # Farzona
])
def test_ramal_majhuf(zeile):
    """fāʿilātun ×3 faʿ: the full foot three times and one long syllable."""
    from wazan.persian_meters import grundmass
    r = AruzMeterAnalyzer().analyze_meter(zeile)
    assert r.identified_meter == "ramal musamman majḥūf (fāʿilātun ×3 faʿ)"
    assert grundmass(r.identified_meter) == "ramal musamman"


@pytest.mark.parametrize("zeile", [
    "Ман Ватандорам, Ватан дорам,",  # Gurez Safar
    "Мешитобам, мешитобам ман,",  # Zulfiya Atoi
    "Бонги пои сабза меояд,",  # Gulnazar Keldi
])
def test_ramal_musaddas_majhuf(zeile):
    """fāʿilātun ×2 faʿ: the stanza metre of nine syllables."""
    from wazan.persian_meters import grundmass
    r = AruzMeterAnalyzer().analyze_meter(zeile)
    assert r.identified_meter == "ramal musaddas majḥūf (fāʿilātun ×2 faʿ)"
    assert grundmass(r.identified_meter) == "ramal musaddas"


@pytest.mark.parametrize("zeile, mass", [
    ("Омад баҳори хуррам бо рангу бӯйи тиб", "muḍāriʿ musamman akhrab"),
    ("Бишнав аз най чун ҳикоят мекунад", "ramal musaddas"),
])
def test_ramal_majhuf_nimmt_anderen_nichts(zeile, mass):
    from wazan.persian_meters import grundmass
    assert grundmass(AruzMeterAnalyzer().analyze_meter(zeile).identified_meter) == mass


def test_lexikon_ordnet_nur(monkeypatch):
    """Default: the vowel-length lexicon only orders the candidates of the reading without it; the set of
    accepted metres and the symbols stay the same (TPA_LEXIKON=0: no lexicon at all)."""
    zeile = "Чу он нома бар шоҳи Эрон бихонд"
    a = AruzMeterAnalyzer()
    r = a.analyze_meter(zeile)
    mit, sym = {n for n, _ in r.alternative_meters}, list(a._letzte_symbole)
    monkeypatch.setenv("TPA_LEXIKON", "0")
    b = AruzMeterAnalyzer()
    r0 = b.analyze_meter(zeile)
    assert {n for n, _ in r0.alternative_meters} == mit and list(b._letzte_symbole) == sym


def test_diphthong_mit_koda(monkeypatch):
    """Diphthong and a consonant (ҳавз, айш) may be overlong like дард: the extra short is optional."""
    assert symbole("ҳавз гаштам") == "LoLX"
    assert symbole("ғайр аз ғам") == "LoLX"
    monkeypatch.setenv("TPA_OHNE_DIPHTHONG_KODA", "1")
    assert symbole("ҳавз гаштам") == "LLX"


def test_lexikon_ordnung_ohne_lernabgleich(monkeypatch):
    """TPA_LERNABGLEICH=0 keeps learned scores out of the lexicon ordering too."""
    import wazan.lernabgleich as la
    monkeypatch.setenv("TPA_LERNABGLEICH", "0")

    def nie(*a, **k):
        raise AssertionError("gelernte Werte trotz TPA_LERNABGLEICH=0")
    monkeypatch.setattr(la, "_werte", nie)
    r = AruzMeterAnalyzer().analyze_meter("Чу он нома бар шоҳи Эрон бихонд")
    assert r.alternative_meters


def test_kurzgedicht_ungleich(monkeypatch):
    """3-4 lines with a metre are free verse if the metre covers < 70 % and a line deviates > 30 % in length;
    even lines, alternating long and short lines (mustazād) and longer poems are left to the other rules."""
    assert E._kurzgedicht_ungleich(zeilen(11, 5, 11))
    assert E._kurzgedicht_ungleich(zeilen(11, 11, 5, 11))
    assert not E._kurzgedicht_ungleich(zeilen(11, 11, 10, 12))
    assert not E._kurzgedicht_ungleich(zeilen(11, 5, 11, 5))
    assert not E._kurzgedicht_ungleich(zeilen(5, 11, 5, 11))
    assert not E._kurzgedicht_ungleich(zeilen(11, 5))
    assert not E._kurzgedicht_ungleich(zeilen(11, 5, 11, 11, 11))
    text = "\n".join([RUDAKI[0], "Шаб омад", RUDAKI[3]])
    f = status(text)
    assert grundmass(f["meter"]).startswith("ramal") and f["meter_status"] == "free_verse"
    assert status("\n".join([RUDAKI[0], RUDAKI[3]]))["meter_status"] == "identified"
    monkeypatch.setenv("TPA_OHNE_KURZGEDICHT", "1")
    assert status(text)["meter_status"] == "identified"


def test_rueckfallreihen_nur_im_block():
    """Die Rückfallreihen gehören nur innerhalb von mit_rueckfall() zum Verzeichnis."""
    from wazan import persian_meters as pm
    vorher = list(pm.MUSTER)
    alt = pm.RUECKFALL[:]
    pm.RUECKFALL[:] = [("rajaz musamman aḥadhdh (mustafʿilun ×3 faʿlun)", "LLSLLLSLLLSLLL")]
    try:
        with pm.mit_rueckfall():
            assert pm.MUSTER[-1] == pm.RUECKFALL[0] and len(pm.MUSTER) == len(vorher) + 1
        assert pm.MUSTER == vorher
    finally:
        pm.RUECKFALL[:] = alt
