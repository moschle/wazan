"""Werke einer Stichprobe tragen ihre Gruppe ins Korpus."""
import csv
import json
from dataclasses import asdict
from pathlib import Path

from wazan.corpus_core import Work

W = Path(__file__).resolve().parent.parent


def test_werk_traegt_gruppe():
    w = asdict(Work(id="W_x", author_id="A_x", title="T", gruppe="zufallsvergleich"))
    assert w["gruppe"] == "zufallsvergleich"
    assert asdict(Work(id="W_y", author_id="A_y", title="T"))["gruppe"] is None


def test_ziehliste_und_werke_passen():
    """Jeder eingelesene Band ist gezogen oder nachgerückt und als Zufallsvergleich gekennzeichnet."""
    e = W / "data/import/dushanbe_neu_zufall_2026-12-18"
    baende = [r["ordner"] for r in csv.DictReader(open(e / "baende.csv", encoding="utf-8"))]
    werke = json.loads((e / "werke.json").read_text(encoding="utf-8"))
    zeilen = [z.split("\t") for z in (W / "data/vergleichsgruppe_zufall_2026-12-18/ziehung.tsv")
              .read_text(encoding="utf-8").splitlines() if z and not z.startswith(("#", "jahrzehnt"))]
    genommen = {z[3] for z in zeilen if z[1] in ("gezogen", "nachgerückt")}
    assert {b.split("__", 1)[1] for b in baende} == genommen
    assert all(werke[b]["gruppe"] == "zufallsvergleich" for b in baende)
    autoren = [z[4] for z in zeilen if z[1] in ("gezogen", "nachgerückt")]
    assert len(autoren) == len(set(autoren))   # höchstens ein Band je Dichter:in


def test_erweiterung_auf_zehn():
    """Die Erweiterung behält die 21 Bände und nimmt je Jahrzehnt höchstens zehn, einen je Dichter:in."""
    e = W / "data/import/dushanbe_neu_zufall2_2026-12-18"
    baende = [r["ordner"] for r in csv.DictReader(open(e / "baende.csv", encoding="utf-8"))]
    werke = json.loads((e / "werke.json").read_text(encoding="utf-8"))
    zeilen = [z.split("\t") for z in (W / "data/vergleichsgruppe_zufall_2026-12-18/ziehung_10.tsv")
              .read_text(encoding="utf-8").splitlines() if z and not z.startswith(("#", "jahrzehnt"))]
    neu = {z[3] for z in zeilen if z[1] in ("gezogen", "nachgerückt")}
    assert {b.split("__", 1)[1] for b in baende} == neu
    assert all(werke[b]["gruppe"] == "zufallsvergleich" for b in baende)
    alle = [z for z in zeilen if z[1] in ("bisher", "gezogen", "nachgerückt")]
    assert len([z for z in alle if z[1] == "bisher"]) == 20   # one of the first 21 was no volume of poems
    assert len({z[4] for z in alle}) == len(alle)
    for d in {z[0] for z in alle}:
        assert sum(1 for z in alle if z[0] == d) <= 10


def test_nachgepruefte_stuecke_sind_draussen():
    """Als Nicht-Gedicht bestätigte Stücke stehen nicht mehr in den öffentlichen Daten."""
    liste = json.loads((W / "data/import/nachpruefung_2026-12-18.json").read_text(encoding="utf-8"))
    daten = json.loads((W / "tajik_corpus/exports/features_public.json").read_text(encoding="utf-8"))
    gedichte = daten["poems"] if isinstance(daten, dict) else daten
    ids = {p["id"] for p in gedichte}
    assert ids and not ids & set(liste["weg"])
    for name in ("vollpruefung_weg2_2026-12-19.json", "feinschnitt_2026-12-19.json"):
        weg = json.loads((W / "data/import" / name).read_text(encoding="utf-8")).get("weg", {})
        assert weg and not ids & set(weg)
    belege = json.loads((W / "data/import/teilbelege_2026-12-19.json").read_text(encoding="utf-8"))["belege"]
    assert not ids & {b["geht"] for b in belege}
