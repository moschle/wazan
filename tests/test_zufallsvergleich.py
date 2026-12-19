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
