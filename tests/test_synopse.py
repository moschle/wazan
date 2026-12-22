"""Versions verse by verse: every verse stands once, and what happened to it is named."""
import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W / "src"))
sys.path.insert(0, str(W / "scripts" / "import"))
from wazan.abgleich import beleg_vergleichen, beleg_veraltet  # noqa: E402
from wazan.corpus_core import Corpus, text_hash  # noqa: E402
from wazan.synopse import gegenueberstellen, wortlaut, zaehlen  # noqa: E402

VERSE = ["сатри якум дар боғи дили ман мешукуфад", "баҳор омад ва гулҳо хандиданд имрӯз",
         "шаби торик аз кӯҳи баланд гузашт", "мурғон суруди озодӣ мехонданд", "ватан модари меҳрубони мост"]


def bekannt(w):
    return True


def vergleich(spaeter):
    return gegenueberstellen("\n".join(VERSE), "\n".join(spaeter), bekannt)


def arten(reihen):
    return {k: n for k, n in zaehlen(reihen).items() if n}


def pruefe_vollstaendig(reihen, frueher, spaeter):
    for seite, verse in (("a", frueher), ("b", spaeter)):
        stehen = [(nr, "".join(x for x, _ in teile)) for r in reihen for nr, teile in r[seite]]
        assert stehen == list(enumerate(verse, 1))


def test_gleicher_text():
    r = vergleich(VERSE)
    assert arten(r) == {} and {x["art"] for x in r} == {"gleich"}


def test_geaendertes_wort_ist_markiert():
    neu = VERSE[:1] + [VERSE[1].replace("хандиданд", "пажмурданд")] + VERSE[2:]
    r = vergleich(neu)
    assert arten(r) == {"geaendert": 1}
    assert ("хандиданд", "anders") in r[1]["a"][0][1] and ("пажмурданд", "anders") in r[1]["b"][0][1]


def test_neuer_und_entfallener_vers():
    neu = VERSE[1:] + ["ситораҳо дар осмони кабуд медурахшанд"]
    r = vergleich(neu)
    assert arten(r) == {"entfallen": 1, "neu": 1}
    pruefe_vollstaendig(r, VERSE, neu)


def test_umgestellte_verse():
    neu = [VERSE[2], VERSE[0], VERSE[1], VERSE[3], VERSE[4]]
    r = vergleich(neu)
    assert arten(r) == {"umgestellt": 1}
    assert next(x["ziel"] for x in r if x["art"] == "umgestellt" and x["b"]) == 3
    pruefe_vollstaendig(r, VERSE, neu)


def test_anders_gebrochene_zeile_ist_keine_aenderung():
    w = VERSE[0].split()
    neu = [" ".join(w[:3]), " ".join(w[3:])] + VERSE[1:]
    r = vergleich(neu)
    assert arten(r) == {} and wortlaut(r[0]["b"]) == " / ".join(neu[:2])
    pruefe_vollstaendig(r, VERSE, neu)


def test_lesefehler_steht_getrennt():
    neu = [VERSE[0].replace("боғи", "боги").replace("мешукуфад", "мешукуфап")] + VERSE[1:]
    r = vergleich(neu)
    assert arten(r) == {} and r[0]["art"] == "lesung"


def test_leerer_text():
    assert arten(gegenueberstellen("", VERSE[0], bekannt)) == {"neu": 1}
    assert gegenueberstellen("", "", bekannt) == []


def test_beleg_kennt_seine_vorlage():
    p, a = {"text": "\n".join(VERSE)}, {}
    beleg_vergleichen(p, a, "\n".join(VERSE[1:]))
    assert a["verglichen_mit"] == text_hash(p["text"]) and a["text_sha256"] == text_hash(a["text"])
    assert not beleg_veraltet(p, a)
    p["text"] += "\nсатри нав"
    assert beleg_veraltet(p, a)


def test_entschiedene_beziehung_bleibt():
    p, a = {"text": "\n".join(VERSE)}, {"beziehung": "neufassung", "entschieden": True}
    beleg_vergleichen(p, a, "\n".join(VERSE))
    assert a["beziehung"] == "neufassung" and a["entschieden"]


def korpus(tmp_path):
    c = Corpus(tmp_path)
    for titel, jahr in (("Аввал", 1990), ("Дуюм", 2000), ("Сеюм", 2010), ("Чорум", 2020)):
        c.add_poem(title="Шеър", text="\n".join(VERSE), author="А", work_title=titel, work_kw={"publication_year": jahr})
    return c, c.data["poems"][0]


def test_wortlaut_der_nachdrucke_wird_geholt(tmp_path):
    from nachdrucke_wortlaut import nachtragen
    c, p = korpus(tmp_path)
    for a, s in zip(p["attestations"][1:], (5, 6, 7)):
        a["page"] = s
    teile = {(5, "Шеър"): [("d", "\n".join(VERSE[1:])), ("fremd", "дигар")],
             (6, "Шеър"): [("s", "якум"), ("s", "дигар")]}
    zahl = nachtragen(c.data, teile, {"d": "Дуюм", "s": "Сеюм", "fremd": "Бегона"})
    assert p["attestations"][1]["text"] == "\n".join(VERSE[1:])
    assert zahl["Сеюм", "mehrdeutig"] == 1 and zahl["Чорум", "ohne Wortlaut"] == 1
    assert "text" not in p["attestations"][2] and "beziehung" not in p["attestations"][3]
    p["text"] += "\nсатри нав"
    assert nachtragen(c.data, teile, {})["Дуюм", "neu verglichen"] == 1


def test_baum_haengt_nachdruck_an_die_naechste_fassung(tmp_path, monkeypatch):
    from wazan.ansichten import fassungsbaum as fb
    c, p = korpus(tmp_path)
    neu = "\n".join([VERSE[0], "ситораҳо дар осмони кабуд медурахшанд", *VERSE[2:]])
    beleg_vergleichen(p, p["attestations"][1], neu)
    beleg_vergleichen(p, p["attestations"][2], neu)
    monkeypatch.setattr(fb, "_daten", lambda: (c.data, {p["id"]: p}))
    _, kanten = fb.graph((p["id"],))
    zwei, drei, vier = sorted(kanten, key=lambda k: c.data["works"][k["nach"][1]]["publication_year"])
    assert zwei["von"] == (p["id"], p["work_id"]) and zwei["verse"] == {"geaendert": 0, "umgestellt": 0, "entfallen": 1, "neu": 1}
    assert drei["von"] == zwei["nach"] and drei["beziehung"] == "wiederabdruck"
    assert vier["beziehung"] is None
