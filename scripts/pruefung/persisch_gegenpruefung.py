"""persisch_gegenpruefung.py [--liste] -- Gegenprüfung der Maßbenennung über die persische Fassung.

Für die Gedichte in data/validierung/persisch_gegenpruefung.json liegt ein unabhängiges Urteil vor: ein persisches
Maßmodell (GPT2-FA, nachtrainiert auf Ganjoor-Daten, siehe scripts/pruefung/persisch_modell/) hat die persische
Fassung desselben Gedichts gelesen. Das Skript rechnet wazan auf der tadschikischen Fassung (lokaler Korpus) neu und
vergleicht das Maß. Es prüft nur die Benennung des Maßes gebundener Gedichte, nicht frei gegen gebunden.

Vor jeder Regeländerung laufen lassen (auch: methode_pruefen.py ... --persisch). Exit-Code 1, wenn die Übereinstimmung
um mehr als `schwelle.rueckgang_hoechstens` Gedichte unter den Stand der Liste fällt oder ein Gedicht kippt, bei dem
das Modell sicher war (Mehrheitsanteil ≥ `schwelle.sicher_ab`). Braucht den lokalen Korpus; in CI läuft es nicht."""
import json
import logging
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(W / "src"))
logging.disable(logging.WARNING)

LISTE = W / "data/validierung/persisch_gegenpruefung.json"
KORPUS = W / "tajik_corpus/corpus/corpus.json"
# Varianten des letzten Fußes gelten als dasselbe Maß wie maḥdhūf (so auch die Klassen des Modells)
VARIANTE = {"aṣlam": "maḥdhūf", "maqṣūr": "maḥdhūf", "musbagh": "maḥdhūf", "abtar": "maḥdhūf"}


def klasse(name, klassen):
    """wazan-Maßname → Klassennummer des Modells; None ohne Maß, 'aussen' bei einem Maß außerhalb der Klassen."""
    if not name or name == "unknown":
        return None
    n = " ".join(VARIANTE.get(x, x) for x in str(name).split())
    for k, v in klassen.items():
        if v == n:
            return int(k)
    # the full last foot (no variant named) has no class of its own in the model: like the other forms
    # of the last foot it counts as the maḥdhūf class of the same metre, if there is one
    for k, v in klassen.items():
        if v == n + " maḥdhūf":
            return int(k)
    return "aussen"


def kappa(a, b):
    n = len(a)
    if not n:
        return float("nan")
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in ca) / n / n
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def pruefen(liste=None, korpus=None):
    from wazan.analyzer import EnhancedTajikPoemAnalyzer
    from wazan.corpus_core import extract_features
    liste = liste or json.loads(LISTE.read_text(encoding="utf-8"))
    korpus = korpus or json.loads(KORPUS.read_text(encoding="utf-8"))
    nach_id = {p["id"]: p for p in korpus["poems"]}
    an = EnhancedTajikPoemAnalyzer(enable_corpus=False)
    zeilen = []
    for g in liste["gedichte"]:
        p = nach_id.get(g["id"])
        if p is None:
            zeilen.append({**g, "wazan": None, "fehlt": True})
            continue
        f = extract_features(json.loads(json.dumps(asdict(an.analyze_poem(p["text"])), default=str)))
        zeilen.append({**g, "wazan": klasse(f.get("meter"), liste["klassen"]), "status": f.get("meter_status")})
    return zeilen


def bewerten(zeilen, liste):
    s = liste["schwelle"]
    da = [z for z in zeilen if not z.get("fehlt")]
    gleich = [z for z in da if z["wazan"] == z["modell_mass"]]
    vorher = [z for z in da if z["wazan_17_12"] == z["modell_mass"]]
    gekippt = [z for z in da if z["wazan_17_12"] == z["modell_mass"] and z["wazan"] != z["modell_mass"]]
    sicher_gekippt = [z for z in gekippt if z["modell_anteil"] >= s["sicher_ab"]]
    k = kappa([str(z["wazan"]) for z in da], [str(z["modell_mass"]) for z in da])
    fehlen = [z["id"] for z in zeilen if z.get("fehlt")]
    schlechter = len(gekippt) > s["rueckgang_hoechstens"] or bool(sicher_gekippt) or bool(fehlen)
    return {"gedichte": len(da), "fehlen": fehlen, "gleich": len(gleich), "stand_liste": len(vorher),
            "kappa": round(k, 3), "gekippt": [z["id"] for z in gekippt], "sicher_gekippt": [z["id"] for z in sicher_gekippt],
            "neu_gleich": [z["id"] for z in gleich if z["wazan_17_12"] != z["modell_mass"]],
            "frei_statt_gebunden": [z["id"] for z in da if z.get("status") == "free_verse"],
            "verschlechtert": schlechter}


def main():
    if not KORPUS.exists():
        sys.exit(f"{KORPUS} fehlt: die Gegenprüfung braucht den lokalen Korpus mit Gedichttexten.")
    liste = json.loads(LISTE.read_text(encoding="utf-8"))
    z = pruefen(liste)
    e = bewerten(z, liste)
    print(f"Gegenprüfung persisch: gleiches Maß {e['gleich']}/{e['gedichte']} (Stand der Liste {e['stand_liste']}), "
          f"κ {e['kappa']}")
    for k in ("fehlen", "gekippt", "sicher_gekippt", "neu_gleich", "frei_statt_gebunden"):
        if e[k]:
            print(f"  {k}: {', '.join(e[k])}")
    if "--liste" in sys.argv:
        for x in z:
            if x.get("wazan") != x["modell_mass"]:
                print(f"  {x['id']}: wazan {x.get('wazan')} / Modell {x['modell_mass']} (Anteil {x['modell_anteil']})")
    print("VERSCHLECHTERT" if e["verschlechtert"] else "ok")
    sys.exit(1 if e["verschlechtert"] else 0)


if __name__ == "__main__":
    main()
