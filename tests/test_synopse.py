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


def baende(tmp_path, titel, stuecke, seiten=()):
    """Split volumes as files: {ordner: [(page, title, verses)]} and recognised pages {(ordner, page): lines}."""
    import json
    from nachdrucke_wortlaut import Baende
    d = tmp_path / "daten" / "basis"
    (d / "gedichte").mkdir(parents=True)
    for o, st in stuecke.items():
        (d / "gedichte" / f"{o}.jsonl").write_text("\n".join(
            json.dumps({"page": s, "title": t, "lines": z}) for s, t, z in st), encoding="utf-8")
    for (o, s), z in dict(seiten).items():
        (d / o / "ocr").mkdir(parents=True, exist_ok=True)
        (d / o / "ocr" / f"p{s:04d}.txt").write_text("\n".join(z), encoding="utf-8")
    return Baende(tmp_path / "daten", titel)


def test_wortlaut_der_nachdrucke_wird_geholt(tmp_path):
    from nachdrucke_wortlaut import nachtragen
    c, p = korpus(tmp_path)
    zwei, drei, vier = p["attestations"][1:]
    zwei["page"], drei["page"], vier["page"] = 5, 6, 7
    b = baende(tmp_path, {"d": "Дуюм", "s": "Сеюм", "v": "Чорум", "fremd": "Бегона"},
               {"d": [(5, "Шеър", VERSE[1:])], "fremd": [(5, "Шеър", ["дигар"])],
                "s": [(6, "Шеър", ["якум"]), (6, "Шеър", ["дигар"])], "v": [(1, "Дигар", ["дигар"])]},
               {("v", 7): ["7", *VERSE[:4], "ватан модари азизи мост", "сатри шеъри дигаре ки баъд меояд"]})
    zahl = nachtragen(c.data, b)
    assert zwei["text"] == "\n".join(VERSE[1:]) and zwei["wortlaut_aus"] == "stueck"
    assert zahl["Сеюм", "mehrdeutig"] == 1 and "text" not in drei
    assert vier["wortlaut_aus"] == "seite" and vier["text"].splitlines() == [*VERSE[:4], "ватан модари азизи мост"]
    p["text"] += "\nсатри нав"
    assert sum(n for (_, was), n in nachtragen(c.data, b).items() if was.startswith("neu verglichen")) == 2


def test_nachdruck_ohne_seite_wird_an_seinen_versen_gefunden(tmp_path):
    from nachdrucke_wortlaut import nachtragen
    c, p = korpus(tmp_path)
    b = baende(tmp_path, {"d": "Дуюм"}, {"d": [(8, "Сарлавҳаи дигар", VERSE[:4]), (9, "Бегона", ["чизи дигар дар ин ҷо", VERSE[4]])]})
    nachtragen(c.data, b)
    assert p["attestations"][1]["text"] == "\n".join(VERSE[:4]) and p["attestations"][1]["wortlaut_aus"] == "verse"


def test_anders_geschnittenes_stueck_ist_keine_fassung(tmp_path):
    from nachdrucke_wortlaut import nachtragen
    c, p = korpus(tmp_path)
    p["attestations"][1]["page"] = 5
    p["text"] = "\n".join(VERSE + [f"{v} дигарбора" for v in VERSE])
    teile = p["text"].splitlines()
    b = baende(tmp_path, {"d": "Дуюм"}, {"d": [(5, "Шеър", teile[:3]), (6, "Идома", teile[3:])]})
    assert nachtragen(c.data, b)["Дуюм", "anders geschnitten"] == 1 and "text" not in p["attestations"][1]


def test_beitext_ist_keine_aenderung():
    spaeter = ["Ба Лоиқ Шералӣ", *VERSE, "Аскар Ҳаким", "Душанбе, 1997"]
    r = gegenueberstellen("\n".join(VERSE), "\n".join(spaeter), bekannt, namen=("Аскар Ҳаким",))
    assert arten(r) == {} and [x["art"] for x in r].count("beitext") == 3
    p, a = {"text": "\n".join(VERSE)}, {}
    beleg_vergleichen(p, a, "\n".join(spaeter), ("Аскар Ҳаким",))
    assert a["beziehung"] == "wiederabdruck" and a["text"].startswith("Ба Лоиқ")


def test_wort_in_die_naechste_zeile_gerutscht():
    neu = [VERSE[0].rsplit(" ", 1)[0], VERSE[0].rsplit(" ", 1)[1] + " " + VERSE[1], *VERSE[2:]]
    r = vergleich(neu)
    assert arten(r) == {}
    pruefe_vollstaendig(r, VERSE, neu)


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


def test_baum_haengt_den_korpustext_an_den_frueheren_druck(tmp_path, monkeypatch):
    """Führt das Korpus den späteren Druck als Text, so läuft die Kante trotzdem vom früheren zum späteren."""
    from wazan.ansichten import fassungsbaum as fb
    c, p = korpus(tmp_path)
    alt = "\n".join([VERSE[0], "ситораҳо дар осмони кабуд медурахшанд", *VERSE[2:]])
    beleg_vergleichen(p, p["attestations"][1], alt)
    werke = c.data["works"]
    frueh, eigen = p["attestations"][1]["work_id"], p["work_id"]
    werke[frueh]["publication_year"] = werke[eigen]["publication_year"] - 10
    monkeypatch.setattr(fb, "_daten", lambda: (c.data, {p["id"]: p}))
    _, kanten = fb.graph((p["id"],))
    k = next(k for k in kanten if (p["id"], frueh) in (k["von"], k["nach"]))
    assert k["von"] == (p["id"], frueh) and k["nach"] == (p["id"], eigen)
    assert k["verse"] == {"geaendert": 0, "umgestellt": 0, "entfallen": 1, "neu": 1}
    assert not any(k["nach"] == (p["id"], frueh) for k in kanten)


def test_gebeugte_woerter_sind_kein_lesefehler():
    """A change of wording with inflected words is a change, not debris; garbled letters stay debris."""
    from wazan.abgleich import ist_wort, vergleiche
    assert all(map(ist_wort, ("хатоям", "хаштуми", "гунохам"))) and not ist_wort("фщкъ")
    a = "ман аз айбу гуноҳам шарм дорам дар ин дунё"
    assert vergleiche(a, a.replace("айбу гуноҳам", "ҷурму хатоям"))["beziehung"] == "ueberarbeitung"
    assert vergleiche(a, a.replace("айбу гуноҳам", "фщкъ жъэр"))["beziehung"] == "wiederabdruck"
