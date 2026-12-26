"""Compares the poems of every volume in the corpus with the printed table of contents of that volume.

Aufruf: verzeichnis_abgleich.py [ORDNER …]      (ohne Ordner: alle Bände des Korpus)
        verzeichnis_abgleich.py --vor-import ORDNER …      (zerlegter Band, der noch nicht im Korpus steht)
Quelle des Verzeichnisses, in dieser Folge: data/import/<basis>/toc_hand/<ordner>.txt (am Bild abgeschrieben),
<basis>/toc/<ordner>.json (inhaltsverzeichnis.py), sonst die Verzeichnisseiten der Textschicht.
Ausgabe: data/import/verzeichnis/<ordner>.tsv (Druckseite, Eintrag, Befund, Gedicht-ID; kein Verstext) und
data/import/verzeichnis/uebersicht.tsv (je Band Einträge, Stücke, Befunde). Befunde: anfang (ein Stück beginnt mit dem
Eintrag), innen (der Eintrag steht mitten in einem Stück), druck (steht im Band, aber in keinem Stück), fehlt, abschnitt."""
import csv
import glob
import json
import os
import re
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
AUS = W / "data" / "import" / "verzeichnis"
BASEN = ["ocr_farzona", "dushanbe_neu_2026-12-17", "dushanbe_neu_2026-12-18", "dushanbe_neu_zufall_2026-12-18",
         "dushanbe_neu_zufall2_2026-12-18", "gemeinfrei_2026-12-18"]
PUNKTE = re.compile(r"(?:[.·]\s?){3,}|…+|_{4,}|(?:\s\.\s*$)")
KOPF = re.compile(r"(?i)^\W*(м\s?[уў]\s?н\s?д\s?а\s?р\s?и\s?[ҷчч]\s?а|фе[ҳх]ристи?)\W*(\d+)?\W*$")
ENDE = re.compile(r"(?i)муҳаррир|мусаҳҳе[ҳх]|мусаввир|ба матбаа|ба чоп|ISBN|ББК|супориш|адади нашр|теъдоди нашр|нашриёт|матбаа")


def norm(s):
    s = s.lower().replace("ў", "ӯ").replace("ќ", "қ").replace("ї", "ӣ").replace("њ", "ҳ").replace("ҳ", "х").replace("қ", "к")
    return re.sub(r"[^а-яё]", "", s.replace("ғ", "г").replace("ӣ", "и").replace("ӯ", "у").replace("ҷ", "ч").replace("ъ", ""))


def aehnlich(a, b):
    """a: entry, b: line or title; both normalised. Prefix comparison, because entries are cut off or go on."""
    n = min(len(a), len(b), 45)
    if n < 3 or (n < 7 and abs(len(a) - len(b)) > 2):
        return 0
    if a[:n] == b[:n]:
        return 1 if n >= 7 or len(a) == len(b) else .9
    if len(set(a[:n]) & set(b[:n])) < .6 * len(set(a[:n])):
        return 0
    return SequenceMatcher(None, a[:n], b[:n], autojunk=False).ratio()


def seiten(basis, v):
    for muster in ("ocr/*.txt", "p*.txt"):
        t = sorted(glob.glob(f"{glob.escape(str(W / 'data' / basis / v))}/{muster}"))
        if t:
            return {int(re.findall(r"\d+", os.path.basename(x))[0]): open(x, errors="ignore").read().splitlines() for x in t}
    return {}


LEIT = re.compile(r"(?:[.·]\s?){5,}|…{2,}|_{4,}|(?:[а-яӣӯғқҳҷ»!?][\s.…]+\d{1,3}\s*$)")


def verzeichnisseiten(S):
    """File pages of the printed contents: the run of pages (first 12 or last 15 %) with most leader or number lines."""
    if not S:
        return []
    ende = max(S)
    rand = [s for s in sorted(S) if s > .85 * ende or s < 13]
    n = {s: sum(bool(LEIT.search(x)) for x in S[s]) for s in rand}
    kopf = {s for s in rand if any(KOPF.match(x) for x in S[s])}
    gruppen = []
    for s in rand:
        if n[s] >= 5 or s in kopf:
            if gruppen and s - gruppen[-1][-1] <= 2:
                gruppen[-1] += list(range(gruppen[-1][-1] + 1, s + 1))
            else:
                gruppen.append([s])
    gut = [g for g in gruppen if set(g) & kopf or sum(n[s] for s in g) >= 8]
    if not gut:
        return []
    g = max(gut, key=lambda g: sum(n.get(s, 0) for s in g) + 10 * bool(set(g) & kopf))
    if sum(n.get(s, 0) for s in g) < 8 and g[-1] > .85 * ende:      # contents without leaders: up to the imprint
        for s in range(g[-1] + 1, ende + 1):
            if sum(bool(ENDE.search(x)) for x in S.get(s, [])) >= 2 or not any(x.strip() for x in S.get(s, [])):
                break
            g.append(s)
    return g


def eintraege(S):
    """[(text, printed page or None, kind)] from the pages of the contents."""
    aus = []
    for s in verzeichnisseiten(S):
        L = [x.strip() for x in S[s] if x.strip()]
        geschnitten = []
        for x in L:
            if len(geschnitten) > 2 and ENDE.search(x) and not PUNKTE.search(x):
                break
            geschnitten.append(x)
        mit = sum(bool(PUNKTE.search(x) or re.search(r"\D\s\d{1,3}$", x)) for x in geschnitten) >= .4 * len(geschnitten)
        vor = ""
        for x in geschnitten:
            if KOPF.match(x) or re.fullmatch(r"[\W\d_]+", x):
                continue
            m = re.match(r"^(\d{1,3})\s*[|.)]?\s+(.*)$", x)
            if m and not mit:
                x = m.group(2) + " " + m.group(1)
            z = re.search(r"(\d{1,3})\W*$", x)
            t = re.sub(r"[\W\d_]+$", "", re.split(r"(?:[.·]\s?){3,}|…{2,}|_{4,}", x)[0]).strip()
            if mit and not (PUNKTE.search(x) or z):
                gross = [c for c in x if c.isalpha()]
                if len(gross) > 3 and sum(c.isupper() for c in gross) > .9 * len(gross):
                    aus.append((x, None, "abschnitt"))
                    vor = ""
                else:
                    vor = (vor + " " + x).strip() if len(vor) < 60 else x
                continue
            if t or vor:
                aus.append(((vor + " " + t).strip(), int(z.group(1)) if z else None, ""))
            vor = ""
    return [e for e in aus if len(norm(e[0])) >= 3]


def verzeichnis(basis, v, S):
    hand = W / "data" / "import" / basis / "toc_hand" / f"{v}.txt"
    if hand.exists():
        e = []
        for x in hand.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*(\d*)\s*\|\s*(.*)$", x)
            if m and m.group(2).strip():
                e.append((m.group(2).strip(), int(m.group(1)) if m.group(1) else None, ""))
            elif x.strip() and not x.startswith("#") and not m:
                e.append((x.strip(), None, ""))
        return e, "Hand"
    f = W / "data" / basis / "toc" / f"{v}.json"
    if f.exists():
        e = json.loads(f.read_text(encoding="utf-8"))
        e = e if isinstance(e, list) else e.get("eintraege") or e.get("entries") or []
        e = [(x["titel"], x.get("druckseite"), "") for x in e if x.get("titel")]
        if len(e) >= 5:
            return e, "toc"
    return eintraege(S), "Textschicht"


def abgleich(v, basis, stuecke, S):
    ein, quelle = verzeichnis(basis, v, S)
    tocs = set(verzeichnisseiten(S))
    koepfe = []
    innen = []
    for pid, seite, titel, text in stuecke:
        z = [x.strip() for x in text.split("\n")] if text else []
        voll = [n for n, x in enumerate(z) if x]
        k = [titel] + [z[n] for n in voll[:3]] + ([" ".join(z[n] for n in voll[:2])] if len(voll) > 1 else [])
        koepfe.append((pid, seite, [norm(x) for x in k if x]))
        innen += [(pid, n, seite, norm(z[n])) for n in voll[3:] if len(norm(z[n])) >= 3]
    roh = [(s, norm(x)) for s, L in S.items() if s not in tocs for x in L if len(norm(x)) >= 3]
    # printed page -> file page: anchors are exact hits; the longest rising chain of them is interpolated,
    # so double pages, missing pages and inserted plates do not shift the search window
    kopfindex = defaultdict(set)
    for pid, seite, ks in koepfe:
        for k in ks:
            if seite and len(k) >= 10:
                kopfindex[k[:18]].add(seite)
    paare = sorted({(s, next(iter(kopfindex[norm(t)[:18]]))) for t, s, _ in ein if s and len(kopfindex.get(norm(t)[:18], ())) == 1})
    kette = []
    for i, (s, p) in enumerate(paare):
        vor = max((k for k in kette if k[-1][0] < s and k[-1][1] <= p), key=len, default=[])
        kette.append([*vor, (s, p)])
    anker = max(kette, key=len, default=[])

    def datei(s):
        if len(anker) < 4:
            return None
        unten = [x for x in anker if x[0] <= s][-1:] or anker[:1]
        oben = [x for x in anker if x[0] >= s][:1] or anker[-1:]
        (s1, p1), (s2, p2) = unten[0], oben[0]
        if s1 == s2:
            steig = (anker[-1][1] - anker[0][1]) / max(1, anker[-1][0] - anker[0][0])
            return p1 + (s - s1) * (1 if steig > .8 else .5)
        return p1 + (s - s1) * (p2 - p1) / (s2 - s1)

    aus, belegt = [], set()
    for t, s, art in ein:
        k = norm(t)
        soll = datei(s) if s else None
        nah = (lambda p: soll is None or p is None or abs(p - soll) <= 3)
        best = (0, None)
        for pid, seite, ks in koepfe:
            if pid in belegt or not nah(seite):
                continue
            g = max((aehnlich(k, x) for x in ks), default=0)
            if g > best[0]:
                best = (g, pid)
        if best[0] >= .8:
            belegt.add(best[1])
            aus.append([s or "", t, "anfang", best[1], ""])
            continue
        if art == "abschnitt":
            aus.append([s or "", t, "abschnitt", "", ""])
            continue
        i = max(((aehnlich(k, x), pid, n) for pid, n, seite, x in innen if soll is None or seite is None or -12 <= seite - soll <= 1),
                default=(0, None, None), key=lambda x: x[0])
        if i[0] >= (.85 if len(k) >= 8 else 1):
            aus.append([s or "", t, "innen", i[1], i[2]])
            continue
        r = max(((aehnlich(k, x), p) for p, x in roh if nah(p)), default=(0, None), key=lambda x: x[0])
        aus.append([s or "", t, "druck" if r[0] >= .85 else "fehlt", "", f"S{r[1]}" if r[0] >= .85 else ""])
    return aus, quelle, [p for p, _, _ in koepfe if p not in belegt]


def zerlegt(basis, v):
    """The pieces trennen.py made of a volume that is not in the corpus yet."""
    with open(W / "data" / basis / "gedichte" / f"{v}.jsonl", encoding="utf-8") as f:
        return [(f"#{p['nr']}", p["page"], p["title"] or "", "\n".join(p["lines"])) for p in map(json.loads, f)]


def schreibe(v, erg):
    AUS.mkdir(exist_ok=True)
    with open(AUS / f"{v}.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["druckseite", "eintrag", "befund", "gedicht", "stelle"])
        w.writerows(erg)


def vor_import(ordner):
    for v in ordner:
        basis = next(b for b in BASEN if (W / "data" / b / v).is_dir())
        erg, quelle, ohne = abgleich(v, basis, zerlegt(basis, v), seiten(basis, v))
        if erg:
            schreibe(v, erg)
        print(v, quelle if erg else "kein Verzeichnis gefunden: am Seitenbild nachsehen", len(erg), "Einträge")
        for s, t, befund, pid, stelle in erg:
            if befund not in ("anfang", "abschnitt"):
                print("", befund, s, t, pid, stelle, sep="\t")
        print("", "Stücke ohne Eintrag:", " ".join(ohne), sep="\t")


def main():
    if sys.argv[1:2] == ["--vor-import"]:
        return vor_import(sys.argv[2:])
    sys.path.insert(0, str(W / "src"))
    from wazan.corpus_core import oeffentlich
    korpus = oeffentlich(json.loads((W / "tajik_corpus/corpus/corpus.json").read_text(encoding="utf-8")))["poems"]
    je = defaultdict(list)
    werk = defaultdict(Counter)
    for p in korpus:
        v = p["contributor"].get("source_filename")
        je[v].append(p)
        werk[v][p["work_id"]] += 1
    AUS.mkdir(exist_ok=True)
    ueber = []
    for v in (sys.argv[1:] or je):
        wid = werk[v].most_common(1)[0][0]
        st = [(p["id"], p["contributor"].get("page"), p.get("title") or "", p["text"]) for p in je[v]]
        eigen = {x[0] for x in st}
        for p in korpus:
            if p["id"] not in eigen:
                st += [(p["id"], a.get("page"), a.get("title_as_given") or "", p["text"])
                       for a in p.get("attestations", []) if a["work_id"] == wid]
        basis = next((b for b in BASEN if (W / "data" / b / v).is_dir()), None)
        S = seiten(basis, v) if basis else {}
        erg, quelle, ohne = abgleich(v, basis, st, S) if basis else ([], "", [])
        n = Counter(e[2] for e in erg)
        if erg:
            schreibe(v, erg)
        z = [v, quelle if erg else "kein Verzeichnis", len(erg), len(je[v]), len(st) - len(je[v]),
             *(n[k] for k in ("anfang", "innen", "druck", "fehlt", "abschnitt")), len([i for i in ohne if i in eigen])]
        ueber.append(z)
        print(*z, sep="\t", flush=True)
    if not sys.argv[1:]:
        with open(AUS / "uebersicht.tsv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t", lineterminator="\n")
            w.writerow(["ordner", "quelle", "eintraege", "stuecke", "belege", "anfang", "innen", "druck", "fehlt", "abschnitt",
                        "stuecke_ohne_eintrag"])
            w.writerows(ueber)


if __name__ == "__main__":
    main()
