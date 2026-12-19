"""Auflösung der Scans je Band (nur Bände mit Texterkennung), aus den Bildern der PDFs: Median der mittleren Seiten.
Aufruf: scanguete.py. Für Bände, deren PDF nicht im Bandordner liegt, steht der Weg in data/ocr_farzona/pdf.tsv (Ordner<TAB>PDF).
Schreibt data/import/scanguete.tsv: band, dpi, quelle (Name der PDF-Datei)."""
import csv
import statistics
import subprocess
import sys
import unicodedata
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import verzeichnis_abgleich as A  # noqa: E402


def dpi(pdf):
    n = next(int(z.split()[1]) for z in subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout.splitlines() if z.startswith("Pages"))
    s = max(1, n // 2 - 5)
    z = subprocess.run(["pdfimages", "-list", "-f", str(s), "-l", str(min(n, s + 10)), pdf], capture_output=True, text=True).stdout.splitlines()[2:]
    seite = {}
    for f in (x.split() for x in z):
        seite[f[0]] = max(seite.get(f[0], (0, 0)), (int(f[3]) * int(f[4]), int(f[12])))
    return round(statistics.median(d for _, d in seite.values())) if seite else ""


def main():
    q = W / "data/ocr_farzona/pdf.tsv"
    andere = {unicodedata.normalize("NFC", a): b for a, b in (z.rstrip("\n").split("\t") for z in open(q, encoding="utf-8"))} if q.exists() else {}
    with open(W / "data/import/wortpruefung.tsv", encoding="utf-8") as f:
        baende = [r["band"] for r in csv.DictReader(f, delimiter="\t") if r["textquelle"] == "Texterkennung"]
    with open(W / "data/import/scanguete.tsv", "w", encoding="utf-8", newline="") as f:
        s = csv.writer(f, delimiter="\t", lineterminator="\n")
        s.writerow(["band", "dpi", "quelle"])
        for b in sorted(baende):
            d = next((A.W / "data" / x / b for x in A.BASEN if (A.W / "data" / x / b).is_dir()), None)
            pdf = str((next(iter(d.rglob("*.pdf")), None) if d else None) or andere.get(unicodedata.normalize("NFC", b), ""))
            s.writerow([b, dpi(pdf) if pdf else "", unicodedata.normalize("NFC", Path(pdf).name)])


if __name__ == "__main__":
    main()
