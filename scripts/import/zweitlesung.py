"""zweitlesung.py -- Liest die Seiten der Warteliste ein zweites Mal mit Tesseract und sucht zu jeder Druckzeile den Vers im Korpus.

Aufruf: zweitlesung.py lesen [N]     Seiten lesen (400 dpi, zwei Einstellungen) und beurteilen; setzt nach Abbruch fort
        zweitlesung.py band ORDNER … | alle   ganze gescannte Bände lesen, nicht nur die Warteliste (Ergebnis nur lokal)
        zweitlesung.py eintragen     Befund je Stelle in data/import/gegenkontrolle/warteschlange.tsv schreiben
Ohne Sprachmodell. Behandelt werden nur Seiten mit der Frage, ob eine Zeile fehlt (Gründe in GRUENDE).

Jede Schriftreihe des Seitenbilds muss erklärt sein: durch eine Lesung (erste Texterkennung, zwei neue, notfalls die Reihe
einzeln) mit Gegenstück im Korpus, oder als Kolumnentitel, Seitenzahl oder Stempel. Status danach:
  geklärt      jede Reihe ist erklärt, oder die Seite steht in persischer Schrift
  abweichend   mindestens eine lesbare Reihe hat kein Gegenstück (fehlender Vers, aber auch Anmerkung, Datum, Lesefehler)
  offen        Reihen ohne lesbaren Text (Zierleiste, Fleck, blasser Druck): nur am Bild zu entscheiden
Geklärt heißt: Es fehlt keine Zeile. Über einzelne Buchstaben sagt der Befund nichts.

Lokal mit Text: tajik_corpus/corpus/zweitlesung.jsonl. In die Warteliste kommen nur Zahlen, kein Verstext."""
import csv
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gegenkontrolle as G  # noqa: E402
import verzeichnis_abgleich as A  # noqa: E402
from zeilen_abdeckung import f5, fremdseiten  # noqa: E402

GRUENDE = ("Seitenbild zeigt mehr Schriftreihen", "Zeile der Texterkennung zwischen zwei Versen")
LISTE = G.AUS / "warteschlange.tsv"
LOKAL = G.KORPUS / "zweitlesung.jsonl"
ARBEITER = 3                              # im Hintergrund, der Rechner bleibt benutzbar
STEMPEL = re.compile(r"(?i)bikhon|утолиа|китобхон")
ENV = dict(os.environ, OMP_THREAD_LIMIT="1")


def lesen_bild(png, sprache, psm):
    """[(Text, links, oben, rechts, unten in Pixeln, mittlere Sicherheit)]"""
    p = subprocess.run(["tesseract", png, "-", "-l", sprache, "--psm", str(psm), "tsv"], capture_output=True, text=True, env=ENV)
    Z = defaultdict(list)
    for r in csv.DictReader(io.StringIO(p.stdout), delimiter="\t", quoting=csv.QUOTE_NONE):
        if r["level"] == "5" and (r.get("text") or "").strip():
            li, ob = int(r["left"]), int(r["top"])
            Z[r["block_num"], r["par_num"], r["line_num"]].append(
                (li, ob, li + int(r["width"]), ob + int(r["height"]), r["text"], float(r["conf"])))
    return [(" ".join(w[4] for w in sorted(z)), min(w[0] for w in z), min(w[1] for w in z), max(w[2] for w in z),
             max(w[3] for w in z), sum(w[5] for w in z) / len(z)) for z in Z.values()]


def schriftreihen(g):
    """Obere und untere Kante jeder Schriftreihe (dunkle Punkte je Bildzeile, Schräglage ausgeglichen)."""
    import numpy as np
    from PIL import ImageFilter
    k = 620 / g.width
    g = g.resize((620, int(g.height * k)))
    m = (np.asarray(g.filter(ImageFilter.BoxBlur(25)), float) - np.asarray(g, float)) > 28
    h, w = m.shape
    best = None
    for schief in (-.012, -.006, 0, .006, .012):
        s = np.zeros(h)
        for x0 in range(0, w, 20):
            s += np.roll(m[:, x0:x0 + 20].sum(1), int(round((x0 - w / 2) * schief)))
        if best is None or s.var() > best.var():
            best = s
    an = [*(best > max(4, .10 * np.percentile(best, 97))), False]
    r, start = [], None
    for y, x in enumerate(an):
        if x and start is None:
            start = y
        elif not x and start is not None:
            r.append((start, y))
            start = None
    hoch = [b - a for a, b in r if b - a >= 5]
    if not hoch:
        return []
    mitte, aus = float(np.median(hoch)), []
    for a, b in r:
        if b - a >= max(4, mitte * .5):
            n = max(1, round((b - a) / (mitte * 1.75)))
            aus += [((a + (b - a) * i / n) / k, (a + (b - a) * (i + 1) / n) / k) for i in range(n)]
    return aus


class Korpus:
    def __init__(self):
        with open(G.KORPUS / "corpus.json", encoding="utf-8") as f:
            self.K = json.load(f)["poems"]
        self.inv, self.zeilen, self.nr = defaultdict(list), [], {}
        for n, p in enumerate(self.K):
            bei = [b["zeile"] for b in p.get("beitext") or []] + [p.get("title") or "", p.get("motto") or ""]
            # Wortlaut der anderen Ausgaben (Fassung eines Belegs): eine umgearbeitete Strophe ist kein Fund
            # (Nacht 26./27.12.2026: die meisten Vers-Funde standen nur in einer solchen Fassung)
            bei += [a["text"] for a in p.get("attestations") or [] if a.get("text")]
            z = [A.norm(x) for x in "\n".join([p["text"], *bei]).split("\n")]
            self.zeilen.append([x for x in z if x])
            self.nr[p["id"]] = n
            for t in f5("".join(z)):
                self.inv[t].append(n)
        self.koepfe = {}

    def kolumnentitel(self, band):
        """Zeilen, die auf mindestens fünf Seiten des Bandes ganz oben oder ganz unten stehen."""
        if band not in self.koepfe:
            basis = next(b for b in A.BASEN if (A.W / "data" / b / band).is_dir())
            c = Counter()
            for L in A.seiten(basis, band).values():
                voll = [A.norm(x) for x in L if len(A.norm(x)) > 3]
                c.update(set(voll[:2] + voll[-1:]))
            self.koepfe[band] = {x for x, n in c.items() if n >= 5}
        return self.koepfe[band]

    def gedicht(self, n):
        """Bestes Gedicht zu einer genormten Zeile, wenn es mindestens 70 % ihrer Fünf-Zeichen-Folgen enthält."""
        q = f5(n)
        c = Counter(g for t in q for g in self.inv.get(t, ()))
        if len(q) < 5 or not c:
            return None
        g, z = c.most_common(1)[0]
        return g if z >= .7 * len(q) else None


def aehnlich(n, zeilen):
    """Zeile, Halbzeile oder zwei zusammen gelesene Zeilen eines Gedichts der Seite."""
    if len(n) < 6:
        return any(n == z or (len(n) > 2 and n in z) for z in zeilen)
    for z in zeilen:
        if n in z or (len(z) > 5 and z in n and len(z) > .6 * len(n)):
            return True
        if abs(len(z) - len(n)) <= .4 * len(n) and SequenceMatcher(None, n, z, autojunk=False).ratio() >= .72:
            return True
    return False


def seite(korpus, band, s, gedichte):
    from PIL import Image
    datei = G.pdf(band)
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["pdftoppm", "-f", str(s), "-l", str(s), "-r", "400", "-gray", "-png", "-singlefile", datei, t + "/s"],
                       check=True, capture_output=True, env=ENV)
        im = Image.open(t + "/s.png").convert("L")
        erste = [(x, a * im.width, b * im.height, c * im.width, d * im.height, 90.) for x, a, b, c, d in G.zeilen_der_seite(band, s)]
        lesungen = erste + lesen_bild(t + "/s.png", "tgk", 6) + lesen_bild(t + "/s.png", "script/Cyrillic", 4)
        kopf = korpus.kolumnentitel(band)
        auf_seite = {korpus.nr[g] for g in gedichte if g in korpus.nr}
        auf_seite |= {g for x in lesungen if (g := korpus.gedicht(A.norm(x[0]))) is not None}
        verse = {z for g in auf_seite for z in korpus.zeilen[g]}
        N, ohne = Counter(), []
        for i, (a, b) in enumerate(schriftreihen(im)):
            hier = [x for x in lesungen if min(b, x[4]) - max(a, x[2]) > .5 * min(b - a, x[4] - x[2])]
            if not any(len(A.norm(x[0])) > 2 for x in hier):
                rand = .4 * (b - a)
                f = f"{t}/z{i}.png"
                im.crop((0, int(max(0, a - rand)), im.width, int(min(im.height, b + rand)))).save(f)
                hier = [*hier, *[(x[0], x[1], a, x[3], b, x[5]) for x in lesen_bild(f, "tgk", 7)]]
            worte = [(A.norm(x[0]), x) for x in hier]
            if any(STEMPEL.search(x[0]) for x in hier) or any(n in kopf for n, _ in worte):
                N["kopf"] += 1
            elif any(korpus.gedicht(n) is not None or (n and aehnlich(n, verse)) for n, _ in worte):
                N["im_korpus"] += 1
            elif any(re.fullmatch(r"\W*\d{1,3}\W*", x[0]) for x in hier):
                N["kopf"] += 1
            elif any(len(n) >= 4 and x[5] >= 55 for n, x in worte):
                N["ohne_gegenstueck"] += 1
                ohne.append({"y": [round(a / im.height, 4), round(b / im.height, 4)],
                             "lesungen": [[x[0], round(x[5])] for n, x in worte if len(n) >= 3]})
            elif a < .03 * im.height or b > .97 * im.height:
                N["rand"] += 1
            else:
                N["ohne_lesung"] += 1
                ohne.append({"y": [round(a / im.height, 4), round(b / im.height, 4)], "lesungen": []})
        persisch = not N["im_korpus"] and sum(
            x[5] >= 70 and len(re.findall(r"[\u0600-\u06ff]{2,}", x[0])) >= 3 for x in lesen_bild(t + "/s.png", "fas", 4)) >= 5
    if persisch:
        return {"band": band, "seite": s, "status": "geklärt", "persisch": 1, **N, "reihen": []}
    status = "abweichend" if N["ohne_gegenstueck"] else "offen" if N["ohne_lesung"] else "geklärt"
    return {"band": band, "seite": s, "status": status, **N, "reihen": ohne}


def aufgaben():
    Q = defaultdict(set)
    for r in G.tsv(LISTE):
        if r["grund"].startswith(GRUENDE) and r["pdf_seite"].isdigit() and G.pdf(r["werk"]) and not G.doppelseitig(r["werk"]):
            Q[r["werk"], int(r["pdf_seite"])].add(r["gedicht"])
    return Q


def ganze_baende(baende):
    """Alle Seiten vom ersten bis nach dem letzten Gedicht, ohne Inhaltsverzeichnis und Fremdteile."""
    noten = json.loads((A.W / "data/import/gattung.json").read_text(encoding="utf-8"))
    with open(G.KORPUS / "corpus.json", encoding="utf-8") as f:
        K = json.load(f)["poems"]
    je = defaultdict(lambda: defaultdict(set))
    for p in K:
        if p["contributor"].get("page"):
            je[p["contributor"].get("source_filename")][int(p["contributor"]["page"])].add(p["id"])
    if baende == ["alle"]:
        baende = [r["band"] for r in G.tsv(A.W / "data/import/wortpruefung.tsv") if r["textquelle"] == "Texterkennung"]
    Q = {}
    for v in baende:
        if v not in je or not G.pdf(v) or G.doppelseitig(v):
            print("übergangen:", v)
            continue
        S = A.seiten(next(b for b in A.BASEN if (A.W / "data" / b / v).is_dir()), v)
        aus, da = set(A.verzeichnisseiten(S)) | fremdseiten(noten.get(v)), set()
        for s in sorted(S):
            da = je[v].get(s) or da
            if min(je[v]) <= s <= max(je[v]) + 1 and s not in aus:
                Q[v, s] = da
    return Q


def ergebnisse():
    if not LOKAL.exists():
        return {}
    L = [json.loads(z) for z in LOKAL.read_text(encoding="utf-8").splitlines()]
    return {(x["band"], x["seite"]): x for x in L}


def lesen(hoechstens=None, baende=None):
    fertig = ergebnisse()
    offen = [(k, g) for k, g in (ganze_baende(baende) if baende else aufgaben()).items() if k not in fertig]
    if hoechstens:
        offen = offen[::max(1, len(offen) // hoechstens)][:hoechstens]
    korpus = Korpus()
    for band in {k[0] for k, _ in offen}:
        korpus.kolumnentitel(band)

    def eine(x):
        try:
            return seite(korpus, *x[0], x[1])
        except Exception as e:                       # eine kaputte Seite hält den Lauf nicht auf; sie bleibt offen
            print("FEHLER", *x[0], e, flush=True)
            return None
    print(len(offen), "Seiten", flush=True)
    with ThreadPoolExecutor(ARBEITER) as P, open(LOKAL, "a", encoding="utf-8") as f:
        for n, r in enumerate(P.map(eine, offen), 1):
            if r:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
                f.flush()
            if n % 50 == 0:
                print(n, flush=True)
    print(Counter(x["status"] for x in ergebnisse().values()))


def eintragen():
    E, Q = ergebnisse(), G.tsv(LISTE)
    for r in Q:
        r.setdefault("zweitlesung", "")
        if not (r["grund"].startswith(GRUENDE) and r["pdf_seite"].isdigit()):
            continue
        x = E.get((r["werk"], int(r["pdf_seite"])))
        if x and r["status"] in ("offen", "geklärt", "abweichend"):
            r["status"] = x["status"]
            r["zweitlesung"] = "Seite in persischer Schrift" if x.get("persisch") else (f"{x.get('im_korpus', 0)} Reihen im Korpus, {x.get('ohne_gegenstueck', 0)} ohne Gegenstück, "
                                f"{x.get('ohne_lesung', 0)} ohne Lesung")
    with open(LISTE, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(Q[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(Q)
    print(Counter(r["status"] for r in Q))


if __name__ == "__main__":
    if sys.argv[1:2] == ["lesen"]:
        lesen(int(sys.argv[2]) if len(sys.argv) > 2 else None)
    elif sys.argv[1:2] == ["band"] and len(sys.argv) > 2:
        lesen(baende=sys.argv[2:])
    elif sys.argv[1:2] == ["eintragen"]:
        eintragen()
    else:
        sys.exit(__doc__)
