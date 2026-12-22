#!/usr/bin/env python3
"""seiten_lesen.py -- Bonsai liest jede Seite der gescannten Bände einmal; ein Skript hält die Lesung gegen das Korpus.

Aufruf: seiten_lesen.py lauf     alle Seiten, setzt nach Abbruch fort; wartet, solange Bonsai nicht antwortet
        seiten_lesen.py stand    eine Zeile: Seiten fertig, Tempo, voraussichtliches Ende, Funde
        seiten_lesen.py liste    Seiten mit gedruckten Zeilen ohne Gegenstück im Korpus (lokal, mit Text)

Das Modell schreibt jede Seite ab (wazan.ki.seite_lesen). Jede gelesene Zeile wird im Korpus gesucht: in den Gedichten
der Seite (auch Titel, Widmung, Motto) und, für Nachdrucke, im ganzen Korpus. Was nirgends steht, ist ein Fund: eine
fehlende Verszeile, aber auch Vorwort, Fußnote oder ein Lesefehler des Modells. Funde sind Vorschläge; eingetragen wird
nur, was am Seitenbild bestätigt ist. Das Korpus wird nie geändert.

Reihenfolge: zuerst Seiten, die die zweite Texterkennung nicht ganz erklären konnte, dann alle übrigen.
Ergebnis nur lokal: tajik_corpus/corpus/bonsai_seiten.jsonl (je Seite Band, PDF-Seite, Zahl der Zeilen, Funde mit Text,
Prüfart). Nichts davon geht ins Repository."""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(W / "src"), str(W / "scripts" / "import")]
import gegenkontrolle as G  # noqa: E402
import verzeichnis_abgleich as A  # noqa: E402
import zweitlesung as Z  # noqa: E402
from wazan import ki  # noqa: E402

AUS = G.KORPUS / "bonsai_seiten.jsonl"
MINDESTLAENGE = 8
STEMPEL = __import__("re").compile(r"(?i)мутолиаи бештар|сомонаи|https?:|www\.|kitobkhon|китобхон")          # kürzere Lesungen (Seitenzahlen, Reste) zählen nicht als Fund


def fertig():
    if not AUS.exists():
        return {}
    return {(x["band"], x["seite"]): x for x in map(json.loads, AUS.read_text(encoding="utf-8").splitlines())}


def aufgaben():
    """Alle Seiten der Bände (wie zweitlesung.py), die unerklärten zuerst."""
    with open(G.KORPUS / "corpus.json", encoding="utf-8") as f:
        baende = sorted({p["contributor"].get("source_filename") for p in json.load(f)["poems"]} - {None})
    Q = Z.ganze_baende(baende)
    zweit = Z.ergebnisse()
    zuerst = [k for k in Q if zweit.get(k, {}).get("status") != "geklärt"]
    return [(k, Q[k]) for k in zuerst] + [(k, Q[k]) for k in Q if k not in set(zuerst)]


def warten_auf_bonsai():
    gemeldet = False
    while not ki.erreichbar():
        if not gemeldet:
            print(time.strftime("%H:%M"), "Bonsai antwortet nicht; ich warte.", flush=True)
            gemeldet = True
        time.sleep(60)


def pruefen(korpus, band, seite, gedichte, zeilen):
    auf_seite = {korpus.nr[g] for g in gedichte if g in korpus.nr}
    verse = {z for g in auf_seite for z in korpus.zeilen[g]}
    kopf = korpus.kolumnentitel(band)
    funde, im = [], 0
    for z in zeilen:
        n = A.norm(z)
        if len(n) < MINDESTLAENGE or n in kopf:
            continue
        if Z.aehnlich(n, verse) or korpus.gedicht(n) is not None:
            im += 1
        else:
            funde.append(z)
    return im, funde


def lauf():
    schon = fertig()
    alle = aufgaben()
    (G.KORPUS / "bonsai_seiten_gesamt.txt").write_text(str(len(alle)))
    offen = [x for x in alle if x[0] not in schon]
    print(time.strftime("%H:%M"), len(offen), "Seiten offen,", len(schon), "fertig", flush=True)
    korpus = Z.Korpus()
    from PIL import Image
    with open(AUS, "a", encoding="utf-8") as f:
        for (band, seite), gedichte in offen:
            warten_auf_bonsai()
            t = time.time()
            with tempfile.TemporaryDirectory() as d:
                subprocess.run(["pdftoppm", "-f", str(seite), "-l", str(seite), "-r", "150", "-gray", "-png", "-singlefile",
                                G.pdf(band), d + "/s"], check=True, capture_output=True)
                try:
                    r = ki.seite_lesen(Image.open(d + "/s.png"))
                except ki.KiNichtErreichbar:
                    continue                      # beim nächsten Start wieder dran
            if r["zeilen"] is None:
                continue
            im, funde = pruefen(korpus, band, seite, gedichte, r["zeilen"])
            f.write(json.dumps({"band": band, "seite": seite, "gelesen": len(r["zeilen"]), "im_korpus": im, "funde": funde,
                                "pruefart": r["pruefart"], "sekunden": round(time.time() - t, 1), "zeit": int(time.time())},
                               ensure_ascii=False) + "\n")
            f.flush()
    print(time.strftime("%H:%M"), "fertig", flush=True)


def stand():
    E = sorted(fertig().values(), key=lambda x: x["zeit"])
    alle = zahl_aufgaben()
    n = len(E)
    neu = [x for x in E if x["zeit"] > time.time() - 3600]
    dauer = time.time() - neu[0]["zeit"] if len(neu) > 1 else 0
    je_std = round(len(neu) * 3600 / dauer) if dauer > 60 else 0
    rest = (alle - n) / je_std if je_std else None
    print(f"{time.strftime('%H:%M')} Uhr: Bonsai {n} von {alle} Seiten, letzte Stunde {je_std} Seiten"
          + (f", fertig in etwa {rest:.0f} Stunden" if rest else ", läuft gerade nicht")
          + f", Seiten mit Funden {sum(bool(funde(x)) for x in E)}")


def zahl_aufgaben():
    f = G.KORPUS / "bonsai_seiten_gesamt.txt"
    if not f.exists():
        f.write_text(str(len(aufgaben())))
    return int(f.read_text())


def funde(x):
    """Funde ohne den Stempel der Bibliothek, der unten auf jeder Seite steht."""
    return [z for z in x["funde"] if not STEMPEL.search(z)]


def liste():
    for x in fertig().values():
        for z in funde(x):
            print(x["band"], x["seite"], z, sep="\t")


if __name__ == "__main__":
    {"lauf": lauf, "stand": stand, "liste": liste}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: sys.exit(__doc__))()
