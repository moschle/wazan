"""Zieht ein Inhaltsverzeichnis aus den OCR-Seiten eines Bandes in eine TOC-Datei (seite|titel).

Aufruf: inhaltsverzeichnis_ocr.py ORDNER VON BIS AUSGABE   (AUSGABE relativ zur OCR-Basis, z. B. toc/ordner.txt)
Punktfuehrer und Leitergruetze werden abgeschnitten; Kopfzeilen (Mundariҷa, Қисми ...) entfallen.
Das Ergebnis ist ein Rohentwurf fuer den Abgleich am Seitenbild und wird von Hand gegen das Bild geprueft.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from basis import OUT, seiten  # noqa: E402

KOPF = re.compile(r"^(МУНДАРИ|ФЕҲРИСТ|ҚИСМИ|ФАРЗОНА)", re.I)


def main():
    ordner, von, bis = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    if not re.fullmatch(r"[\w.\-]+", ordner):
        sys.exit("ORDNER ist ein Bandordner ohne Pfadangabe")
    aus = (OUT / sys.argv[4]).resolve()       # Ausgabe nur innerhalb der OCR-Basis
    if not aus.is_relative_to(OUT.resolve()):
        sys.exit(f"AUSGABE muss unter {OUT} liegen")
    zeilen = []
    for p in range(von, bis + 1):
        for t in (seiten(ordner) / f"p{p:04d}.txt").read_text(encoding="utf-8").split("\n"):
            t = t.strip()
            if not t or KOPF.match(t):
                continue
            m = re.match(r"^(.*?)(\.{3,}|…).*?(\d{1,3})?\W*$", t)
            titel, seite = (m.group(1), m.group(3) or "-") if m else (t, "-")
            titel = re.sub(r"^[^\wА-Яа-яӢӣӮӯҲҳҚқҒғҶҷ«]+", "", titel).strip(" .,")
            if len(re.findall(r"[А-Яа-яӢӣӮӯҲҳҚқҒғҶҷ]", titel)) < 4:
                continue
            if not m and len(re.findall(r"[ъз]", titel)) > 6:
                continue                      # reine Leiterzeile
            if max((len(w) for w in titel.split()), default=0) > 18 or len(titel.split()) < 2 and not m:
                continue                      # Ornament- oder Leiterrauschen
            zeilen.append(f"{seite}|{titel}")
    aus.parent.mkdir(parents=True, exist_ok=True)
    aus.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    print(len(zeilen), "Eintraege")


if __name__ == "__main__":
    main()
