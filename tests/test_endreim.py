"""End rhyme as a feature (src/wazan/endreim.py): invented lines, no verse from the corpus."""
from wazan.corpus_core import free_verse_shares
from wazan.endreim import endreim, schluessel


def test_schluessel_ab_letztem_vokal_und_offene_silbe():
    assert schluessel("дар роҳи дур") == "ур"
    assert schluessel("ин хона") == "на"          # open syllable: with the consonant before
    assert schluessel("ман омадам ҳаво", "ҳаво") == "ам"   # radīf cut off


def test_paarreim_durchgehend():
    text = "Субҳ омад бо гул\nШаб рафт бо булбул\nОб равон дар ҷӯй\nБод вазад бо бӯй\nКӯҳ дар канор\nДашт дар баҳор"
    e = endreim(text)
    assert e["class"] == "continuous" and e["form"] == "partner"


def test_monoreim_mit_radif():
    text = ("Дил ба ту додам ман\nҶон ба роҳ ниҳодам ман\nСар ба по фитодам ман\n"
            "Дар ғаму ёдам ман\nАз ту шодам ман\nБо ту озодам ман")
    e = endreim(text)
    assert e["radif"] is True and e["class"] == "continuous"


def test_ohne_reim_und_zu_kurz():
    text = "Субҳ омад\nКитоб дар даст\nДарахт хомӯш\nОсмон кабуд\nМардум роҳ мераванд"
    assert endreim(text)["class"] == "none"
    assert endreim("як сатр\nду сатр")["class"] is None


def test_treppensatz_wird_angehaengt():
    gestuft = "Субҳ омад\nбо гул\nШаб рафт\nбо булбул\nОб равон\nдар ҷӯй\nБод вазад\nбо бӯй"
    assert endreim(gestuft)["class"] == "continuous"


def test_freivers_anteil_in_beiden_lesarten():
    def p(s, r, z):
        return {"features": {"meter_status": s, "end_rhyme": r, "lines": z}}
    poems = [p("free_verse", "continuous", 10), p("free_verse", "none", 10), p("identified", "continuous", 20)]
    s = free_verse_shares(poems)
    assert s["by_poems"] == round(2 / 3, 4) and s["without_continuous_rhyme_by_poems"] == round(1 / 3, 4)
    assert s["by_lines"] == 0.5 and s["without_continuous_rhyme_by_lines"] == 0.25
