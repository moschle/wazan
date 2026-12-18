#!/usr/bin/python3
"""Textschicht eines digital gesetzten PDFs statt Texterkennung: schreibt je Seite pNNNN.tsv
(Format wie tesseract, Wortebene 5, conf 96) und pNNNN.txt in <ordner>/ocr/.
Die bisherigen OCR-Dateien werden vorher nach <ordner>/ocr_tesseract/ verschoben.
Aufruf (mit WAZAN_OCR_BASIS wie die übrige Kette):  textschicht.py ORDNER [--tj8] [--doppelseite]

--doppelseite: je PDF-Seite stehen zwei Buchseiten nebeneinander (A4 quer aus zwei A5); jede Hälfte
wird eine eigene Seite pNNNN, links zuerst.

--tj8: Der Band ist in einer alten 8-Bit-Schrift gesetzt, deren Glyphen für ҳ қ ҷ ӣ ғ ӯ auf
њ ќ љ ї ѓ ў liegen. Die Zuordnung gilt dann für den ganzen Band und wird vorher an Seitenbildern
geprüft (data/typografie_regeln.md, Bandkodierung); einzelne Zeichen im OCR-Text sind dagegen
fast immer Erkennungsfehler und werden nicht so ersetzt.

--zuordnung ALT=NEU: eine andere alte Schrift, Zeichen für Zeichen (ALT und NEU gleich lang), ebenfalls
erst nach der Prüfung am Seitenbild; z. B. Лоиқ, Куллиёти ашъор (2001):
--zuordnung іІїЇѕЅќЌћЋўЎњљЉҐ=ҳҲҷҶқҚӣӢғҒӯӮӣғҒҚ"""
import html, re, shutil, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import basis

DPI = 300 / 72
ordner = sys.argv[1]
TJ8 = str.maketrans("њќљїѓўЊЌЉЇЃЎ", "ҳқҷӣғӯҲҚҶӢҒӮ") if "--tj8" in sys.argv else {}
for _a in sys.argv:
    if _a.startswith("--zuordnung"):
        _alt, _neu = sys.argv[sys.argv.index(_a) + 1].split("=") if _a == "--zuordnung" else _a.split(" ", 1)[1].split("=")
        assert len(_alt) == len(_neu), "--zuordnung: ALT und NEU müssen gleich lang sein"
        TJ8 = str.maketrans(_alt, _neu)
d = basis.OUT / ordner
pdf = next(d.glob("*.pdf"))
ocr = d / "ocr"
if ocr.exists() and not (d / "ocr_tesseract").exists():
    shutil.move(str(ocr), str(d / "ocr_tesseract"))
ocr.mkdir(exist_ok=True)
x = subprocess.run(["pdftotext", "-bbox-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
x = x.translate(TJ8)
KOPF = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
HAELFTEN = [(0, 0.5), (0.5, 99)] if "--doppelseite" in sys.argv else [(0, 99)]
pn = 0
for seite in re.findall(r"<page .*?</page>", x, re.S):
    breite = float(re.search(r'width="([\d.]+)"', seite).group(1))
    for von, bis in HAELFTEN:
        pn += 1
        rows, txt = [KOPF], []
        for bn, block in enumerate(re.findall(r"<block .*?</block>", seite, re.S), 1):
            fussnote = False
            for ln, line in enumerate(re.findall(r"<line .*?</line>", block, re.S), 1):
                ws = re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', line)
                if ws and not von * breite <= float(ws[0][0]) < bis * breite:
                    continue                      # die Zeile gehört zur anderen Buchseite (nach ihrem ersten Wort)
                erstes = html.unescape(ws[0][4]) if ws else ""
                if re.fullmatch(r"_{3,}", erstes) or (re.fullmatch(r"\d{1,2}\.", erstes) and len(ws) > 1):
                    fussnote = True               # Fussnote (Strich oder "1. ...") bis zum Ende des Blocks
                if fussnote:
                    continue
                woerter = [w for w in ws if re.search(r"[^\W\d_]", html.unescape(w[4]))]
                if woerter:                       # hochgestellte Fussnotenziffern im Vers ("Гардуна 2 мегардад")
                    ws = [w for w in ws if not re.fullmatch(r"\d{1,2}", html.unescape(w[4]))]
                for wn, (x0, y0, x1, y1, w) in enumerate(ws, 1):
                    l, t = round((float(x0) - von * breite) * DPI), round(float(y0) * DPI)
                    rows.append(f"5\t{pn}\t{bn}\t1\t{ln}\t{wn}\t{l}\t{t}\t{round(float(x1) * DPI) - round(float(x0) * DPI)}\t"
                                f"{round(float(y1) * DPI) - t}\t96\t{html.unescape(w)}\n")
                if ws:
                    txt.append(" ".join(html.unescape(w[4]) for w in ws))
        (ocr / f"p{pn:04d}.tsv").write_text("".join(rows), encoding="utf-8")
        (ocr / f"p{pn:04d}.txt").write_text("\n".join(txt) + "\n", encoding="utf-8")
print(ordner, pn, "Seiten aus der Textschicht")
