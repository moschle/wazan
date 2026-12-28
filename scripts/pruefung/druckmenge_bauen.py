"""druckmenge_bauen.py PARSTRANSLIT GANJOOR BAENDE [ALLE.tsv] -- build the unseen comparison set data/goldmenge_drucke/.

Tajik-Cyrillic hemistichs of poets that the learning material does not contain, read from the text layer of
printed Tajik editions (the volumes in BAND, PDFs from kitobkhon.net put into the folder BAENDE; pdftotext
of poppler must be installed). Each line is looked up in the open Ganjoor export, which names the metre of
the poem. Unlike goldmenge_bauen.py no Persian spelling of the line is at hand; both scripts are reduced to
a consonant skeleton instead (geruest_kyr, geruest_fa): vowels, glides, h, ʿayn and hamza are dropped and
the Arabic letters that Tajik writes alike are merged, so the same words give the same key in both scripts.

Left out, so that the set is for measuring only (do not tune rules on it):
  - every poet with at least LERN_AB lines in ParsTranslit (the source of the gold set, of the learned
    matching and of the vowel-length lexicon), and every single Ganjoor poem with a line there;
  - poets whose works are still protected (GESCHUETZT);
  - poets with fewer than MIN_DICHTER lines in a volume (quotations in prefaces and notes).

Written (tab-separated, UTF-8, sorted, the same output for the same inputs; columns as in data/goldmenge):
  halbverse.tsv  stratified sample: at most PRO_MASS per metre, PRO_DICHTER_MASS per poet and metre,
                 PRO_GEDICHT per poem
  gedichte.tsv   pseudo-poems of 8 hemistichs that follow each other in the volume and in the Ganjoor poem,
                 at most PRO_MASS_G per metre, one per poem
  quellen.json   volumes (address, SHA-256), commits, counts
Poems listed in data/goldmenge_drucke/etikett_zweifel.tsv are left out: there the Ganjoor label does not
belong to the text (see druckmenge_etiketten.py, which writes that list from all usable lines; a fifth
argument ALLE.tsv makes this script write those lines, before the list is applied).
Measure with: python scripts/pruefung/goldmenge_pruefen.py --menge data/goldmenge_drucke"""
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

import goldmenge_bauen as gb

W = Path(__file__).resolve().parent.parent.parent
AUS = W / "data" / "goldmenge_drucke"
ADRESSE = "https://kitobkhon.net/storage/books/"
# file at kitobkhon.net -> volume
BAND = {
    "kitobkhon-net-ashori_hamasroni_rudaki_.pdf": "Ашъори ҳамасрони Рӯдакӣ (Ахтарони адаб 2)",
    "kitobkhon-net-dar_partavi_hurshed_16.pdf": "Дар партави хуршед (Ахтарони адаб 16)",
    "kitobkhon-net-ashori_sanoii_ghaznavi_17.pdf": "Саноӣ, Мунтахаби ашъор (Ахтарони адаб 17)",
    "kitobkhon-net-ghazaliyot-muntakhabi-ashori-shoiro.pdf": "Анварӣ, Ғазалиёт ва дигарон (Ахтарони адаб 18)",
    "kitobkhon-net-mantik_ut_tayr_va_asrornoma22.pdf": "Аттор, Мантиқу-т-тайр ва Асрорнома (Ахтарони адаб 22)",
    "kitobkhon-net-ahtaroni-adab-26.pdf": "Хусрави Деҳлавӣ, Ғазалиёт (Ахтарони адаб 26)",
    "kitobkhon-net-1.-ahtaroni-adab-28.pdf": "Носири Бухороӣ, Убайди Зоконӣ (Ахтарони адаб 28)",
    "kitobkhon-net-1.-ahtaroni-adab-32.pdf": "Ҳилолӣ, Девон (Ахтарони адаб 32)",
    "kitobkhon-net-1.-ahtaroni-adab-34.pdf": "Соиб, Девон (Ахтарони адаб 34)",
    "kitobkhon-net-1.-ahtaroni-adab-36.pdf": "Чаҳорбоғи ғазал (Ахтарони адаб 36)",
    "kitobkhon-net-1.-ahtaroni-adab-42.pdf": "Иқбол, Халилӣ, Нодирпур (Ахтарони адаб 42)",
    "kitobkhon-net-kulliyoti-muhammad-ikboli-lohuri.pdf": "Иқбол, Куллиёт (Паёми ошно 2008)",
}
GESCHUETZT = {"khalili", "shahriar", "rahi", "sepehri"}
LERN_AB, MIN_DICHTER = 100, 50
PRO_MASS, PRO_DICHTER_MASS, PRO_GEDICHT, PRO_MASS_G = 150, 40, 3, 12

ALT = str.maketrans("ѓїќўњљЃЇЌЎЊЉ", "ғӣқӯҳҷҒӢҚӮҲҶ")  # legacy code points of older Tajik fonts
KYR = {"б": "b", "п": "p", "т": "t", "ҷ": "j", "ч": "c", "х": "x", "д": "d", "р": "r", "з": "z", "ж": "Z",
       "с": "s", "ш": "S", "ғ": "G", "ф": "f", "қ": "q", "к": "k", "г": "g", "л": "l", "м": "m", "н": "n"}
FA = {"ب": "b", "پ": "p", "ت": "t", "ط": "t", "ث": "s", "س": "s", "ص": "s", "ج": "j", "چ": "c", "خ": "x",
      "د": "d", "ذ": "z", "ز": "z", "ض": "z", "ظ": "z", "ر": "r", "ژ": "Z", "ش": "S", "غ": "G", "ف": "f",
      "ق": "q", "ک": "k", "ك": "k", "گ": "g", "ل": "l", "م": "m", "ن": "n"}
MIN_KEY, EINDEUTIG_AB = 7, 9


def _eng(s):
    return re.sub(r"(.)\1+", r"\1", s)  # tashdīd is written out in Cyrillic only


def geruest_kyr(zeile):
    return _eng("".join(KYR.get(c, "") for c in zeile.translate(ALT).lower()))


def geruest_fa(zeile):
    return _eng("".join(FA.get(c, "") for c in unicodedata.normalize("NFKC", zeile)))


def ganjoor_geruest(gj):
    """skeleton -> [(poem number, verse index)], and poem number -> (poet, address, metre label)."""
    idx, gedichte = collections.defaultdict(list), []
    for d in sorted(os.listdir(gj / "poets")):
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
                if not r or not g.get("FullUrl"):
                    continue
                verse = [v for v in g.get("Verses", []) if v.get("Position") in ("Right", "Left")]
                for i, v in enumerate(verse):
                    k = geruest_fa(v["Text"])
                    if len(k) >= MIN_KEY:
                        idx[k].append((len(gedichte), i))
                gedichte.append((d, g["FullUrl"], r))
    return idx, gedichte


def sauber(z):
    z = z.translate(ALT).strip()
    z = re.sub(r"(?<=[^\W\d])\d{1,3}\b", "", z)  # footnote numbers glued to a word
    return re.sub(r"\s+", " ", z.replace("\u00ad", "").replace("*", "")).strip()


def band_zeilen(pdf):
    """Cleaned lines of the text layer, in reading order."""
    text = subprocess.run(["pdftotext", pdf.name, "-"], cwd=pdf.parent, capture_output=True, check=True).stdout
    return [s for s in map(sauber, text.decode("utf-8", "replace").replace("\f", "\n").splitlines()) if s]


def zuordnen(zl, idx):
    """[(line number, text, poem number, verse index)]: a skeleton found in one poem only, or confirmed
    by the neighbouring line of the volume matching the neighbouring verse of the same poem."""
    hits = [idx.get(k, []) if len(k) >= MIN_KEY else [] for k in map(geruest_kyr, zl)]
    out = []
    for i, z in enumerate(zl):
        h, wahl = hits[i], None
        if not h or len(z) > 70 or any(c.isdigit() for c in z):
            continue
        if len({g for g, _ in h}) == 1 and len(geruest_kyr(z)) >= EINDEUTIG_AB:
            wahl = h[0]
        else:
            for g, v in h:
                if any(0 <= j < len(zl) and (g, v + dv) in hits[j] for j, dv in ((i - 1, -1), (i + 1, 1))):
                    wahl = (g, v)
                    break
        if wahl:
            out.append((i, z, wahl[0], wahl[1]))
    return out


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    pt, gj, baende = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    idx, gedichte = ganjoor_geruest(gj)
    # what the learning material has seen: poets with many lines in ParsTranslit, and every poem touched
    roh = pt / "data" / "raw"
    je_dichter, gesehen = collections.Counter(), set()
    for f in (roh / "stibiumghost_updated" / "poetry_parts.tsv", roh / "shahnameh" / "shahnameh.tsv",
              roh / "masnavi" / "masnavi.tsv"):
        for _, persisch in gb.zeilen(f):
            for g, _ in idx.get(geruest_fa(persisch), ()):
                gesehen.add(g)
            poeten = {gedichte[g][0] for g, _ in idx.get(geruest_fa(persisch), ())}
            if len(poeten) == 1:
                je_dichter[poeten.pop()] += 1
    lern = {d for d, n in je_dichter.items() if n >= LERN_AB}

    treffer, texte, baende_info, zugeordnet = [], set(), {}, collections.Counter()
    for datei in sorted(BAND):
        pdf = baende / datei
        zl = band_zeilen(pdf)
        zu = zuordnen(zl, idx)
        je_band = collections.Counter(gedichte[g][0] for _, _, g, _ in zu)
        n = 0
        for i, z, g, v in zu:
            d, url, r = gedichte[g]
            zugeordnet[d] += 1
            m = gb.muster(r)
            if (d in lern or d in GESCHUETZT or g in gesehen or je_band[d] < MIN_DICHTER or not m
                    or z in texte):
                continue
            texte.add(z)
            n += 1
            treffer.append({"dichter": d, "url": url, "rhythmus": r, "muster": m, "text": z,
                            "stelle": (datei, i), "vers": v})
        baende_info[datei] = {"band": BAND[datei], "adresse": ADRESSE + datei,
                              "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
                              "zeilen": len(zl), "zugeordnet": len(zu), "verwendbar": n}

    if len(sys.argv) > 4:  # all usable lines, for druckmenge_etiketten.py; the texts stay outside the repository
        with open(sys.argv[4], "w", encoding="utf-8") as f:
            f.write("dichter\tganjoor\trhythmus\tmuster\ttext\n")
            f.writelines(f"{t['dichter']}\t{t['url']}\t{t['rhythmus']}\t{t['muster']}\t{t['text']}\n" for t in treffer)
    zweifel = set()
    if (AUS / "etikett_zweifel.tsv").is_file():
        zweifel = {z.split("\t")[0] for z in
                   (AUS / "etikett_zweifel.tsv").read_text(encoding="utf-8").splitlines()[1:]}
    vor = len(treffer)
    treffer = [t for t in treffer if "https://ganjoor.net" + t["url"] not in zweifel]
    rnd = random.Random(27)
    # pseudo-poems first: 8 lines in a row in the volume that are 8 verses in a row of one Ganjoor poem
    laeufe, lauf = [], []
    for t in treffer:
        if lauf and (t["url"] != lauf[-1]["url"] or t["vers"] != lauf[-1]["vers"] + 1
                     or t["stelle"] != (lauf[-1]["stelle"][0], lauf[-1]["stelle"][1] + 1)):
            lauf = []
        lauf.append(t)
        if len(lauf) == 8:
            laeufe.append(lauf)
            lauf = []
    g_mass = collections.defaultdict(list)
    for la in laeufe:
        g_mass[la[0]["rhythmus"]].append(la)
    gedichte_aus = []
    for r in sorted(g_mass):
        ls = g_mass[r]
        rnd.shuffle(ls)
        nach_dichter = collections.defaultdict(list)
        for la in ls:
            nach_dichter[la[0]["dichter"]].append(la)
        urls, wahl, reihen = set(), [], [nach_dichter[d] for d in sorted(nach_dichter)]
        while len(wahl) < PRO_MASS_G and any(reihen):  # round-robin over poets, one run per poem
            for reihe in reihen:
                while reihe:
                    la = reihe.pop()
                    if la[0]["url"] not in urls:
                        urls.add(la[0]["url"])
                        wahl.append(la)
                        break
                if len(wahl) >= PRO_MASS_G:
                    break
        gedichte_aus += wahl
    in_gedichten = {t["text"] for la in gedichte_aus for t in la}

    nach_mass = collections.defaultdict(list)
    for t in treffer:
        if t["text"] not in in_gedichten:
            nach_mass[t["rhythmus"]].append(t)
    halb = []
    for r in sorted(nach_mass):
        ls = nach_mass[r]
        if len(ls) < 20:
            continue
        rnd.shuffle(ls)
        nach_dichter = collections.defaultdict(list)
        for t in ls:
            nach_dichter[t["dichter"]].append(t)
        je_gedicht, je_d, wahl = collections.Counter(), collections.Counter(), []
        reihen = [nach_dichter[d] for d in sorted(nach_dichter)]
        weiter = True
        while len(wahl) < PRO_MASS and weiter:
            weiter = False
            for d, reihe in zip(sorted(nach_dichter), reihen):
                while reihe and je_d[d] < PRO_DICHTER_MASS:
                    t = reihe.pop()
                    if je_gedicht[t["url"]] < PRO_GEDICHT:
                        je_gedicht[t["url"]] += 1
                        je_d[d] += 1
                        wahl.append(t)
                        weiter = True
                        break
                if len(wahl) >= PRO_MASS:
                    break
        halb += wahl

    AUS.mkdir(parents=True, exist_ok=True)
    halb.sort(key=lambda t: (t["rhythmus"], t["dichter"], t["url"], t["text"]))
    with open(AUS / "halbverse.tsv", "w", encoding="utf-8") as f:
        f.write("id\tdichter\tganjoor\trhythmus\tmuster\ttext\n")
        for i, t in enumerate(halb, 1):
            f.write(f"d{i:04d}\t{t['dichter']}\thttps://ganjoor.net{t['url']}\t{t['rhythmus']}\t{t['muster']}\t{t['text']}\n")
    gedichte_aus.sort(key=lambda la: (la[0]["rhythmus"], la[0]["url"], la[0]["text"]))
    with open(AUS / "gedichte.tsv", "w", encoding="utf-8") as f:
        f.write("gedicht\tzeile\tdichter\tganjoor\trhythmus\tmuster\ttext\n")
        for i, la in enumerate(gedichte_aus, 1):
            for j, t in enumerate(la, 1):
                f.write(f"e{i:03d}\t{j}\t{t['dichter']}\thttps://ganjoor.net{t['url']}\t{t['rhythmus']}\t{t['muster']}\t{t['text']}\n")
    sha = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(AUS.glob("*.tsv"))}
    (AUS / "quellen.json").write_text(json.dumps({
        "baende": baende_info,
        "ganjoor": {"url": "https://github.com/ganjoor/ganjoor-data", "commit": gb.commit(gj)},
        "parstranslit": {"url": "https://github.com/merchantrayyan/ParsTranslit", "commit": gb.commit(pt),
                         "zweck": "nur zum Ausschluss des Lernstoffs"},
        "ausgeschlossen": {"dichter_im_lernstoff": sorted(lern), "gedichte_im_lernstoff": len(gesehen),
                           "geschuetzt": sorted(GESCHUETZT)},
        "zugeordnete_zeilen": sum(zugeordnet.values()), "verwendbare_zeilen": len(treffer),
        "etikett_zweifel": {"gedichte": len(zweifel), "zeilen": vor - len(treffer)},
        "verwendbar_je_dichter": dict(sorted(collections.Counter(t["dichter"] for t in treffer).items())),
        "halbverse": len(halb), "halbverse_dichter": len({t["dichter"] for t in halb}),
        "halbverse_masse": len({t["rhythmus"] for t in halb}),
        "gedichte": len(gedichte_aus), "sha256": sha}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"zugeordnet {sum(zugeordnet.values())}, verwendbar {len(treffer)}; halbverse {len(halb)} "
          f"({len({t['dichter'] for t in halb})} Dichter, {len({t['rhythmus'] for t in halb})} Maße), "
          f"gedichte {len(gedichte_aus)}")


if __name__ == "__main__":
    main()
