"""goldmenge_bauen.py PARSTRANSLIT GANJOOR -- build the public gold set data/goldmenge/ (no corpus needed).

Tajik-Cyrillic hemistichs of classical poets come from ParsTranslit (Merchant & Tang 2026, MIT; clone of
https://github.com/merchantrayyan/ParsTranslit), each line with its Persian spelling. The Persian line is
looked up in the open Ganjoor export (clone of https://github.com/ganjoor/ganjoor-data, the folders
poets/<poet>; a sparse clone of the poets in DICHTER is enough), which names the metre of every poem.
The metre is written as Ganjoor gives it (afāʿīl) and turned into a long/short pattern here, so the gold
label does not depend on wazan's own catalogue.

Written (all tab-separated, UTF-8, sorted, the same output for the same inputs):
  halbverse.tsv  stratified sample of hemistichs: at most PRO_MASS per metre, spread over poets and poems
  gedichte.tsv   pseudo-poems of 8 consecutive hemistichs of one Ganjoor poem, at most PRO_MASS_G per metre
  prosa.tsv      Tajik prose (ParsTranslit prose_parts) cut into stretches of 10-12 vowels, and the same
                 stretches grouped by 8 as prose 'poems': the null model (a metre found there is a chance match)
  quellen.json   inputs, commits, counts
The Persian text is not stored; the Ganjoor address of each poem is."""
import collections
import hashlib
import json
import os
import random
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
AUS = W / "data" / "goldmenge"
DICHTER = ["ferdousi", "moulavi", "nezami", "saadi", "hafez", "bidel", "naserkhosro", "khojandi", "jami",
           "roodaki", "khayyam", "abusaeed", "attar", "sanaee", "iqbal", "babataher", "parvin", "vahshi", "saeb"]
PRO_MASS, PRO_GEDICHT, PRO_DICHTER_MASS = 60, 3, 25
PRO_MASS_G = 8
N_PROSA = 1000
VOKALE = set("аеиоуӯӣяюёэ")

# afāʿīl -> long/short (Ganjoor's spelling); فعلن is faʿilun (SSL), the reading Ganjoor uses in its labels
RUKN = {"فعولن": "SLL", "فعول": "SLS", "فعل": "SL", "فع": "L", "فاعلاتن": "LSLL", "فاعلات": "LSLS",
        "فاعلن": "LSL", "مفاعیلن": "SLLL", "مفاعیل": "SLLS", "مفاعلن": "SLSL", "فعلاتن": "SSLL",
        "فعلات": "SSLS", "فعلن": "SSL", "مفعول": "LLS", "مفعولن": "LLL", "مفتعلن": "LSSL",
        "مستفعلن": "LLSL", "مستفعلتن": "LLSSL", "متفاعلن": "SSLSL", "متفاعلتن": "SSLSSL"}


def norm(s):
    s = unicodedata.normalize("NFKC", s)
    for a, b in (("ي", "ی"), ("ك", "ک"), ("ۀ", "ه"), ("ة", "ه"), ("أ", "ا"), ("إ", "ا"), ("آ", "ا"),
                 ("ؤ", "و"), ("ئ", "ی")):
        s = s.replace(a, b)
    s = "".join(c for c in s if not unicodedata.category(c).startswith("M"))
    return re.sub(r"[^\u0621-\u06FF]", "", s).replace("ء", "")


def muster(rhythmus):
    """Long/short pattern of a Ganjoor metre label, or None if a foot is unknown."""
    fuesse = rhythmus.split("(")[0].split()
    try:
        return "".join(RUKN[f] for f in fuesse)
    except KeyError:
        return None


def sauber(pfad):
    """True if the clone has no uncommitted changes (then its commit names the input exactly)."""
    try:
        return subprocess.run(["git", "status", "--porcelain"], cwd=Path(os.path.realpath(pfad)),
                              capture_output=True, text=True, check=True).stdout.strip() == ""
    except (OSError, subprocess.CalledProcessError):
        return None


def commit(pfad):
    """HEAD of the clone at pfad; git runs inside it, the path is not an argument of the command."""
    ordner = Path(os.path.realpath(pfad))
    if not ordner.is_dir():
        return None
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ordner, capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def ganjoor_verzeichnis(gj):
    """normalised hemistich -> (poet, poem address, metre label); first poem wins (sorted walk)."""
    idx = {}
    for d in DICHTER:
        for root, dirs, files in os.walk(gj / "poets" / d):
            dirs.sort()
            for f in sorted(files):
                if not f.endswith(".json") or f in ("_cat.json", "poet.json"):
                    continue
                try:
                    g = json.loads(Path(root, f).read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                r = (g.get("Metre") or {}).get("Rhythm")
                if not r:
                    continue
                for v in g.get("Verses", []):
                    if v.get("Position") in ("Right", "Left"):
                        k = norm(v["Text"])
                        if len(k) >= 8:
                            idx.setdefault(k, (d, g["FullUrl"], r))
    return idx


def zeilen(datei):
    for z in datei.read_text(encoding="utf-8").splitlines():
        t = z.split("\t")
        if len(t) >= 2 and t[0].strip():
            yield t[0].strip(), t[1].strip()


def prosa(datei, n):
    saetze = [t for t, _ in zeilen(datei)]
    random.Random(42).shuffle(saetze)
    out = []
    for s in saetze:
        stueck, k = [], 0
        for w in re.sub(r"[^\w\s-]", "", s).split():
            if w.isdigit():
                stueck, k = [], 0
                continue
            stueck.append(w)
            k += sum(c in VOKALE for c in w.lower())
            if k >= 10:
                if k <= 12:
                    out.append(" ".join(stueck))
                stueck, k = [], 0
        if len(out) >= n:
            break
    return out[:n]


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    pt, gj = Path(sys.argv[1]), Path(sys.argv[2])
    roh = pt / "data" / "raw"
    idx = ganjoor_verzeichnis(gj)
    # every line once, in file order (consecutive lines of one poem stay together for gedichte.tsv)
    treffer, gesehen = [], set()
    quellen = (roh / "stibiumghost_updated" / "poetry_parts.tsv", roh / "shahnameh" / "shahnameh.tsv",
               roh / "masnavi" / "masnavi.tsv")
    for f in quellen:
        for nr, z in enumerate(f.read_text(encoding="utf-8").splitlines()):
            t = z.split("\t")
            if len(t) < 2 or not t[0].strip():
                continue
            tj, k = t[0].strip(), norm(t[1])
            if k in idx and tj not in gesehen:
                gesehen.add(tj)
                d, url, r = idx[k]
                m = muster(r)
                if m:
                    treffer.append({"dichter": d, "url": url, "rhythmus": r, "muster": m, "text": tj,
                                    "stelle": (f.name, nr)})
    rnd = random.Random(7)
    nach_mass = collections.defaultdict(list)
    for t in treffer:
        nach_mass[t["rhythmus"]].append(t)
    halb = []
    for r in sorted(nach_mass):
        ls = nach_mass[r]
        if len(ls) < 20:
            continue
        # spread: shuffle, then take round-robin over poets, at most PRO_GEDICHT lines per poem
        rnd.shuffle(ls)
        nach_dichter = collections.defaultdict(list)
        for t in ls:
            nach_dichter[t["dichter"]].append(t)
        je_gedicht, je_dichter, wahl = collections.Counter(), collections.Counter(), []
        reihen = [nach_dichter[d] for d in sorted(nach_dichter)]
        while len(wahl) < PRO_MASS and any(reihen):
            for reihe in reihen:
                while reihe:
                    t = reihe.pop()
                    if je_gedicht[t["url"]] < PRO_GEDICHT and je_dichter[t["dichter"]] < PRO_DICHTER_MASS:
                        je_gedicht[t["url"]] += 1
                        je_dichter[t["dichter"]] += 1
                        wahl.append(t)
                        break
                if len(wahl) >= PRO_MASS:
                    break
            if all(je_dichter[d] >= PRO_DICHTER_MASS or not nach_dichter[d] for d in nach_dichter):
                break
        halb += wahl
    # pseudo-poems: runs of 8 consecutive matched lines of one poem, not used in halbverse
    in_halb = {t["text"] for t in halb}
    laeufe, lauf = [], []
    for t in treffer:
        # a run goes on only with the next line of the same source file and the same Ganjoor poem
        if lauf and (t["url"] != lauf[-1]["url"] or t["text"] in in_halb
                     or t["stelle"] != (lauf[-1]["stelle"][0], lauf[-1]["stelle"][1] + 1)):
            lauf = []
        if t["text"] in in_halb:
            continue
        lauf.append(t)
        if len(lauf) == 8:
            laeufe.append(lauf)
            lauf = []
    g_mass = collections.defaultdict(list)
    for la in laeufe:
        g_mass[la[0]["rhythmus"]].append(la)
    gedichte = []
    for r in sorted(g_mass):
        ls = g_mass[r]
        rnd.shuffle(ls)
        urls, wahl = set(), []
        for la in ls:
            if la[0]["url"] not in urls:
                urls.add(la[0]["url"])
                wahl.append(la)
            if len(wahl) >= PRO_MASS_G:
                break
        gedichte += wahl
    pr = prosa(roh / "stibiumghost_updated" / "prose_parts.tsv", N_PROSA)

    AUS.mkdir(parents=True, exist_ok=True)
    kopf = "id\tdichter\tganjoor\trhythmus\tmuster\ttext\n"
    halb.sort(key=lambda t: (t["rhythmus"], t["dichter"], t["url"], t["text"]))
    with open(AUS / "halbverse.tsv", "w", encoding="utf-8") as f:
        f.write(kopf)
        for i, t in enumerate(halb, 1):
            f.write(f"h{i:04d}\t{t['dichter']}\thttps://ganjoor.net{t['url']}\t{t['rhythmus']}\t{t['muster']}\t{t['text']}\n")
    gedichte.sort(key=lambda la: (la[0]["rhythmus"], la[0]["url"], la[0]["text"]))
    with open(AUS / "gedichte.tsv", "w", encoding="utf-8") as f:
        f.write("gedicht\tzeile\tdichter\tganjoor\trhythmus\tmuster\ttext\n")
        for i, la in enumerate(gedichte, 1):
            for j, t in enumerate(la, 1):
                f.write(f"g{i:03d}\t{j}\t{t['dichter']}\thttps://ganjoor.net{t['url']}\t{t['rhythmus']}\t{t['muster']}\t{t['text']}\n")
    with open(AUS / "prosa.tsv", "w", encoding="utf-8") as f:
        f.write("id\ttext\n")
        for i, s in enumerate(pr, 1):
            f.write(f"p{i:04d}\t{s}\n")
    sha = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(AUS.glob("*.tsv"))}
    (AUS / "quellen.json").write_text(json.dumps({
        "parstranslit": {"url": "https://github.com/merchantrayyan/ParsTranslit", "commit": commit(pt),
                         "ohne_lokale_aenderungen": sauber(pt), "lizenz": "MIT",
                         "dateien_sha256": {f.name: hashlib.sha256(f.read_bytes()).hexdigest()
                                            for f in (*quellen, roh / "stibiumghost_updated" / "prose_parts.tsv")}},
        "ganjoor": {"url": "https://github.com/ganjoor/ganjoor-data", "commit": commit(gj),
                    "ohne_lokale_aenderungen": sauber(gj), "dichter": DICHTER},
        "zeilen_zugeordnet": len(treffer),
        "halbverse": len(halb), "gedichte": len(gedichte), "prosa": len(pr),
        "masse_halbverse": len({t['rhythmus'] for t in halb}),
        "dichter_halbverse": dict(sorted(collections.Counter(t["dichter"] for t in halb).items())),
        "sha256": sha}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(treffer)} Zeilen zugeordnet; {len(halb)} Halbverse, {len(gedichte)} Gedichte, {len(pr)} Prosastücke")


if __name__ == "__main__":
    main()
