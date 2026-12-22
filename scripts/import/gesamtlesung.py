"""gesamtlesung.py -- Die lokale KI („Bonsai“) liest jede gescannte Seite jedes Bandes einmal. Läuft ohne Internet.

Aufruf: gesamtlesung.py [start]     lesen; abbrechen mit Strg+C oder Fenster schließen, der nächste Start setzt fort
        gesamtlesung.py stand       erledigte Seiten, Tempo, voraussichtliches Ende, Verdachtsfälle
Zum Doppelklicken auf dem Mac: scripts/ki/Gesamtlesung.command

Je Seite fragt es wazan.ki.seite_ordnen (Seitenart und Gedichtanfänge; das Modell nennt nur Zeilennummern, nie
Wortlaut) und vergleicht die Antwort mit dem Korpus. Verdachtsfälle:
  kein_gedicht   die Seite ist laut Modell Vorwort, Prosa, Anmerkungen …, ihre Zeilen stehen aber in Gedichten
  zeilen_fehlen  Gedichtseite mit mindestens drei Zeilen ohne Gegenstück im Korpus
  anfang         das Modell sieht einen Gedichtanfang, wo im Korpus keines beginnt
Das sind Verdachtsfälle für eine Gegenlese, keine festgestellten Fehler, und über einzelne Buchstaben sagen sie
nichts. Das Korpus wird nie geändert. Alles bleibt lokal in tajik_corpus/corpus/ und enthält keinen Verstext:
gesamtlesung.jsonl (je Seite), gesamtlesung_funde.tsv (Verdachtsfälle).

Die Scans werden im Programmordner gesucht und in den Ordnern aus WAZAN_DATEN (Standard: ~/Projects/wazan-zufall-1218),
das Korpus ist dort die zuletzt geänderte corpus.json."""
import csv
import json
import os
import subprocess
import sys
import tempfile
import time
from collections import Counter
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gegenkontrolle as G  # noqa: E402
import verzeichnis_abgleich as A  # noqa: E402
import zweitlesung as Z  # noqa: E402

KEIN_GEDICHT = {"vorwort_nachwort", "prosa", "anmerkungen", "impressum", "inhaltsverzeichnis", "titelei"}
FEHLEN_AB = 3               # Zeilen ohne Gegenstück, ab denen eine Gedichtseite gemeldet wird
IM_KORPUS_AB = 4            # Zeilen aus Gedichten, ab denen eine Seite ohne Gedicht gemeldet wird
KOPF_FUNDE = ["werk", "pdf_seite", "art", "zeilen", "gedichte", "pruefart"]


def wurzeln():
    andere = os.environ.get("WAZAN_DATEN", str(Path.home() / "Projects" / "wazan-zufall-1218"))
    return [G.W, *(p for x in andere.split(os.pathsep) if x and (p := Path(x).expanduser()).is_dir() and p != G.W)]


def einrichten():
    """Korpus und Scans über alle Wurzeln finden; gegenkontrolle.py sucht sonst nur im Programmordner."""
    korpora = [w / "tajik_corpus" / "corpus" for w in wurzeln()]
    korpora = [k for k in korpora if (k / "corpus.json").exists()]
    if not korpora:
        sys.exit("Kein Korpus (tajik_corpus/corpus/corpus.json) gefunden. WAZAN_DATEN auf den Ordner mit den Daten setzen.")
    G.KORPUS = max(korpora, key=lambda k: (k / "corpus.json").stat().st_mtime)
    heim = G.W

    @lru_cache(None)
    def ordner(band):
        return next((w / "data" / b / band for w in wurzeln() for b in A.BASEN if (w / "data" / b / band).is_dir()), None)

    G.ordner = ordner
    G.W = next((w for w in wurzeln() if (w / "data" / "ocr_farzona" / "pdf.tsv").exists()), heim)
    return G.KORPUS


def tsv_datei(band, seite):
    d = G.ordner(band)
    return next((p for p in (d / "ocr" / f"p{seite:04d}.tsv", d / f"p{seite:04d}.tsv") if p.exists()), None) if d else None


def seiten_des_bandes(band):
    d = G.ordner(band)
    if not d:
        return []
    ort = d / "ocr" if any((d / "ocr").glob("p[0-9]*.tsv")) else d
    return sorted(int(p.stem[1:]) for p in ort.glob("p[0-9]*.tsv") if p.stem[1:].isdigit())


def aufgaben(gedichte):
    """[(Band, Seite)]: zuerst die Seiten, die beim Skriptvergleich auffielen, dann Bände aus Texterkennung, dann der Rest."""
    baende = sorted({p["contributor"].get("source_filename") for p in gedichte} - {None, ""})
    ohne, Q = [], []
    for band in baende:
        s = seiten_des_bandes(band)
        if not s or not G.pdf(band) or G.doppelseitig(band):
            ohne.append(band)
            continue
        Q += [(band, x) for x in s]
    auffaellig = {(r["werk"], int(r["pdf_seite"])) for r in G.tsv(G.AUS / "auffaellige_seiten.tsv") if r["pdf_seite"].isdigit()}
    erkannt = {r["band"] for r in G.tsv(A.W / "data" / "import" / "wortpruefung.tsv") if r["textquelle"] == "Texterkennung"}
    Q.sort(key=lambda x: (x not in auffaellig, x[0] not in erkannt, x))
    return Q, ohne


def vergleichen(korpus, band, seite, zeilen, antwort, anfang_im_korpus):
    """Verdachtsfälle einer Seite: [(Art, Zahl der Zeilen, Gedichte)]."""
    im, ohne, wo = 0, 0, Counter()
    zu = {}
    for z in zeilen:
        n = A.norm(z["text"])
        if len(n) < 8:
            continue
        g = korpus.gedicht(n)
        if g is None:
            ohne += z["y"] > .08 and z["y"] < .92       # Kolumnentitel und Seitenzahl stehen am Rand
        else:
            im += 1
            wo[g] += 1
            zu[z["n"]] = g
    ids = [korpus.K[g]["id"] for g, _ in wo.most_common(5)]
    art, funde = antwort["seitenart"], []
    if art in KEIN_GEDICHT and im >= IM_KORPUS_AB:
        funde.append(("kein_gedicht", im, ids))
    if art == "gedicht":
        if ohne >= FEHLEN_AB:
            funde.append(("zeilen_fehlen", ohne, ids))
        for a in antwort["anfaenge"]:
            nr = a.get("erste_verszeile")
            if nr not in zu:
                continue
            p = korpus.K[zu[nr]]
            erste = [A.norm(x) for x in p["text"].split("\n") if x.strip()][:2]
            zeile = A.norm(next(z["text"] for z in zeilen if z["n"] == nr))
            if (band, p["id"]) not in anfang_im_korpus and not Z.aehnlich(zeile, erste):
                funde.append(("anfang", 1, [p["id"]]))
    return funde


def bild(band, seite, ziel):
    subprocess.run(["pdftoppm", "-f", str(seite), "-l", str(seite), "-scale-to", "1024", "-gray", "-png", "-singlefile",
                    G.pdf(band), str(ziel / "s")], check=True, capture_output=True)
    return ziel / "s.png"


def ergebnisse(art=None):
    datei = G.KORPUS / "gesamtlesung.jsonl"
    E = {}
    if datei.exists():
        for z in datei.read_text(encoding="utf-8").splitlines():
            try:
                x = json.loads(z)
            except json.JSONDecodeError:
                continue                                  # beim Abbruch halb geschriebene Zeile
            if art is None or x["pruefart"] == art:
                E[x["werk"], x["seite"]] = x
    return E


def funde_schreiben(E):
    with open(G.KORPUS / "gesamtlesung_funde.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(KOPF_FUNDE)
        for (band, s), x in sorted(E.items()):
            for art, zeilen, ids in x["funde"]:
                w.writerow([band, s, art, zeilen, " ".join(ids), x["pruefart"]])


def server(ki):
    """Name des Modells; startet Bonsai, wenn nichts antwortet, und wartet, bis es da ist."""
    modell, gestartet, n = ki.erreichbar(), False, 0
    while not modell:
        app = Path.home() / "Applications" / "Bonsai.app"
        if not gestartet and sys.platform == "darwin" and app.exists():
            print("Bonsai läuft nicht, ich starte es …", flush=True)
            subprocess.run(["open", str(app)], check=False)
            gestartet = True
        elif n % 30 == 0:
            print(f"Warte auf das Modell unter {ki.adresse()} (Bonsai starten; Strg+C bricht ab).", flush=True)
        n += 1
        time.sleep(10)
        modell = ki.erreichbar()
    return modell


def wachhalten():
    if sys.platform == "darwin":
        subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])


def sperre():
    """Nur ein Lauf auf einmal. Die Sperre endet mit dem Prozess."""
    f = open(G.KORPUS / "gesamtlesung.lock", "w")  # noqa: SIM115 (open as long as the run)
    try:
        import fcntl
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except ImportError:
        pass                                              # kein fcntl (Windows): ohne Sperre weiter
    except OSError:
        sys.exit("Die Gesamtlesung läuft schon in einem anderen Fenster.")
    return f


def lesen():
    einrichten()
    from wazan import ki
    schloss = sperre()
    korpus = Z.Korpus()
    Q, ohne = aufgaben(korpus.K)
    print(f"Korpus: {G.KORPUS / 'corpus.json'} ({len(korpus.K)} Gedichte)")
    if ohne:
        print(f"Ohne Seitenbilder, werden nicht gelesen: {len(ohne)} Werke ({', '.join(ohne[:5])}{' …' if len(ohne) > 5 else ''})")
    anfang = {(p["contributor"].get("source_filename"), p["id"]) for p in korpus.K if not p["contributor"].get("page")}
    erster = {p["id"]: int(p["contributor"]["page"]) for p in korpus.K if p["contributor"].get("page")}
    wachhalten()
    modell = server(ki)
    art = ki.pruefart("seite_ordnen", modell)
    fertig = ergebnisse(art)
    offen = [x for x in Q if x not in fertig]
    (G.KORPUS / "gesamtlesung.gesamt").write_text(json.dumps({"seiten": len(Q), "pruefart": art}))
    print(f"{len(Q)} Seiten, davon {len(offen)} offen. Modell {modell}. Abbrechen mit Strg+C; der nächste Start setzt fort.")
    vor, zeiten = None, []
    with open(G.KORPUS / "gesamtlesung.jsonl", "a", encoding="utf-8") as aus:
        for n, (band, s) in enumerate(offen, 1):
            t = time.monotonic()
            try:
                zeilen = ki.zeilen_aus_tsv(tsv_datei(band, s))
                with tempfile.TemporaryDirectory() as tmp:
                    png = bild(band, s, Path(tmp))
                    while True:
                        try:
                            a = ki.seite_ordnen(png, zeilen, vor[1] if vor and vor[0] == (band, s - 1) else None)
                            break
                        except ki.KiNichtErreichbar:
                            server(ki)
                            time.sleep(5)
                # ein Anfang auf dieser oder einer Nachbarseite gilt als im Korpus vorhanden
                hier = anfang | {(band, i) for i, seite in erster.items() if abs(seite - s) <= 1}
                funde = vergleichen(korpus, band, s, zeilen, a, hier) if a["seitenart"] else []
            except Exception as e:  # noqa: BLE001 (a broken page must not stop a run of days)
                print(f"FEHLER {band} S. {s}: {e}", flush=True)
                continue
            vor = ((band, s), {"seitenart": a["seitenart"], "zeilen": zeilen})
            x = {"werk": band, "seite": s, "seitenart": a["seitenart"], "anfaenge": a["anfaenge"], "funde": funde,
                 "pruefart": a["pruefart"], "sekunden": round(time.monotonic() - t, 1), "zeit": datetime.now().isoformat(timespec="seconds")}
            aus.write(json.dumps(x, ensure_ascii=False) + "\n")
            aus.flush()
            fertig[band, s] = x
            zeiten = [*zeiten[-49:], time.monotonic() - t]
            if n % 10 == 0 or n <= 3:
                funde_schreiben(fertig)
                print(zeile_stand(len(fertig), len(Q), sum(zeiten) / len(zeiten), fertig), flush=True)
    funde_schreiben(fertig)
    print("Fertig." if len(fertig) >= len(Q) else f"Durchlauf beendet, {len(Q) - len(fertig)} Seiten mit Fehler; noch einmal starten.")
    schloss.close()


def zeile_stand(erledigt, gesamt, sekunden, E):
    ende = datetime.now() + timedelta(seconds=sekunden * (gesamt - erledigt))
    funde = sum(bool(x["funde"]) for x in E.values())
    return (f"{erledigt} von {gesamt} Seiten ({erledigt / max(gesamt, 1):.1%}), {sekunden:.0f} s je Seite, "
            f"Ende etwa {ende:%a %d.%m. %H:%M}, Seiten mit Verdacht: {funde}")


def stand():
    einrichten()
    datei = G.KORPUS / "gesamtlesung.gesamt"
    if not datei.exists():
        print("Noch nicht gestartet.")
        return
    ziel = json.loads(datei.read_text())
    E = ergebnisse(ziel["pruefart"])
    zeiten = [x["sekunden"] for x in sorted(E.values(), key=lambda x: x["zeit"])[-50:]]
    print(zeile_stand(len(E), ziel["seiten"], sum(zeiten) / len(zeiten) if zeiten else 15, E))
    if E:
        print("zuletzt gelesen:", max(x["zeit"] for x in E.values()).replace("T", " "))
        print("Verdachtsfälle:", dict(Counter(f[0] for x in E.values() for f in x["funde"])))


if __name__ == "__main__":
    befehl = sys.argv[1] if len(sys.argv) > 1 else "start"
    if befehl == "start":
        try:
            lesen()
        except KeyboardInterrupt:
            print("\nAngehalten. Der nächste Start setzt fort.")
    elif befehl == "stand":
        stand()
    else:
        sys.exit(__doc__)
