#!/usr/bin/env python3
"""Schreibt die gemeinfreien Gedichte als öffentliche Volltexte nach data/gemeinfrei/<ordner>.jsonl.

Nur Gedichttexte von Dichtern, deren Tod vor 1976 belegt ist (Tadschikistan: 50 Jahre nach dem Tod);
Vorworte, Kommentare, Anmerkungen und Lesartenapparate heutiger Herausgeber sind nie in gedichte/*.jsonl.
Übersetzungen (uebersetzung_ab) bleiben draußen, weil die Rechte am Original nicht geprüft sind.
Je Zeile: band, nr, seite(n), titel, verfasser, rechte, nachdruck_von (dubletten.json), text, sha256.

Aufruf: WAZAN_OCR_BASIS=data/gemeinfrei_2026-12-18 gemeinfrei_export.py"""
import hashlib, json, shutil, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import basis  # noqa: E402

ZIEL = basis.ROOT / "data" / "gemeinfrei"


def main():
    ZIEL.mkdir(parents=True, exist_ok=True)
    rf = basis.eingabe("rechte.json")
    r = json.load(open(rf, encoding="utf-8"))
    erst = json.load(open(basis.OUT / "dubletten.json", encoding="utf-8"))
    zf = basis.eingabe("zurueckgestellt.json")
    zurueck = json.load(open(zf, encoding="utf-8")) if zf.exists() else {}
    baende = {b["ordner"]: b for b in basis.baende_csv() if b["ordner"] not in zurueck}
    for ordner in zurueck:
        (ZIEL / f"{ordner}.jsonl").unlink(missing_ok=True)
    summe = 0
    for ordner, b in baende.items():
        n = 0
        with open(ZIEL / f"{ordner}.jsonl", "w", encoding="utf-8") as f:
            for l in open(basis.OUT / "gedichte" / f"{ordner}.jsonl", encoding="utf-8"):
                pm = json.loads(l)
                if pm.get("uebersetzung"):
                    continue
                seite = r.get("seiten", {}).get(ordner, {}).get(str(pm["page"]))
                verfasser = (seite or {}).get("verfasser") or pm.get("verfasser") or b["autor_varianten"].split("|")[0]
                rechte = ({k: v for k, v in seite.items() if k != "verfasser"} if seite
                          else pm.get("rechte") or r["baende"].get(ordner))
                text = "\n".join(pm["lines"]).strip()
                k = f"{ordner}#{pm['nr']}"
                seiten = sorted(set(pm.get("lpages") or [pm["page"]]))
                f.write(json.dumps({
                    "band": f"{b['titel']} ({b['jahr']})", "nr": pm["nr"],
                    "seite": seiten[0] if len(seiten) == 1 else f"{seiten[0]}–{seiten[-1]}",
                    "titel": pm.get("title"), "verfasser": verfasser,
                    **({"verfasser_wie_gedruckt": pm["verfasser_wie_gedruckt"]} if pm.get("verfasser_wie_gedruckt") else {}),
                    "rechte": rechte,
                    "nachdruck_von": erst.get(k) if erst.get(k) not in (None, k) else None,
                    **({"ergaenzt": pm["ergaenzt"]} if pm.get("ergaenzt") else {}),
                    "text": text, "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                }, ensure_ascii=False) + "\n")
                n += 1
        print(f"{ordner}: {n}")
        summe += n
    for q in [basis.OUT / "sadriddin-ayni__namunai-adabiyoti-tojik" / "dichter_todesjahre.tsv"]:
        if q.exists():
            shutil.copy(q, ZIEL / "namuna_dichter_todesjahre.tsv")
    print("Summe", summe)


if __name__ == "__main__":
    main()
