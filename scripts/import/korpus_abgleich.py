"""Sucht Nachdrucke eines neuen Ordners (Basis) unter den Gedichten, die schon im Korpus stehen.

nachdrucke.py vergleicht nur Bände derselben Basis. Neue Bände wiederholen aber oft Gedichte, die aus einer
anderen Basis schon im Korpus sind (Sammelausgaben, Auswahlbände). Dieses Skript vergleicht jedes Stück der
Basis, das dort Erstbeleg ist (dubletten.json), mit den Korpusgedichten derselben Dichter:in. Schlüssel und
Schwelle wie in nachdrucke.py (Vers 1–2 und 2–3, SequenceMatcher >= 0.85).
Ausgabe: <basis>/korpus_treffer.json {ordner#nr: Gedicht-ID}; band_importieren.py trägt solche Stücke als
Beleg beim vorhandenen Gedicht ein. Welcher Druck der erste ist, ergibt sich danach aus den Jahren der Belege.
Aufruf: WAZAN_OCR_BASIS=<basis> python3 korpus_abgleich.py"""
import json, sys
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import basis
from importieren import ALLE, autor
from nachdrucke import keys

d = json.loads((basis.ROOT / "tajik_corpus" / "corpus" / "corpus.json").read_text(encoding="utf-8"))
namen = {i: {a["name"], *(a.get("name_variants") or [])} for i, a in d["authors"].items()}

def sim(a, b):
    return max(SequenceMatcher(None, x, y).ratio() for x in a for y in b)

def bloecke(ks):
    return {b for k in ks for b in (k[2:12], k[-12:-2], k[len(k) // 2:len(k) // 2 + 10])}

# Korpus nach Dichter:in, mit Blockindex
idx = defaultdict(lambda: defaultdict(list))
schl = {}
for p in d["poems"]:
    ks = keys({"lines": [z for z in p["text"].split("\n") if z.strip()]})
    if not ks:
        continue
    schl[p["id"]] = ks
    for b in bloecke(ks):
        idx[p["author_id"]][b].append(p["id"])

erst = json.loads((basis.OUT / "dubletten.json").read_text(encoding="utf-8"))
treffer, tab = {}, defaultdict(lambda: [0, 0])
for ordner in ALLE:
    f = basis.OUT / "gedichte" / f"{ordner}.jsonl"
    if not f.exists():
        continue
    name = autor(ordner)[0]
    aids = [a for a, n in namen.items() if name in n]
    for pm in map(json.loads, Path(f).read_text(encoding="utf-8").splitlines()):
        k = f"{ordner}#{pm['nr']}"
        if pm.get("uebersetzung") or erst.get(k, k) != k:
            continue
        ks = keys(pm)
        tab[ordner][0] += 1
        if not ks:
            continue
        kand = {pid for a in aids for b in bloecke(ks) for pid in idx[a].get(b, ())}
        best = max(((sim(ks, schl[pid]), pid) for pid in kand), default=(0, None))
        if best[0] >= 0.85:
            treffer[k] = best[1]
            tab[ordner][1] += 1
(basis.OUT / "korpus_treffer.json").write_text(json.dumps(treffer, ensure_ascii=False, indent=0), encoding="utf-8")
print("| Band | Erstbelege der Basis | davon schon im Korpus |")
print("|---|---|---|")
for o, (n, t) in tab.items():
    print(f"| {o} | {n} | {t} |")
print(f"| **Summe** | **{sum(v[0] for v in tab.values())}** | **{sum(v[1] for v in tab.values())}** |")
