#!/usr/bin/env python3
"""Zweiter OCR-Lauf fuer Scans mit getrennter Text- und Farbschicht (MRC-PDF, z. B. kitobkhon „Офтобборон“):
der graue Hintergrund laesst Tesseract Schmutz und Durchschlag als Zeichen lesen. Die Seite wird mit 400 dpi
gerendert, mit fester Schwelle schwarz-weiss gemacht und neu erkannt.

Aufruf: ocr_schwelle.py ORDNER [VON BIS]   (WAZAN_OCR_BASIS wie bei den anderen Schritten)
Die neue Erkennung ersetzt pNNNN.txt/.tsv nur, wenn ihre mittlere Konfidenz hoeher ist; die alte Fassung
bleibt in <ordner>/ocr_vor_schwelle/."""
import csv, os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

import basis  # noqa: E402

DPI, SCHWELLE, WORKERS = 400, 150, 6
ENV = dict(os.environ, PATH="/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", ""), OMP_THREAD_LIMIT="1")


def konfidenz(tsv):
    werte = []
    with open(tsv, encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            try:
                c = float(row["conf"])
            except (KeyError, ValueError, TypeError):
                continue
            if c >= 0 and (row.get("text") or "").strip():
                werte.append(c)
    return sum(werte) / len(werte) if werte else 0.0


def seite(job):
    pdf, ocr, alt, p = job
    tmp = Path(tempfile.mkdtemp())
    try:
        subprocess.run(["pdftoppm", "-f", str(p), "-l", str(p), "-r", str(DPI), "-gray", "-png", str(pdf), "pg"],
                       check=True, env=ENV, capture_output=True, cwd=tmp)
        img = next(tmp.glob("pg*.png"))
        Image.open(img).point(lambda v: 255 if v > SCHWELLE else 0).save(tmp / "sw.png")
        subprocess.run(["tesseract", "sw.png", "neu", "-l", "tgk", "--psm", "4", "txt", "tsv"],
                       env=ENV, capture_output=True, cwd=tmp)
        base = ocr / f"p{p:04d}"
        vorher = konfidenz(base.with_suffix(".tsv")) if base.with_suffix(".tsv").exists() else 0.0
        nachher = konfidenz(tmp / "neu.tsv")
        if nachher > vorher:
            for ext in (".txt", ".tsv"):
                if base.with_suffix(ext).exists() and not (alt / base.with_suffix(ext).name).exists():
                    shutil.copy2(base.with_suffix(ext), alt / base.with_suffix(ext).name)
                shutil.copy2(tmp / f"neu{ext}", base.with_suffix(ext))
        return p, round(vorher, 1), round(nachher, 1)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ordner = sys.argv[1]
    d = basis.OUT / ordner
    pdf = next(d.glob("*.pdf"))
    ocr, alt = d / "ocr", d / "ocr_vor_schwelle"
    alt.mkdir(exist_ok=True)
    n = len(list(ocr.glob("p*.txt")))
    von, bis = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (1, n)
    jobs = [(pdf, ocr, alt, p) for p in range(von, bis + 1)]
    besser = 0
    with ThreadPoolExecutor(WORKERS) as ex:
        for p, vorher, nachher in ex.map(seite, jobs):
            besser += nachher > vorher
    print(f"{ordner}: {len(jobs)} Seiten neu erkannt, {besser} besser (ersetzt)")


if __name__ == "__main__":
    main()
