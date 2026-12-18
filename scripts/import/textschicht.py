#!/usr/bin/python3
"""Textschicht eines digital gesetzten PDFs statt Texterkennung: schreibt je Seite pNNNN.tsv
(Format wie tesseract, Wortebene 5, conf 96) und pNNNN.txt in <ordner>/ocr/.
Die bisherigen OCR-Dateien werden vorher nach <ordner>/ocr_tesseract/ verschoben.
Aufruf (mit WAZAN_OCR_BASIS wie die übrige Kette):  textschicht.py ORDNER [--tj8] [--cp1252] [--doppelseite] [--klein-weg] [--versnummern] [--spalten] [--trotz-bild]

--klein-weg: Zeilen in kleinerer Schrift als der Grundtext (Höhe unter 80 % des Seitenmedians) sind Fußnoten oder
Anmerkungen der Herausgeber und entfallen, z. B. im Куллиёт Лоҳутӣ 2010.

--versnummern: Am Rand gezählte Verse („5. Ман зи …“, „10.Тешаи …“) verlieren ihre Zahl, statt als Fußnote zu gelten;
hochgestellte Fußnotenzeichen am Wortende („Наврӯзия1“) entfallen.

--spalten: Seiten, deren Verse in zwei Spalten stehen (Masnavī im Куллиёт Лоиқ 2008), werden erkannt (mindestens vier
Zeilen links und rechts der Mitte, höchstens zwei Zeilen darüber hinweg) und als eine Spalte geschrieben: erst die
linke, dann die rechte, deren Zeilen eine Zeilenhöhe unter der letzten linken Zeile weitergehen. Einspaltige Seiten
bleiben, wie sie sind.

--trotz-bild: Textschicht auch dann lesen, wenn die Seiten Scanbilder sind (nur nach Prüfung am Bild).

--doppelseite: je PDF-Seite stehen zwei Buchseiten nebeneinander (A4 quer aus zwei A5); jede Hälfte
wird eine eigene Seite pNNNN, links zuerst.

--tj8: Der Band ist in einer alten 8-Bit-Schrift gesetzt, deren Glyphen für ҳ қ ҷ ӣ ғ ӯ auf
њ ќ љ ї ѓ ў liegen (in manchen Schriften auch ё auf ѐ, z. B. „Times New Roman Tj“ im Куллиёт Лоҳутӣ 2010). Die Zuordnung gilt dann für den ganzen Band und wird vorher an Seitenbildern
geprüft (data/typografie_regeln.md, Bandkodierung); einzelne Zeichen im OCR-Text sind dagegen
fast immer Erkennungsfehler und werden nicht so ersetzt.

--cp1252: Die Textschicht ist kyrillischer Text in einer alten Schrift, deren Bytes als Westeuropäisch
(cp1252) gelesen wurden („Õóäðî“ statt „Худро“). Nur Wörter mit solchen Zeichen werden zurückgesetzt
(cp1252 → cp1251); die Schrift legt dabei ҳ auf і, қ auf ы, ҷ auf ж, ӣ auf ц, Ҳ auf Ь und Щ und ӯ auf „=“.
Am Seitenbild geprüft für Сардор Раҳдор, Толиби дидор (2009); dort mischen sich solche Seiten mit Seiten
in Unicode.

--zuordnung ALT=NEU: eine andere alte Schrift, Zeichen für Zeichen (ALT und NEU gleich lang), ebenfalls
erst nach der Prüfung am Seitenbild; z. B. Лоиқ, Куллиёти ашъор (2001):
--zuordnung іІїЇѕЅќЌћЋўЎњљЉҐ=ҳҲҷҶқҚӣӢғҒӯӮӣғҒҚ"""
import html, re, shutil, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import basis

DPI = 300 / 72
ordner = sys.argv[1]
TJ8 = str.maketrans("њќљїѓўѐЊЌЉЇЃЎЀ", "ҳқҷӣғӯёҲҚҶӢҒӮЁ") if "--tj8" in sys.argv else {}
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
# Regel: Die Textschicht taugt nur bei gesetztem Text. Liegt auf den Seiten ein seitenfuellendes Bild (Scan mit
# unsichtbarer OCR, z. B. ABBYY-MRC; bei kitobkhon oft russisch erkannt), bricht das Skript ab: dann Tesseract.
_bilder = subprocess.run(["pdfimages", "-list", str(pdf)], capture_output=True, text=True).stdout.splitlines()[2:]
_seiten = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout).group(1))
_gross = {int(z.split()[0]) for z in _bilder if len(z.split()) > 4 and int(z.split()[3]) * int(z.split()[4]) > 1_000_000}
if len(_gross) > 0.3 * _seiten and "--trotz-bild" not in sys.argv:
    sys.exit(f"{ordner}: {len(_gross)} von {_seiten} Seiten sind Scanbilder; die Textschicht ist eine fremde OCR. "
             "Mit Tesseract erkennen (oder --trotz-bild, wenn am Bild geprüft).")
x = subprocess.run(["pdftotext", "-bbox-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
x = x.translate(TJ8)
if "--cp1252" in sys.argv:
    _L1 = set(chr(c) for c in range(0xC0, 0x100)) | set("³²¸¨")
    _FONT = str.maketrans({"ы": "қ", "Ы": "Қ", "і": "ҳ", "І": "Ҳ", "ж": "ҷ", "Ж": "Ҷ", "ц": "ӣ", "Ц": "Ӣ", "Щ": "Ҳ", "Ь": "Ҳ"})

    def _cp1252(w):
        if not any(ch in _L1 for ch in w):
            return w
        w = "".join(ch.encode("cp1252").decode("cp1251").translate(_FONT) if ch in _L1 else ch for ch in w)
        return w.replace("=", "ӯ")

    x = re.sub(r"(<word [^>]*>)(.*?)(</word>)", lambda m: m[1] + _cp1252(m[2]) + m[3], x)
KOPF = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
KLEIN = "--klein-weg" in sys.argv
VERSNR = "--versnummern" in sys.argv
HAELFTEN = [(0, 0.5), (0.5, 99)] if "--doppelseite" in sys.argv else [(0, 99)]
pn = 0
for seite in re.findall(r"<page .*?</page>", x, re.S):
    breite = float(re.search(r'width="([\d.]+)"', seite).group(1))
    for von, bis in HAELFTEN:
        pn += 1
        rows, txt = [KOPF], []
        hoehen = sorted(float(y1) - float(y0) for y0, y1 in re.findall(r'<line xMin="[\d.]+" yMin="([\d.]+)" xMax="[\d.]+" yMax="([\d.]+)"', seite))
        grund = hoehen[len(hoehen) // 2] if hoehen else 0
        verschub = {}
        if "--spalten" in sys.argv:
            zl = [[(float(a), float(b), float(c)) for a, b, c in
                   re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)"', z)]
                  for z in re.findall(r"<line .*?</line>", seite, re.S)]
            zl = [z for z in zl if z]
            mitte = breite / 2
            links = [z for z in zl if max(w[2] for w in z) < mitte]
            rechts = [z for z in zl if min(w[0] for w in z) > mitte * 0.98]
            quer = len(zl) - len(links) - len(rechts)
            if len(links) >= 4 and len(rechts) >= 4 and quer <= 2:
                lt = sorted(z[0][1] for z in links)
                schritt = sorted(b - a for a, b in zip(lt, lt[1:]))[len(lt) // 2 - 1] if len(lt) > 2 else 12
                ab = max(lt) + schritt - min(z[0][1] for z in rechts)
                verschub = {round(z[0][0], 1): ab for z in rechts}   # Zeile der rechten Spalte -> Versatz nach unten
        zeilen_aus = []                           # (oben, block, zeile, wörter) bei Spaltenseiten erst sammeln
        for bn, block in enumerate(re.findall(r"<block .*?</block>", seite, re.S), 1):
            fussnote = False
            for ln, line in enumerate(re.findall(r"<line .*?</line>", block, re.S), 1):
                ws = re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', line)
                if KLEIN and grund:
                    lh = re.search(r'yMin="([\d.]+)" xMax="[\d.]+" yMax="([\d.]+)"', line)
                    if lh and float(lh.group(2)) - float(lh.group(1)) < 0.8 * grund:
                        continue                  # kleinere Schrift: Fussnote/Anmerkung
                if VERSNR and ws:
                    m = re.fullmatch(r"\d{1,3}\.(.*)", html.unescape(ws[0][4]))
                    if m:
                        ws = ([(ws[0][0], ws[0][1], ws[0][2], ws[0][3], m.group(1))] if m.group(1) else []) + ws[1:]
                    ws = [(a, b, c, e, re.sub(r"(?<=[^\W\d_])\d{1,2}$", "", w)) for a, b, c, e, w in ws]
                    if not ws:
                        continue
                if ws and not von * breite <= float(ws[0][0]) < bis * breite:
                    continue                      # die Zeile gehört zur anderen Buchseite (nach ihrem ersten Wort)
                erstes = html.unescape(ws[0][4]) if ws else ""
                if re.fullmatch(r"_{3,}", erstes) or (not VERSNR and re.fullmatch(r"\d{1,2}\.", erstes) and len(ws) > 1):
                    fussnote = True               # Fussnote (Strich oder "1. ...") bis zum Ende des Blocks
                if fussnote:
                    continue
                woerter = [w for w in ws if re.search(r"[^\W\d_]", html.unescape(w[4]))]
                if woerter:                       # hochgestellte Fussnotenziffern im Vers ("Гардуна 2 мегардад")
                    ws = [w for w in ws if not re.fullmatch(r"\d{1,2}", html.unescape(w[4]))]
                dy = verschub.get(round(float(ws[0][0]), 1), 0) if ws and verschub else 0
                if verschub and ws:
                    zeilen_aus.append((float(ws[0][1]) + dy, float(ws[0][0]), bn, ln, ws, dy))
                    continue
                for wn, (x0, y0, x1, y1, w) in enumerate(ws, 1):
                    l, t = round((float(x0) - von * breite) * DPI), round(float(y0) * DPI)
                    rows.append(f"5\t{pn}\t{bn}\t1\t{ln}\t{wn}\t{l}\t{t}\t{round(float(x1) * DPI) - round(float(x0) * DPI)}\t"
                                f"{round(float(y1) * DPI) - t}\t96\t{html.unescape(w)}\n")
                if ws:
                    txt.append(" ".join(html.unescape(w[4]) for w in ws))
        for _, _, bn, ln, ws, dy in sorted(zeilen_aus):
            for wn, (x0, y0, x1, y1, w) in enumerate(ws, 1):
                l, t = round((float(x0) - von * breite - (breite / 2 if dy else 0)) * DPI), round((float(y0) + dy) * DPI)
                rows.append(f"5\t{pn}\t{bn}\t1\t{ln}\t{wn}\t{l}\t{t}\t{round(float(x1) * DPI) - round(float(x0) * DPI)}\t"
                            f"{round((float(y1) + dy) * DPI) - t}\t96\t{html.unescape(w)}\n")
            txt.append(" ".join(html.unescape(w[4]) for w in ws))
        (ocr / f"p{pn:04d}.tsv").write_text("".join(rows), encoding="utf-8")
        (ocr / f"p{pn:04d}.txt").write_text("\n".join(txt) + "\n", encoding="utf-8")
print(ordner, pn, "Seiten aus der Textschicht")
