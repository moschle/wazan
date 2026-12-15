"""Reprints and versions in the statistics: a poem printed again is one poem, counted at its first
printing; counted by printing it enters every volume that carries it, and then without a test."""
import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W / "src"))
from wazan.corpus_analysis import compare_groups, group_poems  # noqa: E402
from wazan.abgleich import beleg_vergleichen, fassungen_suchen, kandidaten, vergleiche  # noqa: E402
from wazan.corpus_core import Corpus, abdruck_arten, abdrucke, frueherer_druck  # noqa: E402

TEXT = "якум мисраъ\nдуюм мисраъ\nсеюм мисраъ"


def korpus(tmp_path):
    c = Corpus(tmp_path)
    for i in range(5):
        c.add_poem(title=f"Шеър {i}", text=f"{TEXT}\n{i}", author="А", work_title="Аввал",
                   work_kw={"publication_year": 1990})
    for i in range(3):  # reprinted in the second volume
        c.add_poem(title=f"Шеър {i}", text=f"{TEXT}\n{i}", author="А", work_title="Дуюм",
                   work_kw={"publication_year": 2000})
    nav = c.add_poem(title="Нав", text=f"{TEXT}\nтағйир", author="А", work_title="Дуюм",
                     work_kw={"publication_year": 2000})
    p = next(x for x in c.data["poems"] if x["id"] == nav)
    p["fassungen"] = [{"poem_id": "P0001", "werk": "Аввал", "beziehung": "neufassung"}]
    return c, p


def test_wiederabdruck_ist_kein_neues_gedicht(tmp_path):
    c, _ = korpus(tmp_path)
    assert len(c.data["poems"]) == 6
    assert abdrucke(c.data["poems"][0])[0].endswith("1990")
    assert c.statistics()["reprints"] == 3 and c.statistics()["versions"] == 1


def test_zaehlung_nach_erstdruck_und_nach_abdruck(tmp_path):
    c, _ = korpus(tmp_path)
    erst = {k: len(v) for k, v in group_poems(c, "work").items()}
    alle = {k: len(v) for k, v in group_poems(c, "work", abdrucke=True).items()}
    assert erst == {"Аввал": 5, "Дуюм": 1}
    assert alle == {"Аввал": 5, "Дуюм": 4}
    assert len(group_poems(c, "author", abdrucke=True)["А"]) == 9


def test_kein_test_bei_zaehlung_nach_abdruck(tmp_path):
    c, _ = korpus(tmp_path)
    res = compare_groups(c, "work", "Аввал", "Дуюм", abdrucke=True)
    assert not any("test" in v for v in res["features"].values())


def test_fassung_eines_frueheren_drucks(tmp_path):
    c, p = korpus(tmp_path)
    assert frueherer_druck(p, c.data) == "neufassung"
    assert frueherer_druck(c.data["poems"][0], c.data) is None
    assert [k for _, k in abdruck_arten(p, c.data)] == ["fassung"]


def test_beleg_mit_geaendertem_wortlaut_ist_fassung(tmp_path):
    c, _ = korpus(tmp_path)
    p = c.data["poems"][0]
    assert [k for _, k in abdruck_arten(p, c.data)] == ["erst", "wieder"]
    p["attestations"][1]["beziehung"] = "ueberarbeitung"
    assert [k for _, k in abdruck_arten(p, c.data)] == ["erst", "fassung"]
    assert c.statistics()["versions"] == 2 and c.statistics()["reprints"] == 2


def test_gleicher_wortlaut_unter_eigenem_datensatz_zaehlt_nicht_doppelt(tmp_path):
    c, p = korpus(tmp_path)
    p["fassungen"][0]["beziehung"] = "wiederabdruck"
    assert {k: len(v) for k, v in group_poems(c, "work").items()} == {"Аввал": 5}
    assert len(group_poems(c, "work", abdrucke=True)["Дуюм"]) == 4


ERST = "дили ман дар ҳавои ту парвоз мекунад\nҷаҳон бе ту барои ман зиндон аст\nбиё ки рӯзи ман шаб шуд"


def alle_bekannt(w):
    return True


def test_lesefehler_sind_keine_aenderung():
    spaeter = ERST.replace("парвоз", "парвсз").replace("зиндон", "зин дон").replace("биё", "биe")
    r = vergleiche(ERST, spaeter, alle_bekannt)
    assert r["beziehung"] == "wiederabdruck" and r["geaendert"] == 0


def test_geaenderter_wortlaut_ist_ueberarbeitung():
    r = vergleiche(ERST, ERST.replace("зиндон аст", "боғи хазон"), alle_bekannt)
    assert r["beziehung"] == "ueberarbeitung"
    assert r["stellen"] == [("зиндон аст", "боги хазон")]


def test_truemmer_der_texterkennung_zaehlen_nicht():
    r = vergleiche(ERST, ERST.replace("зиндон аст", "зфьи чабъ"), lambda w: w not in ("зфьи", "чабъ"))
    assert r["beziehung"] == "wiederabdruck"


def test_anderes_gedicht_ist_neufassung():
    r = vergleiche(ERST, "офтоб аз кӯҳ баромад субҳ шуд\nгулҳо дар боғ шукуфтанд имрӯз\nмурғон суруд хонданд", alle_bekannt)
    assert r["beziehung"] == "neufassung"


def test_kandidaten_ohne_gleichen_anfang():
    texte = {"a": ERST, "b": "сатри нави аввал\n" + ERST, "c": "офтоб аз кӯҳ баромад субҳ шуд имрӯз боз"}
    assert [(a, b) for a, b, _ in kandidaten(texte)] == [("a", "b")]


def test_erstdruck_ist_der_frueheste_nicht_der_zuerst_erfasste(tmp_path):
    c = Corpus(tmp_path)
    for titel, jahr in (("Дер", 2000), ("Барвақт", 1990)):
        c.add_poem(title="Шеър", text=TEXT, author="А", work_title=titel, work_kw={"publication_year": jahr})
    p = c.data["poems"][0]
    assert [c.data["works"][w]["title"] for w in abdrucke(p, c.data["works"])] == ["Барвақт", "Дер"]
    assert [k for _, k in abdruck_arten(p, c.data)] == ["erst", "wieder"]
    assert list(group_poems(c, "work")) == ["Барвақт"]


def test_nur_wiederabdrucke_nur_bei_zaehlung_nach_abdruck(tmp_path):
    c = Corpus(tmp_path)
    for titel, jahr in (("Аввал", 1990), ("Мунтахаб", 2000)):
        c.add_poem(title="Шеър", text=TEXT, author="А", work_title=titel, work_kw={"publication_year": jahr})
    assert "Мунтахаб" not in group_poems(c, "work") and "Мунтахаб" in group_poems(c, "work", abdrucke=True)


def test_eine_aenderung_in_langem_text_bleibt_aenderung():
    lang = " ".join(["калима"] * 2500)
    r = vergleiche(lang + " зиндон аст", lang + " боғи хазон", alle_bekannt)
    assert r["beziehung"] == "ueberarbeitung"


def test_wort_im_wort_ist_kein_lesefehler():
    assert vergleiche(ERST.replace("шаб", "ишабанд"), ERST, alle_bekannt)["woerter_geaendert"] == 1
    assert vergleiche(ERST.replace("парвоз", "парво"), ERST, alle_bekannt)["woerter_geaendert"] == 0


LANG = "\n".join(f"сатри {w} дар боғи дили ман мешукуфад" for w in ("якум", "дуюм", "сеюм", "чорум", "панҷум"))


def test_beleg_und_fassungen_ohne_handarbeit(tmp_path, monkeypatch):
    """An OCR variant and a changed version, imported and reloaded: no relation seeded by hand."""
    from wazan import abgleich
    monkeypatch.setattr(abgleich, "lexikon", lambda: frozenset())
    c = Corpus(tmp_path)
    kw = lambda jahr: {"publication_year": jahr}
    c.add_poem(title="Шеър", text=LANG, author="А", work_title="Аввал", work_kw=kw(1990))
    c.add_poem(title="Шеър", text=LANG, author="А", work_title="Дуюм", work_kw=kw(2000))
    c.add_poem(title="Дигар", text="мисраи нав\n" + LANG.replace("панҷум дар боғи дили ман", "охир аз кӯҳи баланди дур"),
               author="А", work_title="Сеюм", work_kw=kw(2010))
    p = c.data["poems"][0]
    r = beleg_vergleichen(p, p["attestations"][1], LANG.replace("мешукуфад", "мешукуфaд"))
    assert r["beziehung"] == "wiederabdruck"
    assert [x[:2] for x in fassungen_suchen(c.data)] == [("P0001", "P0002")]
    assert fassungen_suchen(c.data) and len(c.data["poems"][1]["fassungen"]) == 1  # repeatable
    c.save()
    d = Corpus(tmp_path).data
    assert [k for q in d["poems"] for _, k in abdruck_arten(q, d)] == ["erst", "wieder", "fassung"]
