"""Wortindex: Wort und Gedicht-Hash mit Anzahl, Erstdruck und alle Abdrucke; Häufigkeiten mit Intervall."""
import gzip
import json
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL / "src"))
logging.disable(logging.WARNING)
from wazan import wortfelder as wf  # noqa: E402
from wazan import wortindex as wi  # noqa: E402
from wazan.corpus_core import Corpus  # noqa: E402

KORPUS = WURZEL / "tajik_corpus" / "corpus" / "corpus.json"

SHAB = "Шаб омад, шабҳо гузашт\nДар дили ман андар шаб\nЎ мегӯяд: шабнам"
DIGAR = "Рӯз аст ва рӯзҳо\nСамолёт парида рафт"


def korpus(tmp_path):
    c = Corpus(tmp_path / "k")
    c.add_poem(title="Шаб", text=SHAB, author="Шоира", work_title="Аввал",
               work_kw={"publication_year": 1985, "city": "Душанбе"})
    # derselbe Text in einem späteren Band: ein Gedicht, zwei Abdrucke
    c.add_poem(title="Шаб", text=SHAB, author="Шоира", work_title="Куллиёт",
               work_kw={"publication_year": 2004, "city": "Теҳрон"})
    c.add_poem(title="Рӯз", text=DIGAR, author="Шоир", work_title="Дигар",
               work_kw={"publication_year": 1999, "city": "Хуҷанд"},
               contributor={"datierung": {"von": 1990, "bis": 1994}})
    return c.data


def test_wort_und_gedicht_ohne_vers(tmp_path):
    data = korpus(tmp_path)
    ziel = tmp_path / "wi"
    stand = wi.schreiben(data, ziel)
    assert stand["gedichte"] == 2
    w, f, g, d, _ = wi.laden(ziel)
    h = data["poems"][0]["text_sha256"][:16]
    shab = w[w["gedicht"] == h].set_index("wort")["n"]
    assert shab["шаб"] == 2 and shab["шабҳо"] == 1 and shab["ӯ"] == 1   # ў als ӯ gelesen
    assert shab.sum() == sum(len(wi.woerter(z)) for z in SHAB.splitlines())
    # keine Spalte, die Vers oder Stelle verrät
    assert list(w.columns) == ["gedicht", "wort", "n"]
    zeile = g.set_index("gedicht").loc[h]
    assert (zeile["dichter"], zeile["band"], zeile["jahr"], zeile["ort"]) == ("Шоира", "Аввал", 1985, "Душанбе")
    # zwei Abdrucke, der frühere steht für das Gedicht
    dr = d[d["gedicht"] == h].sort_values("jahr")[["band", "jahr", "ort", "art", "erster"]].values.tolist()
    assert dr == [["Аввал", 1985, "Душанбе", "erst", 1], ["Куллиёт", 2004, "Теҳрон", "wieder", 0]]
    # Datierung als Spanne geht vor dem Druckjahr
    r = g.set_index("titel").loc["Рӯз"]
    assert (r["jahr"], r["jahr_quelle"], r["druckjahr"]) == (1992, "spanne", 1999)


def test_gleiche_daten_gleiche_datei(tmp_path):
    data = korpus(tmp_path)
    wi.schreiben(data, tmp_path / "a")
    wi.schreiben(data, tmp_path / "b")
    assert (tmp_path / "a" / wi.WOERTER).read_bytes() == (tmp_path / "b" / wi.WOERTER).read_bytes()
    with gzip.open(tmp_path / "a" / wi.WOERTER, "rt", encoding="utf-8") as fh:
        assert fh.readline().rstrip("\n").split("\t") == wi.FELDER[wi.WOERTER]


def test_grundform():
    gf = wi.Grundformen(["шаб", "рӯз", "одам", "ода", "гул", "гулҳо", "бале", "бал", "зиндаг"],
                        haeufigkeit={"одам": 50, "ода": 1})
    assert gf("шабҳо") == "шаб" and gf("рӯзҳоям") == "рӯз"
    assert gf("одамон") == "одам"     # der häufigere Stamm, nicht ода + -мон
    assert gf("гулҳоям") == "гул"
    assert gf("бале") == "бале"       # kein бал + -е
    assert gf("зиндагӣ") == "зиндагӣ"  # -ӣ bildet ein neues Wort
    assert gf("шабнам") == "шабнам"   # -нам ist keine Endung
    gf = wi.Grundformen(["нес", "ангу", "дил", "модар"])
    assert gf("нест") == "нест" and gf("ангушт") == "ангушт"   # -т, -шт nur nach Vokal
    assert gf("дилам") == "дил" and gf("модарам") == "модар"
    assert gf("бад-он") == "бад-он"


def test_bindestrich_bleibt_ein_wort():
    assert wi.woerter("К-аз эътидоли рабеъӣ, 1926") == ["К-аз", "эътидоли", "рабеъӣ"]


def test_intervall_zieht_gedichte():
    # ein Wort zwanzigmal in einem Gedicht, sonst nie: breites Intervall
    gehaeuft = wi.rate_mit_intervall(np.array([20] + [0] * 19), np.full(20, 100))
    gestreut = wi.rate_mit_intervall(np.array([1] * 20), np.full(20, 100))
    assert gehaeuft[0] == pytest.approx(100) == gestreut[0]
    assert gehaeuft[2] - gehaeuft[1] > 100 and gestreut[2] - gestreut[1] == 0


def test_poisson_und_g2():
    lo, hi = wi.poisson_intervall(0, 10_000)
    assert lo == 0 and hi == pytest.approx(3.689, abs=1e-3)
    assert wi.log_likelihood(10, 1000, 20, 2000) == pytest.approx(0)
    zeile = wi.vergleich({}, 1000, {"нав": 8}, 1000, {}, {"нав": 3}, {}, {"нав": 2})[0]
    assert zeile["a"] == 0 and zeile["log2"] == pytest.approx(np.log2(8.5 / .5))
    assert zeile["g2"] > 3.84


def test_verlaeufe():
    z = pd.DataFrame({"wort": ["а", "а", "а", "б", "б", "в", "в", "г"],
                      "zeit": [1980, 1990, 2000, 1980, 2000, 1990, 2000, 2000],
                      "n": [50, 50, 50, 40, 40, 30, 30, 2]})
    je = pd.Series({1980: 10_000, 1990: 10_000, 2000: 10_000})
    v = wi.verlaeufe(z, je, min_gesamt=1).set_index("wort")
    assert v.loc["а", "art"] == "durchgehend"
    assert (v.loc["б", "art"], v.loc["б", "von"], v.loc["б", "bis"]) == ("luecke", 1990, 1990)
    assert (v.loc["в", "art"], v.loc["в", "bis"]) == ("aufgetaucht", 1980)
    # zu selten, um ein Fehlen zu belegen
    assert v.loc["г", "art"] == ""


@pytest.mark.skipif(not KORPUS.exists(), reason="lokaler Korpus fehlt")
def test_index_zaehlt_wie_die_wortfelder(tmp_path):
    """Die Zahlen aus „Stille Stürme“ (test_wortfelder) kommen auch aus dem Index."""
    c = json.loads(KORPUS.read_text(encoding="utf-8"))
    werke = {w for w, x in c["works"].items() if x["title"] == "Tūfonhoi sokit"}
    if not werke:
        pytest.skip("Band fehlt im Korpus")
    wi.schreiben(dict(c, poems=[p for p in c["poems"] if p["work_id"] in werke]), tmp_path)
    w = wi.laden(tmp_path)[0]
    formen = w.groupby("wort")["n"].sum()
    for woerter, soll in [(("шаб",), 26), (("садо", "овоз", "сукут"), 41), (("касе",), 17)]:
        assert sum(n for f, n in formen.items() if any(wf.passt(f, x) for x in woerter)) == soll


def test_woerter_auf_i_und_eigene_woerter():
    """озодии gehört zu озодӣ, nicht zu озод; шабон (Hirte) ist kein Plural von шаб."""
    assert wf.passt("озодии", "озодӣ") and wf.passt("зиндагиро", "зиндагӣ") and wf.passt("шодиҳо", "шодӣ")
    assert not wf.passt("озоди", "озодӣ") and not wf.passt("дониш", "донӣ") and not wf.passt("навишт", "навӣ")
    assert not wf.passt("шабон", "шаб") and not wf.passt("шабонро", "шаб") and wf.passt("шабонро", "шабон")
    assert not wf.passt("борон", "бор") and not wf.passt("вагон", "ва") and wf.passt("шабҳо", "шаб")
    gf = wi.Grundformen(lexikon=["озод", "озодӣ", "шаб", "шабон", "дон", "донӣ", "ҷавон", "ҷавонӣ"])
    assert gf("озодии") == "озодӣ" and gf("озоди") == "озод" and gf("шабонро") == "шабон"
    assert gf("шабҳо") == "шаб" and gf("ҷавонӣ") == "ҷавонӣ"


def test_eigene_wortfelder_liegen_neben_dem_korpus(tmp_path):
    """Ein eigenes oder geändertes Wortfeld steht in der lokalen Datei; die mitgelieferte bleibt, wie sie ist."""
    from wazan import wortfelder as wf
    mit, eigen = tmp_path / "wortfelder.json", tmp_path / "eigene" / "wortfelder.json"
    mit.write_text(json.dumps({"felder": {"Nacht": {"woerter": ["шаб"]}, "Tag": {"woerter": ["рӯз"]}}}, ensure_ascii=False), encoding="utf-8")
    vorher = mit.read_text(encoding="utf-8")
    felder = wf.laden(mit, eigen)
    felder["Nacht"] = ["шаб", "шом"]
    felder["Freiheit"] = ["озодӣ"]
    del felder["Tag"]
    wf.speichern(felder, eigen, mit)
    assert mit.read_text(encoding="utf-8") == vorher
    assert wf.laden(mit, eigen) == {"Nacht": ["шаб", "шом"], "Freiheit": ["озодӣ"]}


def test_erwartete_typen():
    """Rarefaction: the whole set gives its types, one word gives one, a smaller set gives nan."""
    import math

    import numpy as np

    from wazan.wortindex import erwartete_typen
    f = np.array([5, 3, 1, 1])
    assert erwartete_typen(f, 10) == pytest.approx(4)
    assert erwartete_typen(f, 1) == pytest.approx(1)
    assert math.isnan(erwartete_typen(f, 11))
    # two words, drawn by hand: 1 - P(both the same) for [2, 2] and n = 2 is 1 + 2/3
    assert erwartete_typen(np.array([2, 2]), 2) == pytest.approx(1 + 2 / 3)


def test_grundform_bindewort():
    """Das angehängte «und» gehört nicht zum Wort: дилу ist дил. Die Wortfelder zählen es weiter nicht mit."""
    n = {"дил": 90, "дилу": 6, "хона": 40, "хонаю": 3, "хонаву": 2, "шодӣ": 30, "шодию": 4, "шодиву": 2,
         "орзу": 80, "орз": 1, "оҳ": 50, "оҳу": 9, "нав": 60, "на": 900, "наву": 5, "мо": 500, "мову": 7,
         "тӯй": 20, "тӯ": 2, "тӯю": 3, "гулҳо": 15, "гулҳою": 2, "гул": 70, "ҳамчу": 30}
    gf = wi.Grundformen(lexikon=list(n), haeufigkeit=n)
    assert gf("дилу") == "дил" and gf("хонаю") == "хона" and gf("хонаву") == "хона"
    assert gf("шодию") == "шодӣ" and gf("шодиву") == "шодӣ"     # -ӣ schreibt vor dem Bindewort -и-
    assert gf("орзу") == "орзу" and gf("ҳамчу") == "ҳамчу"      # орз, ҳамч stehen nicht allein
    assert gf("оҳу") == "оҳу"                                    # die Gazelle, von Hand geführt
    assert gf("наву") == "нав" and gf("мову") == "мо" and gf("тӯю") == "тӯй"
    assert gf("гулҳою") == "гул"
    assert not wf.passt("дилу", "дил")                           # Zählung der Wortfelder wie im Buch


def test_grundform_bruchstuecke_und_kurze_woerter():
    """Ein Stamm, der allein kaum vorkommt, trägt kein häufiges Wort; ёр, об, рӯ gelten als Stämme."""
    n = {"забон": 500, "заб": 10, "одам": 1100, "ода": 1, "мисли": 1900, "мисл": 2, "чашми": 3900, "чашм": 880,
         "ёр": 900, "ёри": 300, "ёрам": 110, "ёрон": 200, "ёрӣ": 40, "ёрии": 5, "ҷом": 300, "ҷо": 800,
         "турбат": 9, "турбати": 12, "поён": 60, "по": 400}
    gf = wi.Grundformen(lexikon=["заб", "ода", "мисл", "чашм", "ёра", "ёрӣ", "турб"], haeufigkeit=n)
    assert gf("забон") == "забон" and gf("одам") == "одам"
    assert gf("мисли") == "мисл" and gf("чашми") == "чашм"     # nach der Izofa steht das Wort oft nur so
    assert gf("ёри") == "ёр" and gf("ёрам") == "ёр" and gf("ёрон") == "ёр" and gf("ёрии") == "ёрӣ"
    assert gf("ҷом") == "ҷом" and gf("поён") == "поён"
    assert gf("турбати") == "турбат"                            # nicht im Lexikon, im Korpus belegt


def test_grundformen_neu(tmp_path):
    (tmp_path / wi.FORMEN).write_text("wort\tgrundform\tn\nдил\tдил\t9\nдилу\tдилу\t2\n", encoding="utf-8")
    assert wi.grundformen_neu(tmp_path) == 1
    assert (tmp_path / wi.FORMEN).read_text(encoding="utf-8") == "wort\tgrundform\tn\nдил\tдил\t9\nдилу\tдил\t2\n"
