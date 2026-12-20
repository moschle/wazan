"""Gemeinsame Basis der OCR-Import-Kette (ocr -> toc -> split -> dubletten -> import).

Ohne Angabe arbeitet die Kette wie bisher auf den Farzona-Baenden in data/ocr_farzona
(Bandliste und Impressum aus importieren.py). Eine andere Sammlung waehlt man mit der
Umgebungsvariablen WAZAN_OCR_BASIS, z. B.

    WAZAN_OCR_BASIS=data/dushanbe_neu_2026-12-17 python3 trennen.py mumin-kanoat__sharora

Erwartet wird dort eine baende.csv mit den Spalten
    ordner, seiten, autor, autor_varianten (mit | getrennt), titel, jahr, ort, verlag, auflage,
    sammelband (1/0), ghasel (1/0), zentrierte_titel (1/0), uebersetzung_ab (PDF-Seite, leer = keine)
Die OCR-Seiten (pNNNN.txt/.tsv) liegen in <ordner>/ocr/ oder direkt in <ordner>/.
Ausgaben (toc/, gedichte/, dubletten.json, datierung.json, pruefung/) liegen in der Basis (nicht im Repo).

Von Hand erarbeitete Eingaben liegen versioniert in data/import/<name der basis>/ und gehen vor gleichnamigen
Dateien in der Basis: baende.csv, korrekturen.json, toc_hand/<ordner>.txt, hand/<ordner>.json (Titel, Jahre,
Zeichen, gestrichene Zeilen). Zeilenkorrekturen mit Verstext liegen nur lokal in <basis>/hand_text/<ordner>.json.
korrekturen.json nennt Zeilen nur nach der Stelle: "zeile" (Zeile der OCR-Seite pNNNN.txt, ab 1) und "zeichen"
(Länge des Zeilenanfangs); korrekturen() setzt daraus den Zeilenanfang "z" wieder ein. Wo die OCR-Seite die Zeile
nicht wörtlich hat, steht der Wortlaut nur lokal in <basis>/korrekturen_text.json ("text").

Die PDFs nennt die Umgebungsvariable WAZAN_PDF_QUELLE (nur fuer die Texterkennung noetig).
"""
import csv
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
FARZONA_OUT = ROOT / "data/ocr_farzona"
_env = os.environ.get("WAZAN_OCR_BASIS")
OUT = (Path(_env) if Path(_env).is_absolute() else ROOT / _env).resolve() if _env else FARZONA_OUT
IST_FARZONA = OUT.resolve() == FARZONA_OUT.resolve()
EINGABE = ROOT / "data" / "import" / OUT.name      # versionierte Handarbeit zu dieser Basis


def eingabe(name):
    """Pfad einer Eingabedatei: versioniert (data/import/<basis>/) vor lokal (<basis>/)."""
    v = EINGABE / name
    return v if v.exists() else OUT / name


def pdf_quelle():
    q = os.environ.get("WAZAN_PDF_QUELLE")
    if not q:
        raise SystemExit("WAZAN_PDF_QUELLE nicht gesetzt: Ordner mit den PDFs der Baende")
    return Path(q).expanduser().resolve()


def hand(ordner):
    """Handpruefung eines Bandes: versionierter Teil plus lokale Zeilenkorrekturen mit Verstext. Die Reihenfolge
    vor der Aufteilung stellt das Feld 'i' wieder her."""
    import json
    h, t = eingabe(f"hand/{ordner}.json"), OUT / "hand_text" / f"{ordner}.json"
    if not h.exists() and not t.exists():
        return None
    d = json.load(open(h, encoding="utf-8")) if h.exists() else {}
    zeilen = d.get("zeilen", []) + (json.load(open(t, encoding="utf-8")).get("zeilen", []) if t.exists() else [])
    d["zeilen"] = [{k: v for k, v in z.items() if k != "i"} for z in sorted(zeilen, key=lambda z: z.get("i", 0))]
    d["ergaenzt_text"] = json.load(open(t, encoding="utf-8")).get("ergaenzt_text", {}) if t.exists() else {}
    return d


def korrekturen():
    """korrekturen.json mit eingesetzten Zeilenanfängen ("z"). Ohne OCR-Seiten fehlt "z", die Einträge bleiben."""
    import json
    f, t = eingabe("korrekturen.json"), OUT / "korrekturen_text.json"
    if not f.exists():
        return {}
    d = json.loads(f.read_text(encoding="utf-8"))
    texte = json.loads(t.read_text(encoding="utf-8")) if t.exists() else {}
    for ordner, eintraege in d.items():
        for c in eintraege:
            if "text" in c:
                o, i = c["text"].rsplit(":", 1)
                z = texte.get(o, {}).get(i)
            elif "zeile" in c:
                q = seiten(ordner) / f"p{c['s']:04d}.txt"
                zeilen = q.read_text(encoding="utf-8").split("\n") if q.exists() else []
                z = zeilen[c["zeile"] - 1][:c["zeichen"]] if c["zeile"] <= len(zeilen) else None
            else:
                continue
            if z is None:
                print(f"  Korrektur ohne Zeile: {ordner}, S. {c['s']}", file=sys.stderr)
            else:
                c["z"] = z
    return d


def seiten(ordner):
    """Ordner mit den OCR-Seiten eines Bandes."""
    d = OUT / ordner
    return d / "ocr" if (d / "ocr").is_dir() else d


def baende_csv():
    with open(eingabe("baende.csv"), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _flag(r, k):
    return (r.get(k) or "").strip() in ("1", "ja", "true")


def flags():
    """Bandeigenschaften fuer trennen.py (nur ausserhalb der Farzona-Basis aus baende.csv)."""
    if IST_FARZONA or not eingabe("baende.csv").exists():
        return set(), set(), {}
    rs = baende_csv()
    return ({r["ordner"] for r in rs if _flag(r, "zentrierte_titel")},
            {r["ordner"] for r in rs if _flag(r, "ghasel")},
            {r["ordner"]: int(r["uebersetzung_ab"]) for r in rs if (r.get("uebersetzung_ab") or "").strip()})


def bandliste():
    """(BAENDE, SAMMELBAENDE, AUTOREN) im Format von importieren.py:
    ordner -> (titel, jahr, ort, verlag, auflage); AUTOREN: ordner -> (name, [varianten])."""
    baende, sammel, autoren = {}, {}, {}
    for r in baende_csv():
        auflage = int(r["auflage"]) if (r.get("auflage") or "").strip().isdigit() else None
        jahr = int(r["jahr"]) if (r.get("jahr") or "").strip().isdigit() else None
        meta = (r["titel"], jahr, r.get("ort") or None, r.get("verlag") or None, auflage)
        (sammel if _flag(r, "sammelband") else baende)[r["ordner"]] = meta
        autoren[r["ordner"]] = (r["autor"], [v for v in (r.get("autor_varianten") or "").split("|") if v])
    return baende, sammel, autoren
