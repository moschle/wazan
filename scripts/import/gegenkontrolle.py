"""gegenkontrolle.py -- Prüft verdächtige Wörter des Korpus am Zeilenbild mit der lokalen KI (wazan.ki, optional).

Aufruf: gegenkontrolle.py messen             Messung am lokalen Prüfsatz (200 am Bild gelesene Zeilen), je Buchstabenpaar
        gegenkontrolle.py lauf [--hoechstens N]   Warteliste abarbeiten; jederzeit abbrechbar, setzt beim nächsten Mal fort
        gegenkontrolle.py stand              Stand der Ergebnisse
        gegenkontrolle.py bilder [N]         nur die ersten N Zeilenbilder ausschneiden, ohne Modell (zum Prüfen)

Was geprüft wird: Wörter aus tajik_corpus/corpus/wortverdacht.tsv (wortpruefung.py), zu denen eine häufige Nachbarform
bekannt ist. Das Modell sieht das Bild EINER Zeile und zwei Lesarten (Korpus und Nachbarform) und nennt nur deren Nummer.
Jede Zeile wird in beiden Reihenfolgen gefragt; zählt nur, wenn beide Antworten dieselbe Lesart nennen, sonst „unklar“.
Seiten ohne Zeilenangabe aus data/import/gegenkontrolle/warteschlange.tsv kann diese Frage nicht klären; sie bleiben dort.

`lauf` beginnt nur, wenn eine Messung desselben Modells mit demselben Prompt vorliegt und höchstens FEHLER_HOECHSTENS der
Zeilen falsch waren. Das Korpus wird nie geändert: Wo das Modell die Nachbarform wählt, entsteht ein Vorschlag, den erst
eine Gegenlese bestätigt (korrekturen_eintragen.py).

Ausgabe: data/import/gegenkontrolle/messung.tsv und ergebnisse.tsv (Stelle, Befund, Prüfart; kein Verstext), lokal mit
Text tajik_corpus/corpus/gegenkontrolle_vorschlaege.tsv. Prompt und Modellaufruf stehen allein in wazan.ki."""
import csv
import io
import json
import re
import subprocess
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verzeichnis_abgleich as A  # noqa: E402

W = A.W
sys.path.insert(0, str(W / "src"))
KORPUS = W / "tajik_corpus" / "corpus"
PRUEFSATZ = KORPUS / "pruefsatz_zeilenbilder_2026-12-19"
AUS = W / "data" / "import" / "gegenkontrolle"
MESSLAUF = KORPUS / "gegenkontrolle_messlauf.jsonl"
VORSCHLAEGE = KORPUS / "gegenkontrolle_vorschlaege.tsv"
PAARE = ["хҳ", "чҷ", "кқ", "гғ", "иӣ", "уӯ"]
FEHLER_HOECHSTENS = 0.02     # falsch gewählte Lesarten in der Messung
DECKUNG = 0.75               # so ähnlich muss die Zeile der Texterkennung der Korpuszeile sein
AUSSCHNITT_SICHER = 0.8      # so ähnlich muss die Gegenlesung des Ausschnitts der Korpuszeile sein
SEITEN_WEITER = 12           # so viele Seiten nach dem Anfang des Gedichts werden durchsucht
KOPF_MESSUNG = ["datum", "paar", "zeilen", "richtig", "falsch", "unklar", "pruefart"]
KOPF_ERGEBNIS = ["band", "gedicht", "zeile", "klasse", "pdf_seite", "befund", "pruefart", "datum"]


def tsv(datei):
    if not datei.exists():
        return []
    with open(datei, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def anhaengen(datei, kopf, zeile):
    neu = not datei.exists()
    with open(datei, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, kopf, delimiter="\t", lineterminator="\n")
        if neu:
            w.writeheader()
        w.writerow(zeile)


# ------------------------------------------------------------------ Zeilenbild

@lru_cache(None)
def ordner(band):
    return next((W / "data" / b / band for b in A.BASEN if (W / "data" / b / band).is_dir()), None)


@lru_cache(None)
def pdf(band):
    d = ordner(band)
    eigen = next(iter(sorted(d.rglob("*.pdf"))), None) if d else None
    if eigen:
        return str(eigen)
    liste = W / "data" / "ocr_farzona" / "pdf.tsv"          # wie scanguete.py: Ordner<TAB>PDF
    if liste.exists():
        for z in liste.read_text(encoding="utf-8").splitlines():
            k, _, v = z.partition("\t")
            if unicodedata.normalize("NFC", k) == unicodedata.normalize("NFC", band):
                return v
    return None


@lru_cache(None)
def doppelseitig(band):
    """Texterkennung zählt halbe PDF-Seiten: Die Seitenzahl passt dann nicht zum PDF, der Band bleibt ohne Bild."""
    p = subprocess.run(["pdfinfo", pdf(band)], capture_output=True, text=True, errors="ignore").stdout
    d, g = ordner(band), re.search(r"Pages:\s+(\d+)", p)
    n = len(list((d / "ocr" if (d / "ocr").is_dir() else d).glob("p[0-9]*.tsv")))
    return not g or n > 1.3 * int(g[1])


@lru_cache(64)
def seitengroesse(datei, seite):
    """Breite und Höhe der PDF-Seite in Punkten des Maßstabs von textschicht.py (300 dpi)."""
    p = subprocess.run(["pdfinfo", "-f", str(seite), "-l", str(seite), datei], capture_output=True, text=True, errors="ignore")
    g = re.search(r"size:\s+([\d.]+) x ([\d.]+)", p.stdout)
    return (float(g[1]) * 300 / 72, float(g[2]) * 300 / 72) if g else (0, 0)


@lru_cache(64)
def zeilen_der_seite(band, seite):
    """Zeilen der Texterkennung: (Text, links, oben, rechts, unten) als Anteil der Seite."""
    d = ordner(band)
    f = next((p for p in (d / "ocr" / f"p{seite:04d}.tsv", d / f"p{seite:04d}.tsv") if p.exists()), None) if d else None
    if not f:
        return []
    b = h = 0
    Z = defaultdict(list)
    with open(f, encoding="utf-8", errors="ignore") as q:
        for r in csv.DictReader(q, delimiter="\t", quoting=csv.QUOTE_NONE):
            if r["level"] == "1":
                b, h = int(r["width"]), int(r["height"])
            elif r["level"] == "5" and (r.get("text") or "").strip():
                li, ob = int(r["left"]), int(r["top"])
                Z[r["block_num"], r["par_num"], r["line_num"]].append(
                    (li, ob, li + int(r["width"]), ob + int(r["height"]), r["text"]))
    if not b or not h:                       # textschicht.py schreibt keine Seitenzeile; Maßstab 300 dpi
        b, h = seitengroesse(pdf(band), seite) if pdf(band) else (0, 0)
    if not b or not h:
        return []
    return [(" ".join(w[4] for w in sorted(z)), min(w[0] for w in z) / b, min(w[1] for w in z) / h,
             max(w[2] for w in z) / b, max(w[3] for w in z) / h) for z in Z.values()]


def finde(band, anfang, text):
    """Seite und Kasten der Druckzeile, die der Korpuszeile am nächsten kommt; None, wenn keine ähnlich genug ist."""
    ziel, best = A.norm(text), (DECKUNG, None)
    if len(ziel) < 6:
        return None
    for s in range(anfang, anfang + SEITEN_WEITER + 1):
        for t, *k in zeilen_der_seite(band, s):
            n = A.norm(t)
            if abs(len(n) - len(ziel)) > .4 * len(ziel):
                continue
            g = SequenceMatcher(None, ziel, n, autojunk=False).ratio()
            if g > best[0]:
                best = (g, (s, k))
        if best[0] > .97:
            break
    return best[1]


@lru_cache(4)
def seitenbild(datei, seite):
    from PIL import Image
    p = subprocess.run(["pdftoppm", "-f", str(seite), "-l", str(seite), "-scale-to-x", "2000", "-scale-to-y", "-1",
                        "-gray", "-singlefile", datei], capture_output=True, check=True)
    return Image.open(io.BytesIO(p.stdout))


def ausschnitt(datei, seite, kasten):
    """Bild einer Zeile mit Rand, damit Unterlängen und Haken (ҳ ҷ қ ӣ ӯ) ganz zu sehen sind."""
    im = seitenbild(datei, seite)
    li, ob, re_, un = kasten
    rand = .35 * (un - ob)
    return im.crop((int(max(0, li - .015) * im.width), int(max(0, ob - rand) * im.height),
                    int(min(1, re_ + .015) * im.width), int(min(1, un + rand) * im.height)))


# ------------------------------------------------------------------ Frage

def fragen(bild, a, b):
    """'a', 'b' oder 'unklar': beide Reihenfolgen müssen dieselbe Lesart ergeben."""
    from wazan import ki
    r1, r2 = ki.lesart_waehlen(bild, [a, b]), ki.lesart_waehlen(bild, [b, a])
    w1 = {0: "a", 1: "b"}.get(r1["wahl"])
    w2 = {0: "b", 1: "a"}.get(r2["wahl"])
    return (w1 if w1 and w1 == w2 else "unklar"), r1["pruefart"]


def tauschen(text, von, nach):
    """Erstes Vorkommen im Wortinneren oder am Wortende, Groß- und Kleinschreibung bleibt."""
    for i, c in enumerate(text):
        if c.lower() == von:
            return text[:i] + (nach.upper() if c.isupper() else nach) + text[i + 1:]
    return None


def pruefzeilen():
    """(Zeilenbild, am Bild gelesener Text) des Prüfsatzes."""
    gelesen = {}
    for n in "AB":
        for z in (PRUEFSATZ / f"{n}.txt").read_text(encoding="utf-8").splitlines():
            k, _, t = z.partition("\t")
            if k.strip().isdigit() and t.strip():
                gelesen[int(k)] = t.strip()
    return [(PRUEFSATZ / "c" / f"{k}.png", t) for k, t in sorted(gelesen.items())
            if (PRUEFSATZ / "c" / f"{k}.png").exists()]


def messen():
    """Je Zeile und Buchstabenpaar: richtige Lesart gegen dieselbe Zeile mit einem getauschten Buchstaben.
    Jede Antwort steht sofort in MESSLAUF (lokal); nach einem Abbruch geht es dort weiter."""
    from wazan import ki
    modell = ki.erreichbar()
    if not modell:
        sys.exit("Kein Modellserver erreichbar (WAZAN_KI_URL).")
    fertig = {}
    if MESSLAUF.exists():
        for z in map(json.loads, MESSLAUF.read_text(encoding="utf-8").splitlines()):
            fertig[z["bild"], z["paar"], z["pruefart"]] = z
    art = ki.pruefart("lesart_waehlen", modell)
    N, dauer = defaultdict(Counter), []
    for bild, text in pruefzeilen():
        for paar in PAARE:
            for von, nach in (paar, paar[::-1]):
                falsch = tauschen(text, von, nach)
                if not falsch:
                    continue
                z = fertig.get((bild.name, f"{von}→{nach}", art))
                if not z:
                    t = time.monotonic()
                    w, a = fragen(bild, text, falsch)
                    z = {"bild": bild.name, "paar": f"{von}→{nach}", "pruefart": a, "sekunden": round(time.monotonic() - t, 2),
                         "befund": {"a": "richtig", "b": "falsch"}.get(w, "unklar")}
                    with open(MESSLAUF, "a", encoding="utf-8") as f:
                        f.write(json.dumps(z, ensure_ascii=False) + "\n")
                N[z["paar"]][z["befund"]] += 1
                dauer.append(z["sekunden"])
    for k in list(N):
        N["alle"].update(N[k])
    for k, c in N.items():
        z = {"datum": date.today().isoformat(), "paar": k, "zeilen": sum(c.values()), "richtig": c["richtig"],
             "falsch": c["falsch"], "unklar": c["unklar"], "pruefart": art}
        anhaengen(AUS / "messung.tsv", KOPF_MESSUNG, z)
        print(*z.values(), sep="\t")
    print(f"{sum(dauer) / len(dauer):.1f} s je Vergleich (beide Reihenfolgen)")


def freigegeben():
    """Prüfarten, deren letzte Messung gut genug war."""
    letzte = {z["pruefart"]: z for z in tsv(AUS / "messung.tsv") if z["paar"] == "alle"}
    return {a for a, z in letzte.items() if int(z["zeilen"]) and int(z["falsch"]) <= FEHLER_HOECHSTENS * int(z["zeilen"])}


# ------------------------------------------------------------------ Warteliste

def stellen():
    """Verdächtige Wörter mit Nachbarform, die noch kein Ergebnis haben."""
    fertig = {(z["gedicht"], z["zeile"], z["klasse"]) for z in tsv(AUS / "ergebnisse.tsv")}
    with open(KORPUS / "corpus.json", encoding="utf-8") as f:
        K = {p["id"]: p for p in json.load(f)["poems"]}
    for r in tsv(KORPUS / "wortverdacht.tsv"):
        p = K.get(r["gedicht"])
        if not r["haeufige_nachbarform"] or not p or (r["gedicht"], r["zeile"], r["klasse"]) in fertig:
            continue
        zeilen = p["text"].split("\n")
        nr = int(r["zeile"]) - 1
        if not 0 <= nr < len(zeilen) or not p["contributor"].get("page"):
            continue
        klein = zeilen[nr].lower()
        i = klein.find(r["form"].lower())
        if i < 0 or len(klein) != len(zeilen[nr]):
            continue
        neu = r["haeufige_nachbarform"]
        if zeilen[nr][i].isupper():
            neu = neu[0].upper() + neu[1:]
        yield r, p["contributor"]["page"], zeilen[nr], zeilen[nr][:i] + neu + zeilen[nr][i + len(r["form"]):]


def zeigt(bild, text):
    """Zeigt der Ausschnitt in seiner Mitte wirklich diese Zeile? Tesseract liest ihn gegen, genormt (ҳ = х usw.): Über die
    strittigen Buchstaben sagt das nichts. Reste der Nachbarzeilen stören es, deshalb zuletzt ein engerer Streifen."""
    from PIL import ImageOps
    ziel, h = A.norm(text), bild.height
    for oben, unten, psm in ((0, h, 7), (.12 * h, .9 * h, 7), (.12 * h, .9 * h, 6), (.2 * h, .82 * h, 7)):
        f = io.BytesIO()
        ImageOps.expand(bild.convert("L").crop((0, int(oben), bild.width, int(unten))), 20, 255).save(f, "PNG")
        p = subprocess.run(["tesseract", "-", "-", "-l", "tgk", "--psm", str(psm)], input=f.getvalue(), capture_output=True)
        for z in p.stdout.decode("utf-8", "ignore").splitlines():
            if SequenceMatcher(None, ziel, A.norm(z), autojunk=False).ratio() >= AUSSCHNITT_SICHER:
                return True
    return False


def zeilenbild(r, anfang, text):
    """(Seite, Bild, Lage). Der Ausschnitt wird gegengelesen; passt er nicht, kommen die Nachbarzeilen an die Reihe.
    Ohne Übereinstimmung ist das Bild None: Die Stelle wird als „ausschnitt_unsicher“ übersprungen."""
    datei = pdf(r["band"])
    if not datei or doppelseitig(r["band"]):
        return None, None, "ohne_bild"
    ort = finde(r["band"], int(anfang), text)
    if not ort:
        return None, None, "ohne_bild"
    seite, (li, ob, re_, un) = ort
    for zeilen in (0, -1, 1, -.5, .5):
        v = zeilen * 1.5 * (un - ob)
        bild = ausschnitt(datei, seite, (li, ob + v, re_ + (.08 if zeilen else 0), un + v))
        if min(bild.size) > 10 and zeigt(bild, text):
            return seite, bild, "verschoben" if zeilen else "sicher"
    return seite, None, "ausschnitt_unsicher"


def lauf(hoechstens=None):
    from wazan import ki
    modell = ki.erreichbar()
    if not modell:
        sys.exit("Kein Modellserver erreichbar (WAZAN_KI_URL).")
    if ki.pruefart("lesart_waehlen", modell) not in freigegeben():
        sys.exit(f"Für {modell} mit diesem Prompt liegt keine ausreichende Messung vor: erst `messen`.")
    N = Counter()
    for n, (r, anfang, alt, neu) in enumerate(stellen()):
        if hoechstens is not None and n >= hoechstens:
            break
        seite, bild, lage = zeilenbild(r, anfang, alt)
        w, art = fragen(bild, alt, neu) if bild else (lage, "")
        befund = {"a": "korpus_bestaetigt", "b": "vorschlag"}.get(w, w)
        N[befund] += 1
        if befund == "vorschlag":
            anhaengen(VORSCHLAEGE, ["gedicht", "zeile", "band", "pdf_seite", "korpus", "vorschlag", "gegengelesen"],
                      {"gedicht": r["gedicht"], "zeile": r["zeile"], "band": r["band"], "pdf_seite": seite,
                       "korpus": alt, "vorschlag": neu, "gegengelesen": ""})
        anhaengen(AUS / "ergebnisse.tsv", KOPF_ERGEBNIS,
                  {"band": r["band"], "gedicht": r["gedicht"], "zeile": r["zeile"], "klasse": r["klasse"],
                   "pdf_seite": seite or "", "befund": befund, "pruefart": art, "datum": date.today().isoformat()})
    print(dict(N))


def bilder(anzahl=20):
    """Schneidet Zeilenbilder aus, ohne das Modell zu fragen, und meldet, wie viele Stellen gefunden werden."""
    ziel = KORPUS / "gegenkontrolle_bilder"
    ziel.mkdir(exist_ok=True)
    N = Counter()
    for r, anfang, alt, _ in stellen():
        if sum(N.values()) >= anzahl:
            break
        seite, bild, lage = zeilenbild(r, anfang, alt)
        N[lage] += 1
        if bild:
            bild.save(ziel / f"{r['gedicht']}_{r['zeile']}_S{seite}.png")
    print(dict(N), "->", ziel)


if __name__ == "__main__":
    befehl, *rest = sys.argv[1:] or ["stand"]
    if befehl == "messen":
        messen()
    elif befehl == "lauf":
        lauf(int(rest[rest.index("--hoechstens") + 1]) if "--hoechstens" in rest else None)
    elif befehl == "bilder":
        bilder(int(rest[0]) if rest else 20)
    else:
        print("offen:", sum(1 for _ in stellen()), "| Ergebnisse:", dict(Counter(z["befund"] for z in tsv(AUS / "ergebnisse.tsv"))))
