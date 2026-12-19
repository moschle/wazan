"""Local model interface (ki.py) and the scripts that check its answers (scanvorarbeit.py).
No model runs here: the server is replaced by canned answers. All lines are invented."""
import json

import pytest

from wazan import ki
from wazan import scanvorarbeit as sv


def zeile(n, text, x=0.2, w=0.5, y=None, h=1.0):
    return {"n": n, "text": text, "x": x, "w": w, "y": y if y is not None else 0.1 + 0.03 * n, "h": h}


def seite(nr, texte, art="gedicht", anfaenge=(), verzeichnis=(), gross=()):
    z = [zeile(i, t, h=1.4 if i in gross else 1.0) for i, t in enumerate(texte, 1)]
    return {"seite": nr, "zeilen": z, "seitenart": art, "setzt_fort": False, "pruefart": "lokale KI (Test)",
            "anfaenge": [{"titelzeile": a, "erste_verszeile": a + 1} for a in anfaenge],
            "verzeichnis": [{"titelzeile": t, "druckseite": p} for t, p in verzeichnis]}


@pytest.fixture
def server(monkeypatch):
    """Canned model answer; records what was sent."""
    gesendet = {}

    def anfrage(url, daten=None, zeit=0):
        gesendet["url"], gesendet["daten"] = url, daten
        if url.endswith("/v1/models"):
            return {"data": [{"id": "/modelle/Testmodell.gguf"}]}
        return {"model": "/modelle/Testmodell.gguf",
                "choices": [{"message": {"content": gesendet.get("antwort", "{}")}}]}
    monkeypatch.setattr(ki, "_anfrage", anfrage)
    return gesendet


def bild():
    from PIL import Image
    return Image.new("L", (40, 60), 255)


def test_zeilen_aus_tsv(tmp_path):
    kopf = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
    tsv = tmp_path / "p0001.tsv"
    tsv.write_text(kopf + "1\t1\t0\t0\t0\t0\t0\t0\t1000\t2000\t-1\t\n"
                   "5\t1\t1\t1\t2\t1\t100\t400\t200\t20\t95\tсатри\n5\t1\t1\t1\t2\t2\t320\t400\t100\t20\t95\tдуюм\n"
                   "5\t1\t1\t1\t1\t1\t300\t200\t400\t40\t95\tУНВОН\n", encoding="utf-8")
    z = ki.zeilen_aus_tsv(tsv)
    assert [x["text"] for x in z] == ["УНВОН", "сатри дуюм"]
    assert z[0]["n"] == 1 and z[0]["x"] == 0.3 and z[0]["y"] == 0.1 and z[1]["w"] == 0.32
    assert z[0]["h"] > z[1]["h"]                      # the title is set in larger type
    ohne = tmp_path / "p0002.tsv"                      # no page row (text layer): estimated, still 0..1
    ohne.write_text(kopf + "5\t1\t1\t1\t1\t1\t100\t200\t400\t40\t95\tсатр\n", encoding="utf-8")
    assert 0 < ki.zeilen_aus_tsv(ohne)[0]["x"] < 1


def test_seite_ordnen_nimmt_nur_zeilennummern_der_seite(server):
    server["antwort"] = json.dumps({"page_type": "gedicht", "continues_from_previous": True,
                                    "poem_starts": [{"title_line": 2, "first_verse_line": 3},
                                                    {"title_line": 99, "first_verse_line": None}],
                                    "toc_entries": [{"title_line": 7, "page": 12}]})
    z = [zeile(1, "сатри боло"), zeile(2, "УНВОН"), zeile(3, "сатри якум")]
    a = ki.seite_ordnen(bild(), z, vorseite={"seitenart": "gedicht", "zeilen": z})
    assert a["seitenart"] == "gedicht" and a["setzt_fort"] is True
    assert a["anfaenge"] == [{"titelzeile": 2, "erste_verszeile": 3}]      # line 99 does not exist
    assert a["verzeichnis"] == []
    assert a["pruefart"] == f"lokale KI (Testmodell.gguf, Prompt seite_ordnen {ki.prompt('seite_ordnen')[1]})"
    nachricht = server["daten"]["messages"][1]["content"]
    assert nachricht[0]["image_url"]["url"].startswith("data:image/png;base64,")
    assert "[2] " in nachricht[1]["text"] and "Previous page: type gedicht" in nachricht[1]["text"]
    assert server["daten"]["temperature"] == 0 and "json_schema" in server["daten"]["response_format"]


def test_seite_ordnen_unlesbare_antwort(server):
    server["antwort"] = "kein JSON"
    assert ki.seite_ordnen(bild(), [zeile(1, "сатр")])["seitenart"] is None


def test_lesart_waehlen_gibt_nie_eigenen_wortlaut(server):
    server["antwort"] = '{"choice": 2}'
    a = ki.lesart_waehlen(bild(), ["хол", "ҳол"])
    assert a["wahl"] == 1 and "lesart_waehlen" in a["pruefart"]
    server["antwort"] = '{"choice": 0}'
    assert ki.lesart_waehlen(bild(), ["хол", "ҳол"])["wahl"] is None           # unclear
    server["antwort"] = '{"choice": 7}'
    assert ki.lesart_waehlen(bild(), ["хол", "ҳол"])["wahl"] is None           # outside the candidates
    with pytest.raises(ValueError):
        ki.lesart_waehlen(bild(), ["ҳол"])


def test_ohne_server(monkeypatch):
    monkeypatch.setenv("WAZAN_KI_URL", "http://127.0.0.1:9")
    assert ki.erreichbar() is None
    with pytest.raises(ki.KiNichtErreichbar):
        ki.seite_ordnen(bild(), [zeile(1, "сатр")])
    monkeypatch.setenv("WAZAN_KI_URL", "file:///etc/passwd")
    assert ki.erreichbar() is None


def test_seiten_ohne_modell():
    assert sv.ohne_modell([zeile(1, "23")]) == "bild_oder_leer"
    verz = [zeile(i, f"Унвони шеър {i} ........ {i + 10}") for i in range(1, 8)]
    assert sv.ohne_modell(verz) == "inhaltsverzeichnis"
    assert sv.ohne_modell([zeile(i, "сатри шеър бо чанд калима") for i in range(1, 8)]) is None


def test_pruefschicht_verwirft_fortsetzung_und_kolumnentitel():
    kopf = "НОМИ ШОИР"
    seiten = [
        seite(10, [kopf, "САРЛАВҲАИ ЯКУМ", "сатри якуми шеър", "сатри дуюми шеър"], anfaenge=[2]),
        # continuation page: the model takes the first verse for a title
        seite(11, [kopf, "сатри сеюми шеър", "сатри чоруми шеър"], anfaenge=[2]),
        # the model names the running head, and the dedication instead of the title above it
        seite(12, [kopf, "САРЛАВҲАИ ДУЮМ", "Ба дӯстам", "сатри якум"], anfaenge=[1, 3]),
        seite(13, [kopf, "* * *", "сатри якум", "Унвони калон", "сатри дигар"], anfaenge=[2, 4], gross={4}),
    ]
    koepfe = sv.anfaenge_pruefen(seiten)
    assert koepfe == {kopf}
    assert [a["titel"] for a in seiten[0]["anfaenge_geprueft"]] == ["САРЛАВҲАИ ЯКУМ"]
    assert seiten[1]["anfaenge_geprueft"] == [] and len(seiten[1]["anfaenge_verworfen"]) == 1
    assert [a["titel"] for a in seiten[2]["anfaenge_geprueft"]] == ["САРЛАВҲАИ ДУЮМ"]
    assert [a["titel"] for a in seiten[3]["anfaenge_geprueft"]] == ["* * *", "Унвони калон"]


def test_abgleich_mit_inhaltsverzeichnis_und_paratext_zone():
    seiten = [
        seite(3, ["САРСУХАН", "матни дарози наср дар бораи шоир ва шеъри ӯ"], art="vorwort_nachwort"),
        # preface quoting verses: the model reports poem starts there
        seite(4, ["наср идома дорад ва мисол меорад", "* * *", "сатри мисол", "боз наср"], anfaenge=[2]),
        seite(5, ["ШЕЪРҲО"], art="titelei"),
        seite(6, ["ШЕЪРИ ЯКУМ", "сатри якум", "сатри дуюм", "4"], anfaenge=[1]),
        seite(7, ["сатри сеюм", "ШЕЪРИ БЕ НОМ ДАР ФЕҲРИСТ", "сатри якум", "5"], anfaenge=[1, 2]),
        seite(8, ["сатри охирин", "6"]),
        seite(20, ["МУНДАРИҶА", "Сарсухан ........ 1", "Шеъри якум ........ 4", "Шеъри гумшуда ........ 6"],
              art="inhaltsverzeichnis"),
    ]
    b = sv.abgleich(seiten)
    assert b["versatz"] == 2
    status = {e["titel"]: e["status"] for e in b["eintraege"]}
    assert status == {"Сарсухан": "paratext", "Шеъри якум": "gefunden", "Шеъри гумшуда": "fehlt"}
    assert b["zonen"] == [{"von": 3, "bis": 5, "eintrag": "Сарсухан"}]
    anf = {(a["seite"], a["titel"]): a["status"] for a in b["anfaenge"]}
    assert anf == {(4, "* * *"): "paratext_zone", (6, "ШЕЪРИ ЯКУМ"): "bestaetigt",
                   (7, "ШЕЪРИ БЕ НОМ ДАР ФЕҲРИСТ"): "ohne_eintrag"}
    assert b["zaehlung"]["vom_modell_gemeldet_verworfen"] == 1          # first verse of page 7
    liste = sv.pruefliste("probe", b, seiten)
    assert "Шеъри гумшуда" in liste and "Paratext-Zonen" in liste and "Kein Mensch" in liste


def test_seitenzahl_im_verzeichnis_um_eins_daneben():
    seiten = [seite(6, ["ШЕЪРИ ЯКУМ", "сатри якум", "4"], anfaenge=[1]),
              seite(7, ["ШЕЪРИ ДУЮМ", "сатри якум", "5"], anfaenge=[1]),
              seite(20, ["МУНДАРИҶА", "ШЕЪРҲО", "Шеъри якум", "Шеъри дуюм"], art="inhaltsverzeichnis",
                    verzeichnis=[(2, 4), (3, 4), (4, 6)])]         # the model gave the section line a number
    b = sv.abgleich(seiten)
    assert [e["titel"] for e in b["eintraege"]] == ["Шеъри якум", "Шеъри дуюм"]
    assert [e["status"] for e in b["eintraege"]] == ["gefunden", "gefunden_andere_seite"]
    assert [a["status"] for a in b["anfaenge"]] == ["bestaetigt", "bestaetigt"]
    assert b["anfaenge"][1]["seite_laut_verzeichnis"] == 8
    assert "weicht um eine Seite ab" in sv.pruefliste("probe", b, seiten)


def test_verzeichnis_in_spalten_kommt_vom_modell():
    # the recognition split titles and page numbers into columns: only the model can pair them
    s = seite(30, ["МУНДАРИҶА", "Шеъри якум", "Шеъри дуюм", "4", "9"], art="inhaltsverzeichnis",
              verzeichnis=[(2, 4), (3, 9)])
    eintraege, _ = sv.verzeichnis_lesen([s])
    assert [(e["titel"], e["druckseite"], e["quelle"]) for e in eintraege] == [
        ("Шеъри якум", 4, "lokale KI (Test)"), ("Шеъри дуюм", 9, "lokale KI (Test)")]


def test_ohne_inhaltsverzeichnis_bleibt_alles_offen():
    b = sv.abgleich([seite(6, ["ШЕЪРИ ЯКУМ", "сатри якум", "сатри дуюм"], anfaenge=[1])])
    assert b["eintraege"] == [] and b["anfaenge"][0]["status"] == "ohne_eintrag"
    assert "Kein Inhaltsverzeichnis" in sv.pruefliste("probe", b, [])


def test_gezaehlte_titel_bleiben_verschieden():
    assert sv.gleicher_titel("ШЕЪРИ 2", "Шеъри 2")
    assert not sv.gleicher_titel("ШЕЪРИ 1", "Шеъри 2")
    assert sv.gleicher_titel("ОБИ РАВОН", "Оби равон")


def test_verzeichnis_vereint_skript_und_modell():
    s = seite(40, ["МУНДАРИҶА", "Оби равон .... 5", "Барги сабз", "9", "Роҳи дур", "12"],
              art="inhaltsverzeichnis", verzeichnis=[(3, 9), (5, 12)])
    eintraege, _ = sv.verzeichnis_lesen([s])
    assert {(e["titel"], e["druckseite"]) for e in eintraege} == {("Оби равон", 5), ("Барги сабз", 9), ("Роҳи дур", 12)}


def test_nachwort_am_ende_bleibt_zone_bis_zum_verzeichnis():
    seiten = [seite(1, ["1", "ОБИ РАВОН", "вожаи аввал ин ҷо", "вожаи дуюм ин ҷо"], anfaenge=[2]),
              seite(2, ["2", "ПАСГУФТОР", "матни наср дар ин саҳифа"], art="vorwort_nachwort"),
              seite(3, ["3", "***", "байти намуна дар наср"], anfaenge=[2]),
              seite(4, ["Оби равон .... 1", "Пасгуфтор .... 2"] + [f"Холӣ {c} .... 1" for c in "абвг"],
                    art="inhaltsverzeichnis")]
    b = sv.abgleich(seiten)
    assert b["zonen"] == [{"von": 2, "bis": 3, "eintrag": "Пасгуфтор"}]
    assert [a["status"] for a in b["anfaenge"]] == ["bestaetigt", "paratext_zone"]


def test_pruefliste_zeigt_verworfenes_luecken_und_karge_seiten():
    seiten = [seite(1, ["1", "ОБИ РАВОН", "вожаи аввал ин ҷо", "вожаи дуюм ин ҷо"], anfaenge=[2, 4]),
              seite(2, ["Як байт"], art="bild_oder_leer")]
    b = sv.abgleich(seiten)
    text = sv.pruefliste("band", b, seiten, {"ohne_texterkennung": [3], "ohne_antwort": [4, 5]})
    assert "Vom Modell gemeldet, vom Skript verworfen (1)" in text and "вожаи дуюм ин ҷо" in text
    assert "Seiten ohne Texterkennung (nicht untersucht):** 3." in text and "4, 5." in text
    assert "Seiten mit wenig Text, nicht ans Modell gegeben (1)" in text and "Як байт" in text


def test_eintraege_ohne_seitenversatz_stehen_auf_der_liste():
    seiten = [seite(7, ["Оби равон .... 1", "Роҳи дур .... 3"] + [f"Холӣ {c} .... 9" for c in "абвг"],
                    art="inhaltsverzeichnis")]
    b = sv.abgleich(seiten)
    assert b["versatz"] is None
    assert "Einträge ohne Zuordnung (Seitenversatz nicht bestimmbar) (6)" in sv.pruefliste("band", b, seiten)


def test_titel_ueber_dem_ersten_vers_wenn_das_modell_keine_titelzeile_nennt():
    s = seite(1, ["12", "ОБИ РАВОН", "вожаи аввал ин ҷо", "вожаи дуюм ин ҷо"])
    s["anfaenge"] = [{"titelzeile": None, "erste_verszeile": 3}]
    f = seite(2, ["13", "вожаи севум ин ҷо", "вожаи чорум ин ҷо"])
    f["anfaenge"] = [{"titelzeile": None, "erste_verszeile": 2}]       # continuation: only the page number above
    r = seite(3, ["XIV", "вожаи панҷум ин ҷо", "вожаи шашум ин ҷо"])
    r["anfaenge"] = [{"titelzeile": None, "erste_verszeile": 2}]       # Roman page number above
    sv.anfaenge_pruefen([s, f, r])
    assert r["anfaenge_geprueft"] == []
    assert s["anfaenge_geprueft"] == [{"titelzeile": 2, "titel": "ОБИ РАВОН"}]
    assert f["anfaenge_geprueft"] == [] and f["anfaenge_verworfen"][0]["grund"] == "ohne Titelzeile"


def test_bildseite_eroeffnet_keine_paratext_zone():
    seiten = [seite(1, ["1", "ОБИ РАВОН", "вожаи аввал ин ҷо", "вожаи дуюм ин ҷо"], anfaenge=[2]),
              seite(2, [], art="bild_oder_leer"),
              seite(3, ["3", "РОҲИ ДУР", "вожаи севум ин ҷо", "вожаи чорум ин ҷо"], anfaenge=[2]),
              seite(4, ["Оби равон .... 1", "Роҳи дур .... 2"] + [f"Холӣ {c} .... 1" for c in "абвг"],
                    art="inhaltsverzeichnis")]
    b = sv.abgleich(seiten)
    assert b["zonen"] == []
    assert [a["status"] for a in b["anfaenge"]] == ["bestaetigt", "bestaetigt"]
