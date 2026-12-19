"""Aufruf: seiten_weg.py BASIS ORDNER ...

BASIS: Name eines Ordners in data/ (z. B. dushanbe_neu_zufall_2026-12-18); ORDNER: Bandordner darin.
Die Korrekturen gehen nach data/import/BASIS/korrekturen.json.

Marks pages of front/back matter that are not verse: prose (prefaces, biographies), tables of contents, Uzbek
sections. Writes seite_weg corrections into data/import/<basis>/korrekturen.json with a reason, and a list for checking."""
import json, os, re, sys, statistics
W = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(W, "data")


def eintrag(ordner, name):
    """Only names that exist in the folder, never a path: the entry is taken from the listing itself."""
    treffer = [e for e in os.listdir(ordner) if e == name and not e.startswith(".")]
    if not treffer:
        sys.exit(f"{name} gibt es in {ordner} nicht")
    return os.path.join(ordner, treffer[0])


BASISNAME = os.path.basename(eintrag(DATA, sys.argv[1]))
B = os.path.join(DATA, BASISNAME)
KORR = os.path.join(DATA, "import", BASISNAME, "korrekturen.json")
ORDNER = [os.path.basename(eintrag(B, v)) for v in sys.argv[2:]]
ZIFFERN = "0123456789"


def toc_zeile(l):
    """Table-of-contents line: dot leaders (single spaces allowed) with an optional page number, '……',
    or a page number of one to three digits after a space at the end. Linear, no backtracking."""
    s = l.rstrip()
    ohne_zahl = s.rstrip(ZIFFERN)
    m = len(s) - len(ohne_zahl)
    if 1 <= m <= 3 and len(ohne_zahl) > 0 and ohne_zahl[-1].isspace():
        return True
    rest, punkte = ohne_zahl.rstrip(), 0
    i = len(rest) - 1
    while i >= 0 and rest[i] == ".":
        punkte += 1
        i -= 1
        if i >= 0 and rest[i].isspace() and i >= 1 and rest[i - 1] == ".":
            i -= 1
    return punkte >= 4 or "……" in l


UZ = re.compile(r"(?i)\b\w+(лар|ларни|ларга|ларда|ган|миз|ий|сиз)\b|\b(билан|учун|эмас|ҳам|бу|менинг|сенинг)\b")
WORT = re.compile(r"\w+")
korr = json.load(open(KORR)) if os.path.exists(KORR) else {}
alle = {}
for v in ORDNER:
    seiten = {}
    for f in sorted(os.listdir(f"{B}/{v}/ocr")):
        if not f.endswith(".txt"): continue
        s = int(f[1:5]); z = [l.strip() for l in open(f"{B}/{v}/ocr/{f}", encoding="utf-8") if len(l.strip()) > 2]
        if len(z) < 4: continue
        klein = sum(1 for a, b in zip(z, z[1:]) if b[:1].islower()) / max(1, len(z) - 1)
        lang = statistics.mean(len(l) for l in z)
        endp = sum(1 for l in z if l[-1] in ",.!?;:—…") / len(z)   # verse lines mostly end in punctuation
        toc = sum(1 for l in z if toc_zeile(l)) / len(z)
        w = WORT.findall(" ".join(z).lower()); uz = len(UZ.findall(" ".join(z).lower())) / max(1, len(w))
        grund = ("Inhaltsverzeichnis" if toc >= 0.4 else
                 "Prosa (Vorwort, Biographie, Erläuterung)" if klein >= 0.45 and endp < 0.5 else
                 "usbekisch" if uz >= 0.12 else None)
        if grund: seiten[s] = grund
    n = max(int(f[1:5]) for f in os.listdir(f"{B}/{v}/ocr") if f.endswith(".txt"))
    # prose in the middle of a volume may be prose poetry: only front and back matter go automatically
    seiten = {s: g for s, g in seiten.items() if g == "Inhaltsverzeichnis" or s <= 0.12 * n or s >= 0.9 * n}
    alle[v] = seiten
    alt = {c["s"] for c in korr.get(v, []) if c["a"] == "seite_weg"}
    korr.setdefault(v, []).extend({"s": s, "a": "seite_weg", "grund": g + " (automatisch, Stichprobe am Bild)"}
                                  for s, g in sorted(seiten.items()) if s not in alt)
    print(v[:45], len(seiten), sorted(seiten)[:12], "…" if len(seiten) > 12 else "")
json.dump(korr, open(KORR, "w"), ensure_ascii=False, indent=1)
