"""Gegenprüfung über die persische Fassung: Zuordnung der Maßnamen, Bewertung, keine Texte in der Liste."""
import json
import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W / "scripts/pruefung"))
from persisch_gegenpruefung import bewerten, klasse  # noqa: E402

LISTE = json.loads((W / "data/validierung/persisch_gegenpruefung.json").read_text(encoding="utf-8"))
K = LISTE["klassen"]


def test_klasse():
    assert klasse("mujtathth musamman makhbūn aṣlam", K) == 5
    assert klasse("ramal musamman maḥdhūf", K) == 0
    assert klasse("hazaj musamman ashtar", K) == "aussen"
    assert klasse("unknown", K) is None


def test_liste_ohne_text():
    erlaubt = {"id", "quelle", "ort", "verse", "modell_mass", "modell_anteil", "wazan_17_12", "stichprobe", "id_vorher"}
    ids = [g["id"] for g in LISTE["gedichte"]]
    assert len(ids) == len(set(ids)) and len(ids) >= 200
    for g in LISTE["gedichte"]:
        assert set(g) <= erlaubt


def test_bewerten():
    s = {"schwelle": {"rueckgang_hoechstens": 2, "sicher_ab": 0.8}}
    z = [{"id": f"P{i}", "modell_mass": 1, "modell_anteil": 0.6, "wazan_17_12": 1, "wazan": 1} for i in range(10)]
    assert not bewerten(z, s)["verschlechtert"]
    z[0]["wazan"] = 2
    assert not bewerten(z, s)["verschlechtert"]
    z[1]["modell_anteil"], z[1]["wazan"] = 0.9, 3
    e = bewerten(z, s)
    assert e["verschlechtert"] and e["sicher_gekippt"] == ["P1"]


def test_bewerten_ausgleich_zaehlt_nicht():
    s = {"schwelle": {"rueckgang_hoechstens": 2, "sicher_ab": 0.8}}
    z = [{"id": f"P{i}", "modell_mass": 1, "modell_anteil": 0.6, "wazan_17_12": 1, "wazan": 1} for i in range(6)]
    for i in range(3):
        z[i]["wazan"] = 2
    for i in range(3, 6):
        z[i]["wazan_17_12"] = 2
    e = bewerten(z, s)
    assert len(e["gekippt"]) == 3 and len(e["neu_gleich"]) == 3 and e["verschlechtert"]


def test_bewerten_fehlendes_gedicht():
    s = {"schwelle": {"rueckgang_hoechstens": 2, "sicher_ab": 0.8}}
    z = [{"id": "P1", "modell_mass": 1, "modell_anteil": 0.6, "wazan_17_12": 1, "wazan": None, "fehlt": True}]
    e = bewerten(z, s)
    assert e["verschlechtert"] and e["fehlen"] == ["P1"]
