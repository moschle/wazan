"""OCR fuer Baende mit Zierrahmen: Rahmen je Seite messen, Innenflaeche ausschneiden, tesseract tgk psm 4.
Aufruf: ocr_rahmen.py PDF AUSGABEORDNER [SEITE ...]"""
import os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
ENV = dict(os.environ, PATH="/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", ""), OMP_THREAD_LIMIT="1")
PDF, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()

def runs(a):
    out, s = [], None
    for i, v in enumerate(a):
        if v and s is None: s = i
        if not v and s is not None: out.append((s, i - 1)); s = None
    if s is not None: out.append((s, len(a) - 1))
    return out

def innen(im):
    """Innenflaeche des Zierrahmens. Rahmenstreifen = zusammenhaengender Bereich am Rand mit Schwaerzung
    ueber 15 % je Spalte und einer Spitze ueber 30 % (Text erreicht das nicht); ohne Rahmen (beschnittener
    Scan) bleibt die Seite in der Breite ganz."""
    w, h = im.size; px = im.load()
    dc = [sum(px[x, y] < 100 for y in range(0, h, 3)) / (h / 3) for x in range(w)]
    dr = [sum(px[x, y] < 100 for x in range(0, w, 3)) / (w / 3) for y in range(h)]
    def rahmen(d, idx):
        for a, b in runs([v > 0.15 for v in d]):
            if a in idx or b in idx:
                if max(d[a:b + 1]) > 0.30:
                    yield a, b
    n = len(dc)
    links = [b for a, b in rahmen(dc, range(0, int(w * 0.2)))]
    rechts = [a for a, b in rahmen(dc, range(int(w * 0.8), w))]
    oben = [b for a, b in rahmen(dr, range(0, int(h * 0.15)))]
    unten = [a for a, b in rahmen(dr, range(int(h * 0.85), h))]
    l = max(links) + 8 if links else 10
    r = min(rechts) - 8 if rechts else w - 10
    t = max(oben) + 8 if oben else int(h * 0.07)
    u = min(unten) - 8 if unten else int(h * 0.95)
    if r - l < w * 0.5: l, r = 10, w - 10       # Bild ueber die ganze Seite: kein Rahmen
    if u - t < h * 0.5: t, u = int(h * 0.07), int(h * 0.95)
    return l, t, r, u

def ocr(p):
    tmp = Path(tempfile.mkdtemp(dir=OUT))
    try:
        subprocess.run(["pdftoppm", "-f", str(p), "-l", str(p), "-r", "300", "-gray", "-png", str(PDF), "pg"],
                       cwd=tmp, env=ENV, check=True, capture_output=True)
        png = next(tmp.glob("pg*.png")); im = Image.open(png).convert("L")
        box = innen(im); im.crop(box).save(tmp / "c.png")
        subprocess.run(["tesseract", "c.png", str(OUT / f"p{p:04d}"), "-l", "tgk", "--psm", "4", "txt", "tsv"],
                       env=ENV, capture_output=True, cwd=tmp)
        return p, box
    finally:
        for f in tmp.glob("*"): f.unlink()
        tmp.rmdir()

OUT.mkdir(parents=True, exist_ok=True)
import re
n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", str(PDF)], capture_output=True, text=True, env=ENV).stdout).group(1))
seiten = [int(x) for x in sys.argv[3:]] or list(range(1, n + 1))
with ThreadPoolExecutor(6) as ex:
    for p, box in ex.map(ocr, seiten):
        print(p, box, flush=True)
