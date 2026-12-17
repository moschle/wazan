"""Zieht einen verschlossenen Testanteil zum Handlesen aus den 2026-12 importierten Bänden.

Geschichtet nach Band (Anteil an den Gedichten des Bandes) und innerhalb des Bandes nach errechnetem
Status (frei / gebunden), damit beide vertreten sind. Von einem Doston oder einer Vierzeiler-Reihe
(teil_von) kommt höchstens ein Stück. Ausgabe:
  data/validierung/testanteil_2026_12/schluessel.json   IDs, Seed, Verfahren (versioniert)
  data/validierung/testanteil_2026_12/leseblatt.md      Text, Titel, Band, Seite, ohne Rechnung (nur lokal)
Aufruf: python scripts/pruefung/testanteil_ziehen.py [SEED]
"""
import json
import random
import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
ZIEL = W / "data/validierung/testanteil_2026_12"
BAENDE = ["mumin-kanoat__sharora", "mumin-kanoat__otashi-ishq", "mumin-kanoat__oinai-beghubori-man",
          "gulnoz__az-nigoh-to-sher", "gulnoz__parvozi-dunyo"]
N = 40


def main(seed=20261217):
    d = json.loads((W / "tajik_corpus/corpus/corpus.json").read_text(encoding="utf-8"))
    werke = d["works"]
    rng = random.Random(seed)
    nach_band = {b: [p for p in d["poems"] if (p.get("contributor") or {}).get("source_filename") == b] for b in BAENDE}
    gesamt = sum(len(v) for v in nach_band.values())
    # größte Reste: Anteil je Band
    roh = {b: N * len(v) / gesamt for b, v in nach_band.items()}
    soll = {b: int(x) for b, x in roh.items()}
    for b in sorted(roh, key=lambda b: roh[b] - soll[b], reverse=True)[:N - sum(soll.values())]:
        soll[b] += 1
    gezogen = []
    for b in BAENDE:
        ps = sorted(nach_band[b], key=lambda p: p["id"])
        frei = [p for p in ps if p["features"].get("meter_status") == "free_verse"]
        geb = [p for p in ps if p["features"].get("meter_status") != "free_verse"]
        n_frei = round(soll[b] * len(frei) / len(ps))
        n_frei = min(max(n_frei, 1 if frei else 0), len(frei))
        for schicht, n in ((frei, n_frei), (geb, soll[b] - n_frei)):
            schicht = schicht[:]
            rng.shuffle(schicht)
            reihen = {p.get("teil_von") for p in gezogen if p.get("teil_von")}
            k = 0
            for p in schicht:
                if k == n:
                    break
                if p.get("teil_von") and p["teil_von"] in reihen:
                    continue
                gezogen.append(p)
                reihen.add(p.get("teil_von"))
                k += 1
    rng.shuffle(gezogen)                       # Reihenfolge auf dem Leseblatt ohne Rückschluss auf die Schicht
    ZIEL.mkdir(parents=True, exist_ok=True)
    (ZIEL / "schluessel.json").write_text(json.dumps({
        "seed": seed, "gezogen_am": "2026-12-17", "n": len(gezogen),
        "verfahren": ("Geschichtet nach Band (größte Reste) und errechnetem Status frei/gebunden im Band; "
                      "höchstens ein Stück je Doston oder Reihe (teil_von); scripts/pruefung/testanteil_ziehen.py"),
        "verschlossen": ("Bis zur Handlesung wird die Rechnung für diese Gedichte nicht ausgewertet. "
                         "Vor jeder Regeländerung wird erst nach der Lesung gemessen."),
        "baende": soll, "ids": [p["id"] for p in gezogen]}, ensure_ascii=False, indent=1), encoding="utf-8")
    zeilen = ["# Testanteil 2026-12: Leseblatt", "",
              "Bitte je Gedicht eintragen: frei / gebunden (und, wenn sicher, das Maß). "
              "Die Rechnung ist absichtlich nicht angegeben.", ""]
    for i, p in enumerate(gezogen, 1):
        w = werke.get(p["work_id"], {})
        zeilen += [f"## {i}. {p['title']}  ({p['id']})", "",
                   f"{w.get('title', '?')} ({w.get('publication_year', '?')}), PDF-Seite {p['contributor'].get('page')}", "",
                   "Lesung: ______  Maß: ______", "", "```", p["text"].strip(), "```", ""]
    (ZIEL / "leseblatt.md").write_text("\n".join(zeilen), encoding="utf-8")
    print(len(gezogen), soll)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 20261217)
