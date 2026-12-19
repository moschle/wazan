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
import csv
import hashlib
import json
import os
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


def pdf_des_bandes(ordner, angabe):
    """--pdf, sonst das einzige PDF im Bandordner, sonst über WAZAN_PDF_QUELLE und die Bandliste."""
    if angabe:
        pdfs = [Path(angabe)]
    else:
        pdfs = sorted((basis.OUT / ordner).glob("*.pdf"))
        if not pdfs and os.environ.get("WAZAN_PDF_QUELLE"):
            for liste in (basis.eingabe("baende.csv"), basis.OUT / "baende_ocr.csv"):
                if liste.exists():
                    with open(liste, encoding="utf-8", newline="") as f:
                        pdfs += [basis.pdf_quelle() / r["datei"] for r in csv.DictReader(f)
                                 if r.get("ordner") == ordner and r.get("datei")]
            pdfs = sorted(set(pdfs))
    if len(pdfs) != 1 or not pdfs[0].exists():
        raise SystemExit("PDF des Bandes nicht gefunden oder nicht eindeutig (Bandordner, WAZAN_PDF_QUELLE "
                         "mit Bandliste): --pdf DATEI angeben")
    return pdfs[0].resolve()


def seitenzahl(pdf):
    aus = subprocess.run(["pdfinfo", str(pdf)], check=True, capture_output=True, text=True).stdout
    return int(next(z.split()[1] for z in aus.splitlines() if z.startswith("Pages:")))


def stand(zeilen):
    """Kennung der Texterkennung einer Seite: eine Antwort gilt nur für die Zeilen, zu denen sie gegeben wurde."""
    return hashlib.sha256(json.dumps([z["text"] for z in zeilen], ensure_ascii=False).encode()).hexdigest()[:12]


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
    von, bis = 1, vorhanden[-1]
    if a.seiten:
        von, bis = (int(x) for x in a.seiten.split("-"))
    pdf = None
    if not a.nur_abgleich:
        pdf = pdf_des_bandes(a.ordner, a.pdf)
        n = seitenzahl(pdf)
        if vorhanden[-1] > n:
            raise SystemExit(f"Die Texterkennung zählt bis Seite {vorhanden[-1]}, das PDF hat {n} Seiten "
                             "(Doppelseiten geteilt?). Seitenbild und Zeilen passen dann nicht zusammen; "
                             "solche Bände kann die Vorarbeit nicht lesen.")
        if not a.seiten:
            bis = n
    luecken = {"ohne_texterkennung": [p for p in range(von, bis + 1) if p not in vorhanden], "ohne_antwort": []}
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
        gueltig = ki.pruefart("seite_ordnen", modell)
        print(f"{a.ordner}: {len(vorhanden)} Seiten, Modell {modell}", flush=True)
        beginn, vor = time.time(), None
        with open(datei, "a", encoding="utf-8") as f:
            for p in vorhanden:
                zeilen = ki.zeilen_aus_tsv(ocr / f"p{p:04d}.tsv")
                # eine frühere Antwort gilt nur bei gleicher Texterkennung, gleichem Prompt und Modell
                if p in fertig and fertig[p].get("zeilen_stand") == stand(zeilen) and (
                        fertig[p]["pruefart"].startswith("Skript") or fertig[p]["pruefart"] == gueltig):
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
                        d = ki.seite_ordnen(seitenbild(pdf, p, tmp), zeilen, vor)
                d = {"seite": p, "sek": round(time.time() - t0, 1), "zeilen_stand": stand(zeilen), **d}
                fertig[p] = d
                f.write(json.dumps(d, ensure_ascii=False) + "\n")
                f.flush()
                vor = {"seitenart": d["seitenart"], "zeilen": zeilen}
                print(f"  S. {p}: {d['seitenart']}, {len(d['anfaenge'])} Anfang/Anfänge, {d['sek']} s", flush=True)
        print(f"Modelllauf: {round(time.time() - beginn)} s")

    seiten = []
    for p in vorhanden:
        zeilen = ki.zeilen_aus_tsv(ocr / f"p{p:04d}.tsv")
        if p in fertig and fertig[p].get("zeilen_stand") == stand(zeilen):
            seiten.append({**fertig[p], "zeilen": zeilen})
        else:
            luecken["ohne_antwort"].append(p)
    befund = sv.abgleich(seiten)
    befund["luecken"] = luecken
    (ziel / "befund.json").write_text(json.dumps(befund, ensure_ascii=False, indent=1), encoding="utf-8")
    liste = basis.OUT / "pruefung" / f"{a.ordner}_ki.md"
    liste.parent.mkdir(exist_ok=True)
    liste.write_text(sv.pruefliste(a.ordner, befund, seiten, luecken), encoding="utf-8")
    print(json.dumps(befund["zaehlung"], ensure_ascii=False, indent=1))
    for k, seitenliste in luecken.items():
        if seitenliste:
            print(f"ACHTUNG {k}: {len(seitenliste)} Seite(n) nicht untersucht, siehe Prüfliste")
    print(f"Prüfliste: {liste}")


if __name__ == "__main__":
    main()
