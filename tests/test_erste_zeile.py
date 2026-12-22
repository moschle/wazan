"""Erste Zeile: Zeile 1 ist ein Vers; vor dem ersten Vers fallen nur Überschrift, Widmung, Klammerzeile und Motto weg.
Dieselbe Regel gibt den analysierten Rumpf und den Gedichtanfang (incipit)."""
from wazan.analyzer import PoemPreprocessor
from wazan.corpus_core import incipit

V1, V2, V3 = "Шаб мерасад", "Аз кӯҳсор оҳиста,", "Ситораҳо меоянд."


def kopf(*zeilen):
    return PoemPreprocessor().kopf(list(zeilen))


def test_kurze_erste_zeile_ist_ein_vers():
    assert kopf(V1, V2, V3) == 0                                  # bis 2.5.4 als Titel weggelassen
    assert PoemPreprocessor().extract_poem_body("\n".join([V1, V2, V3]))["body_lines"] == [V1, V2, V3]
    assert incipit("\n".join([V1, V2, V3])) == V1


def test_was_vor_dem_ersten_vers_wegfaellt():
    assert kopf("ДАР СОҲИЛИ АНДӮҲ", V1, V2) == 1                  # Überschrift in Versalien (Dilorom)
    assert kopf("ЧАРО?!", V1, V2) == 1
    assert kopf("1.", V1, V2) == 1 and kopf("***", V1, V2) == 1  # Nummer, Sternchen
    assert kopf("(Ба модарам)", V1, V2) == 1                     # Widmung in Klammern (Dilorom)
    assert kopf("Ба Лоиқ Шерали", V1, V2) == 1                   # Widmung: Ба + Name
    assert kopf("ШЕЪР", "(Ба модарам)", V1, V2) == 2              # Überschrift und Widmung
    assert kopf("«Дил агар дарёст, дарё бекарон аст»", "Ҳофиз", V1, V2) == 2   # Motto mit Autor
    assert kopf(V2, "ДАР СОҲИЛИ АНДӮҲ", V3) == 0                 # nach dem ersten Vers fällt nichts mehr weg


def test_gedichtanfang_nie_ueberschrift_oder_widmung():
    text = "\n".join(["ДАР СОҲИЛИ АНДӮҲ", "(Ба модарам)", V2, V3])
    assert incipit(text) == V2
    assert incipit("") == "" and incipit("ДАР СОҲИЛИ АНДӮҲ") == ""
