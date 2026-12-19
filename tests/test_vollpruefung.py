"""The scripts of the full check: cutting lines, ordering pieces anew, finding reprints, notes per volume."""
import json
import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W / "scripts" / "import"))
import band_vermerke  # noqa: E402
import gemeinfrei_export  # noqa: E402
import stuecke_bereinigen as sb  # noqa: E402
import teilbelege  # noqa: E402


def test_feinschnitt_hebt_beitext_auf():
    """Date and dedication leave the verse but are kept; a wrapped verse becomes one line."""
    text = "Ба дӯст\nаз дили ман\nмеравад\nёди ту\n\n1984"
    neu, heraus = sb.feinschnitt(text, {"zeilen": {"Beischrift": [0], "Datierung": [5]}, "verbinden": [[1, 2]]})
    assert neu == "аз дили ман меравад\nёди ту"
    assert heraus == [{"art": "Beischrift", "zeile": "Ба дӯст"}, {"art": "Datierung", "zeile": "1984"}]


def test_verbinde_bindestrich():
    assert sb.verbinde("гули кар-", "данд") == "гули карданд"
    assert sb.verbinde("гули чаман-", "чаман") == "гули чаман-чаман"


def _gedicht(i, text, werk="W_a", datei="a", **mehr):
    return {"id": i, "author_id": "A_x", "work_id": werk, "text": text, "text_sha256": i, "title": i,
            "attestations": [{"work_id": werk, "page": 1}], "contributor": {"source_filename": datei, "page": 1}, **mehr}


def test_bruchstueck_wird_gefunden():
    """The half of a reprint counts as the same poem, a different poem does not."""
    ganz = "\n".join(["дарахти сабз дар боғи баҳорон", "ситора дар дили шабҳои торик", "садои об меояд зи кӯҳсор",
                      "парастуҳо ба хона бозгаштанд", "насими субҳ бӯи гул биёрад", "чароғи хонаро хомӯш кардам"])
    paare = teilbelege.paare([_gedicht("P1", ganz), _gedicht("P2", "\n".join(ganz.split("\n")[:3]), "W_b"),
                              _gedicht("P3", "мактуби туро хондаму гиристам\nкабӯтар бар лаби бом нишаста\nқалам дар дасти ман", "W_b")])
    assert [(k, l) for k, l, *_ in paare] == [("P2", "P1")]


def test_vermerk_nennt_gattung_fremdteile_und_verzeichnis():
    corpus = {"poems": [_gedicht("P1", "x"), _gedicht("P2", "y", "W_b", "b")]}
    g = {"a": {"gattung": "lyrik", "beleg": "Шеърҳо", "beleg_seite": 2, "fremdteile": [{"art": "Vorwort", "seiten": "3–5"}]},
         "b": {"gattung": "lyrik", "kein_verzeichnis": True}}
    n = band_vermerke.vermerke(corpus, g, {"a": {"eintraege": "4", "anfang": "3", "fehlt": "1"}}, {"P1": "gelesen"})
    assert n["a"]["verzeichnis"]["eintraege"] == 4 and n["a"]["pruefung"] == {"gelesen": 1}
    t = band_vermerke.als_text(n, {"W_a": {"author_id": "A_x", "title": "A"}, "W_b": {"author_id": "A_x", "title": "B"}}, {"A_x": "X"})
    assert "„Шеърҳо“, S. 2" in t and "Vorwort, S. 3–5" in t
    assert "kein Gattungswort" in t and "Kein Inhaltsverzeichnis" in t


def test_gemeinfrei_nur_mit_nachweis():
    """Only poems with a proven status leave the local corpus as full texts."""
    c = {"poems": [_gedicht("P1", "x", rechte={"status": "gemeinfrei"}), _gedicht("P2", "y")],
         "works": {"W_a": {"title": "A", "publication_year": 2010}}, "authors": {"A_x": {"name": "X", "name_variants": []}}}
    assert [z["id"] for z in gemeinfrei_export.zeilen(c)["a"]] == ["P1"]


def test_jeder_band_hat_gattung():
    """Every volume in the corpus is named as poetry, with the wording of the book or openly without one."""
    g = json.loads((W / "data/import/gattung.json").read_text(encoding="utf-8"))
    text = (W / "data/import/BAENDE.md").read_text(encoding="utf-8")
    for ordner in [z.split("`")[1] for z in text.splitlines() if z.startswith("- Quelle: ")]:
        assert g[ordner]["gattung"] == "lyrik", ordner
        assert g[ordner].get("kein_verzeichnis") or (W / f"data/import/verzeichnis/{ordner}.tsv").exists(), ordner


def test_reihe_wird_am_reim_geteilt():
    import nachtrag_luecken
    S = {1: ["7", "Аа баҳор", "Бб нигор", "Вв дарахт", "Гг диёр", "Дд сафар", "Ее хабар,", "кашида", "Жж сухан", "Зз гузар"]}
    g = nachtrag_luecken.gruppen(S, [1], 4, "ЧОРПОРА")
    assert [len(x["zeilen"]) for x in g] == [4, 4]
    assert g[1]["zeilen"][1] == "Ее хабар, кашида"                 # klein beginnende Zeile setzt die vorige fort


def test_zeilenabgleich_zaehlt_nur_versartiges():
    import zeilen_abdeckung as z
    b = {"баҳор", "омад", "чаман"}
    assert z.versartig(["Баҳор омад,", "Чаман омад,", "Баҳор омад."], b)
    assert not z.versartig(["баҳор омад", "чаман омад", "баҳор омад"], b)
    assert z.fremdseiten({"fremdteile": [{"seiten": "3–5, 9"}, {"seiten": None}]}) == {3, 4, 5, 9}
