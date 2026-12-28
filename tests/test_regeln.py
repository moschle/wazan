"""Rules of the analyzer on texts that ship with the tests (no corpus needed)."""
import json, logging, sys
from dataclasses import asdict
from pathlib import Path
import pytest

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W / "src")); logging.disable(logging.WARNING)
from wazan.analyzer import EnhancedTajikPoemAnalyzer, AruzMeterAnalyzer
from wazan.corpus_core import extract_features, apply_reading_check
from wazan.persian_meters import grundmass

# Rūdakī (10th c., public domain), ramal musaddas maḥdhūf
RUDAKI = """Бӯи ҷӯи Мӯлиён ояд ҳаме,
Ёди ёри меҳрубон ояд ҳаме.
Реги Омую дуруштиҳои ӯ
Зери поям парниён ояд ҳаме.
Оби Ҷайҳун аз нишоти рӯи дӯст
Хинги моро то миён ояд ҳаме."""

# written for this test: lines of strongly varying length, no rhyme
FREI = """Дар кӯча
Касе меояд оҳиста бо як сабади пур аз себҳои сурх
Ва ман
Аз тирезаи хона нигоҳ мекунам ба дарахтони бебарг
Шаб
Меафтад бар боми ҳамсоя ва гурба хоб мекунад дар зери нур
Боз"""


@pytest.fixture(scope="module")
def an():
    return EnhancedTajikPoemAnalyzer(enable_corpus=False)


def merkmale(an, text):
    return extract_features(json.loads(json.dumps(asdict(an.analyze_poem(text)), default=str)))


def test_rudaki_ramal(an):
    f = merkmale(an, RUDAKI)
    assert f["meter_status"] == "identified"
    assert grundmass(f["meter"]).startswith("ramal")
    assert f["meter_share"] >= 0.8


def test_freier_vers(an):
    f = merkmale(an, FREI)
    assert f["meter_status"] == "free_verse"


def test_ersatzzeichen_angleichen(an, monkeypatch):
    """ў is read as ӯ; й and the letters of old encodings stay; TPA_OHNE_U_ANGLEICH=1 turns it off."""
    from wazan.analyzer import angleichen
    alt = RUDAKI.replace("ӯ", "ў")
    assert angleichen(alt) == RUDAKI and angleichen("ѓ ї мой ҷой") == "ѓ ї мой ҷой"
    assert merkmale(an, alt) == merkmale(an, RUDAKI)
    monkeypatch.setenv("TPA_OHNE_U_ANGLEICH", "1")
    assert angleichen(alt) == alt


def test_i_und_latein_angleichen(an, monkeypatch):
    """Final й after a consonant is read as ӣ, Latin look-alikes in Cyrillic words as Cyrillic;
    each can be switched off."""
    from wazan.analyzer import angleichen
    assert angleichen("Чй сон ҳастй, Дилo, мой") == "Чӣ сон ҳастӣ, Дило, мой"
    assert angleichen("word Йод") == "word Йод"
    assert merkmale(an, RUDAKI.replace("о", "o")) == merkmale(an, RUDAKI)
    monkeypatch.setenv("TPA_OHNE_I_ANGLEICH", "1")
    monkeypatch.setenv("TPA_OHNE_LATEIN_ANGLEICH", "1")
    assert angleichen("чй Дилo") == "чй Дилo"


def test_typografie_berichtigen():
    """Stored-text corrections: ь after a vowel, double hyphens, Latin look-alikes; the Soviet
    spelling гирья and Russian names stay."""
    from wazan.typografie import berichtigen
    t, n = berichtigen("Шеьри ман -- гирья, Энгельс, Дилo; барьакс", belegt={"баръакс"})
    assert t == "Шеъри ман — гирья, Энгельс, Дило; баръакс"
    assert n == {"ь→ъ": 2, "--→—": 1, "lat→kyr": 1}
    assert berichtigen("мой ҷой")[1] == {}


def test_zeile_skansion():
    r = AruzMeterAnalyzer().analyze_meter("Бӯи ҷӯи Мӯлиён ояд ҳаме,")
    assert r.line_scansion and r.pattern_accuracy >= 0.85


def test_laengen_und_kurzzeilen():
    E = EnhancedTajikPoemAnalyzer
    gleich = "\n".join(["Ёди ёри меҳрубон ояд ҳаме"] * 6)
    assert E._laengen_abweichung(gleich) == 0.0
    assert E._kurzzeilen(gleich) == 0.0
    assert E._kurzzeilen(FREI) >= 0.15


def test_mtld_bekannt(an):
    ca = an.content_analyzer if hasattr(an, "content_analyzer") else None
    if ca is None or not hasattr(ca, "_calculate_mtld"):
        pytest.skip("content analyzer not exposed")
    assert ca._calculate_mtld(["а"] * 5) == 0  # under 10 tokens
    vielfalt = ca._calculate_mtld([f"w{i}" for i in range(40)])
    einfalt = ca._calculate_mtld(["ман", "ту"] * 20)
    assert vielfalt > einfalt


def test_lesung_hat_vorrang():
    d = {"poems": [{"text_sha256": "x", "features": {"meter_status": "free_verse", "meter": "unknown"}},
                   {"text_sha256": "y", "features": {"meter_status": "identified", "meter": "ramal"}}]}
    n = apply_reading_check(d, {"x": ("geb", "human"), "y": ("?", "llm")})
    f0, f1 = d["poems"][0]["features"], d["poems"][1]["features"]
    assert n == 1
    assert f0["meter_status"] == "detection_failed" and f0["meter_status_source"] == "human"
    assert f0["meter_status_auto"] == "free_verse"
    assert f1["meter_status"] == "identified" and f1["meter_status_source"] == "automatic"


def test_sicherheit_und_lesung(tmp_path):
    from wazan.corpus_core import add_hand_reading, certainty, reading_records
    assert certainty({}) is None
    assert certainty({"line_deviation": 0.5, "meter_status": "detection_failed"}) == 0.0
    # metre found, all quantities far from the thresholds
    assert certainty({"line_deviation": 0.0, "short_lines": 0.0, "meter_share": 1.0,
                      "meter": "ramal", "meter_status": "identified"}) == 1.0
    assert certainty({"line_deviation": 0.0, "short_lines": 0.0, "meter_share": 0.76,
                      "meter": "ramal", "meter_status": "identified"}) == 0.1
    # 3-4 lines: the 70 % threshold of the short-poem rule counts too (2 of 3 lines in the metre)
    kurz = {"line_deviation": 0.1, "short_lines": 0.0, "meter_share": 0.667, "meter": "ramal",
            "meter_status": "free_verse", "lines": 3}
    assert certainty(kurz) == 0.33
    assert certainty({**kurz, "lines": 8}) == 0.83
    add_hand_reading("abc", "frei", "P1", "ms", ordner=tmp_path)
    assert reading_records(tmp_path)["abc"] == ("frei", "human")


def test_bindung_von_hand(tmp_path):
    """A binding read by hand: Nimāʾī counts as free verse and keeps its family; classical verse is bound."""
    from wazan.corpus_core import add_hand_reading, label_of_binding, reading_bindings, reading_records
    assert label_of_binding("klassisch", "ramal") == "ramal" and label_of_binding("klassisch") == "geb"
    assert label_of_binding("nimai", "ramal") == label_of_binding("ohne") == "frei"
    assert label_of_binding("silben") == "geb"
    add_hand_reading("n", label_of_binding("nimai", "ramal"), "P1", "ms", ordner=tmp_path, bindung="nimai", familie="ramal")
    add_hand_reading("o", "frei", "P2", "ms", ordner=tmp_path, bindung="ohne", familie="ramal")
    add_hand_reading("a", "frei", "P3", "ms", ordner=tmp_path)
    assert reading_bindings(tmp_path) == {"n": ("nimai", "ramal"), "o": ("ohne", None)}
    d = {"poems": [{"text_sha256": k, "features": {"meter_status": "identified", "meter": "ramal"}} for k in "noa"]}
    apply_reading_check(d, reading_records(tmp_path), reading_bindings(tmp_path))
    n, o, a = (p["features"] for p in d["poems"])
    assert n["meter_status"] == "free_verse" and n["binding_read"] == "nimai" and n["meter_family_read"] == "ramal"
    assert o["binding_read"] == "ohne" and o["meter_family_read"] is None
    assert "binding_read" not in a


def test_lesung_unter_metrum():
    from wazan.persian_meters import aufloesen
    # open i/u (u) takes the value of the metre; an optional short (o) can drop out; last = free
    assert aufloesen("SLuuLLuLuuX", "SLLSLLSLLSL") == list("SLLSLLSLLSX")
    assert aufloesen(["L", "o", "S", "L"], "LSL") == ["L", "", "S", "X"]


def test_beispiele():
    """examples/ runs and gives the expected status for both poems."""
    import subprocess
    for datei, status in (("rudaki.txt", "identified"), ("free_verse.txt", "free_verse")):
        aus = subprocess.run([sys.executable, str(W / "examples" / "analyse.py"), str(W / "examples" / datei)],
                             capture_output=True, text=True, check=True).stdout
        assert f"meter_status    {status}" in aus


def test_keine_fremde_skansion():
    """A line without Persian weights must not keep the weights of the line before."""
    a = AruzMeterAnalyzer()
    a.analyze_meter("Бӯи ҷӯи Мӯлиён ояд ҳаме,")
    assert a._letzte_symbole
    a.analyze_meter("...")
    assert a._letzte_symbole == []


# written for this test: a mustazād-like form, a long line followed by a short tail, four times
MUSTAZAD = """Дар субҳи баҳор аз лаби ҷӯ боди сабо омад
Бо бӯи гулон.
Аз кӯҳ ба дашт оби равон бо дили шод омад
Чун оби равон.
Дар боғ ба ҳар шох гули сурх нишон дод
Аз меҳри ҷаҳон.
Ин шеър ба ёди ту ва он рӯзи баҳор аст
Бо ёди ҷавон."""


def test_kurzzeilen_im_muster():
    """Short lines at a fixed interval and of equal length make a bound form, not free verse."""
    E = EnhancedTajikPoemAnalyzer
    assert E._kurzzeilen_im_muster(MUSTAZAD)
    assert not E._kurzzeilen_im_muster(FREI)
    assert not E._kurzzeilen_im_muster(RUDAKI)  # no short lines at all
    # a regular pattern of short lines only (2 + 6 + 6 vowels) is left to the other rules
    kurzstrophe = "\n".join(["Он бог,", "дар пои он дарахт", "занҷире боз шуда"] * 4)
    assert not E._kurzzeilen_im_muster(kurzstrophe)
    an = EnhancedTajikPoemAnalyzer(enable_corpus=False)
    assert not an.analyze_poem(MUSTAZAD).structural.is_free_verse


def test_fusszahl_nimai():
    """Nimaʾi by foot count: one foot, a changing number of feet per line."""
    from wazan.persian_meters import fuss_der_zeile
    assert fuss_der_zeile(list("LSLL" * 3 + "LSL"))[0] == "fāʿilātun"
    assert fuss_der_zeile(list("LSLL" * 3 + "LSL"))[2] == 3.5
    assert fuss_der_zeile(list("LSLLLSL"))[2] == 1.5
    assert fuss_der_zeile(list("LSL")) is None            # under 4 positions
    E = EnhancedTajikPoemAnalyzer
    assert E._einreimig("ABCBDBEBFB")                     # ghazal: one rhyme on half the lines
    assert not E._einreimig("ABCDEFGHIJ")
    assert not E._einreimig("free_rhyme_13unique")
    an = E(enable_corpus=False)
    assert not an._fusszahl_wechselt(RUDAKI)               # classical hemistichs keep one count
    assert not an._fusszahl_wechselt("\n".join(RUDAKI.split("\n")[:4]))   # fewer than 8 verses


def test_leserunde_ausnehmen(tmp_path):
    """A reading round can be left out of a measurement; the earlier reading of the poem then counts."""
    import json
    from wazan.corpus_core import reading_records, reading_rounds
    zeilen = [{"sha256": "a", "label": "geb", "runde": "farzona"},
              {"sha256": "a", "label": "frei", "runde": "strittig"},
              {"sha256": "b", "label": "frei", "runde": "strittig"},
              {"sha256": "c", "label": "geb"}]
    (tmp_path / "review.jsonl").write_text("\n".join(json.dumps(z) for z in zeilen), encoding="utf-8")
    assert reading_records(tmp_path) == {"a": ("frei", "llm"), "b": ("frei", "llm"), "c": ("geb", "llm")}
    assert reading_records(tmp_path, ohne_runden=("strittig",)) == {"a": ("geb", "llm"), "c": ("geb", "llm")}
    assert reading_rounds(tmp_path) == {"a": "strittig", "b": "strittig"}
