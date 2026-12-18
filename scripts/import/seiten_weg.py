"""Aufruf: seiten_weg.py BASIS KORREKTUREN.json ORDNER ...

Marks pages of front/back matter that are not verse: prose (prefaces, biographies), tables of contents, Uzbek
sections. Writes seite_weg corrections into data/import/<basis>/korrekturen.json with a reason, and a list for checking."""
import json, os, re, sys, statistics
B, KORR = sys.argv[1], sys.argv[2]
ORDNER = sys.argv[3:]
TOC = re.compile(r"(\.\s?){4,}\s*\d*\s*$|…{2,}|\s\d{1,3}\s*$")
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
        toc = sum(1 for l in z if TOC.search(l)) / len(z)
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
