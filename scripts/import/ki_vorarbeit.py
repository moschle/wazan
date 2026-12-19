#!/usr/bin/env python3
"""Vorarbeit an einem gescannten Band mit der lokalen KI (optional, siehe scripts/ki/README.md).

    WAZAN_OCR_BASIS=data/<sammlung> python3 scripts/import/ki_vorarbeit.py ORDNER [--seiten 1-40] [--pdf DATEI]

Voraussetzung: Texterkennung ist gelaufen (<ordner>/ocr/pNNNN.tsv) und der Modellserver antwortet
(python3 scripts/ki/bonsai.py starten). Je Seite geht das Seitenbild mit den nummerierten Zeilen
der Texterkennung an das Modell; es nennt Seitenart, Gedichtanfänge und Verzeichniseinträge nur
als Zeilennummern. Seiten ohne Text und Verzeichnisseiten, deren Zeilen Titel und Seitenzahl
zusammen tragen, gehen nicht ans Modell. Danach prüfen Skripte jede Angabe
(Satz, Kolumnentitel, Inhaltsverzeichnis).

Ergebnis in der Basis (nicht im Repository):
    ki/<ordner>/seiten.jsonl   Antwort je Seite mit Prüfart; ein abgebrochener Lauf setzt hier fort
    ki/<ordner>/befund.json    Abgleich mit dem Inhaltsverzeichnis
    pruefung/<ordner>_ki.md    was ein Mensch am Seitenbild noch prüfen muss
Ins Korpus kommt dadurch nichts; `--nur-abgleich` rechnet den Abgleich ohne Modell neu.
"""
import argparse
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "src"))
import basis  # noqa: E402
from wazan import ki, scanvorarbeit as sv  # noqa: E402

DPI = 110     # genügt für die Anordnung der Seite; den Wortlaut liest das Modell nicht


def seitenbild(pdf, seite, ordner):
    subprocess.run(["pdftoppm", "-f", str(seite), "-l", str(seite), "-r", str(DPI), "-gray", "-png", str(pdf), "s"],
                   check=True, capture_output=True, cwd=ordner)
    return next(Path(ordner).glob("s*.png"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("ordner")
    ap.add_argument("--seiten", help="PDF-Seiten VON-BIS, sonst alle erkannten Seiten")
    ap.add_argument("--pdf", help="PDF des Bandes, sonst das einzige PDF im Bandordner")
    ap.add_argument("--nur-abgleich", action="store_true", help="kein Modell, nur Abgleich und Prüfliste neu")
    a = ap.parse_args()
    ocr = basis.seiten(a.ordner)
    vorhanden = sorted(int(p.stem[1:]) for p in ocr.glob("p[0-9]*.tsv"))
    if not vorhanden:
        raise SystemExit(f"keine erkannten Seiten in {ocr}")
    if a.seiten:
        von, bis = (int(x) for x in a.seiten.split("-"))
        vorhanden = [p for p in vorhanden if von <= p <= bis]
    ziel = basis.OUT / "ki" / a.ordner
    ziel.mkdir(parents=True, exist_ok=True)
    datei = ziel / "seiten.jsonl"
    fertig = {}
    if datei.exists():
        for zeile in datei.read_text(encoding="utf-8").splitlines():
            d = json.loads(zeile)
            fertig[d["seite"]] = d

    if not a.nur_abgleich:
        modell = ki.erreichbar()
        if not modell:
            raise SystemExit(f"kein Modellserver unter {ki.adresse()}: python3 scripts/ki/bonsai.py starten")
        pdfs = [Path(a.pdf)] if a.pdf else sorted((basis.OUT / a.ordner).glob("*.pdf"))
        if len(pdfs) != 1 or not pdfs[0].exists():
            raise SystemExit("PDF des Bandes nicht eindeutig: --pdf DATEI angeben")
        print(f"{a.ordner}: {len(vorhanden)} Seiten, Modell {modell}", flush=True)
        beginn, vor = time.time(), None
        with open(datei, "a", encoding="utf-8") as f:
            for p in vorhanden:
                zeilen = ki.zeilen_aus_tsv(ocr / f"p{p:04d}.tsv")
                if p in fertig:
                    vor = {"seitenart": fertig[p].get("seitenart"), "zeilen": zeilen}
                    continue
                t0 = time.time()
                art = sv.ohne_modell(zeilen)
                if art:
                    d = {"seitenart": art, "anfaenge": [], "setzt_fort": False, "verzeichnis": [],
                         "pruefart": "Skript (Seite ohne Text)" if art == "bild_oder_leer"
                         else "Skript (Zeilen mit Titel und Seitenzahl)"}
                else:
                    with tempfile.TemporaryDirectory() as tmp:
                        d = ki.seite_ordnen(seitenbild(pdfs[0].resolve(), p, tmp), zeilen, vor)
                d = {"seite": p, "sek": round(time.time() - t0, 1), **d}
                fertig[p] = d
                f.write(json.dumps(d, ensure_ascii=False) + "\n")
                f.flush()
                vor = {"seitenart": d["seitenart"], "zeilen": zeilen}
                print(f"  S. {p}: {d['seitenart']}, {len(d['anfaenge'])} Anfang/Anfänge, {d['sek']} s", flush=True)
        print(f"Modelllauf: {round(time.time() - beginn)} s")

    seiten = [{**fertig[p], "zeilen": ki.zeilen_aus_tsv(ocr / f"p{p:04d}.tsv")} for p in vorhanden if p in fertig]
    befund = sv.abgleich(seiten)
    (ziel / "befund.json").write_text(json.dumps(befund, ensure_ascii=False, indent=1), encoding="utf-8")
    liste = basis.OUT / "pruefung" / f"{a.ordner}_ki.md"
    liste.parent.mkdir(exist_ok=True)
    liste.write_text(sv.pruefliste(a.ordner, befund, seiten), encoding="utf-8")
    print(json.dumps(befund["zaehlung"], ensure_ascii=False, indent=1))
    print(f"Prüfliste: {liste}")


if __name__ == "__main__":
    main()
