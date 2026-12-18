#!/usr/bin/env python3
"""Trennt Ajnis Anthologie „Намунаи адабиёти тоҷик“ (1926; Ausgabe Душанбе 2010, Textschicht) in Gedichte.

Die Anthologie wechselt fortlaufend zwischen Ajnis Lebensbeschreibungen (Prosa) und Gedichten. Die Textschicht
trennt beides am Satzspiegel: Prosa beginnt am linken Rand (x < 340), Verse sind eingerueckt (x 340-500),
Zwischentitel und Gattungsnamen stehen in der Mitte, Unterschriften und Quellenangaben rechtsbuendig, die
Kehrreime der Musammat-Formen weit rechts (x >= 900). Prosa wird verworfen; sie beendet das laufende Gedicht.

Verfasser: in Teil I und II der Dichter des Abschnitts („– N – NAME“), in Teil III die Unterschrift unter dem
Gedicht, sonst eine Einleitung „Аз NAME:“ davor, sonst der Verfasser des Abschnitts (namuna_verfasser.tsv).
Aufgenommen werden nur Gedichte, deren Verfasser nachweislich vor 1976 gestorben ist (dichter_todesjahre.tsv,
Spalte status beginnt mit „frei“); die uebrigen zaehlt die Ausgabe nur.

Aufruf: WAZAN_OCR_BASIS=data/gemeinfrei_2026-12-18 namuna.py
Ausgabe: <basis>/gedichte/sadriddin-ayni__namunai-adabiyoti-tojik.jsonl (ersetzt die Ausgabe von trennen.py)."""
import csv, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from basis import OUT, eingabe  # noqa: E402

ORDNER = "sadriddin-ayni__namunai-adabiyoti-tojik"
TEILE = [(24, "I"), (137, "II"), (352, "III-1"), (377, "III-2")]
ENDE = 408
MITTE = 827                      # Mitte des Satzspiegels (x 236-1418)
GATTUNG = re.compile(r"^(Ғазал|Рубоӣ|Рубоиёт|Фард|Абёт|Байт|Қитъа|Мухаммас|Мусаддас|Мусаммат|Мурабба|Қасида|Маснавӣ|"
                     r"Тарҷеъбанд|Таркиббанд|Мустазод|Назм|Китъа|Муаммо|Чистон|Таърих)\b", re.I)
KOPF = re.compile(r"^–\s?\d+\s?–$")


def zeilen(p):
    """Zeilen einer Seite aus der TSV der Textschicht: (x, x2, text)."""
    rows = list(csv.DictReader(open(OUT / ORDNER / "ocr" / f"p{p:04d}.tsv", encoding="utf-8"), delimiter="\t"))
    z = {}
    for r in rows:
        if r["text"].strip():
            z.setdefault((int(r["block_num"]), int(r["par_num"]), int(r["line_num"])), []).append(r)
    out = []
    for ws in z.values():
        x = min(int(w["left"]) for w in ws)
        x2 = max(int(w["left"]) + int(w["width"]) for w in ws)
        out.append((x, x2, " ".join(w["text"] for w in ws).strip()))
    return out


def art(x, x2, t):
    if x < 340:
        return "prosa"
    if x < 500:
        return "vers"
    if KOPF.match(t):
        return "kopf"
    if re.fullmatch(r"\d{1,2}", t):
        return "strophe"
    if re.fullmatch(r"[*\s]+", t):
        return "trenner"
    if t.endswith(":") and len(t) < 20:          # „Нақарот:“
        return "strophe"
    erst = next((c for c in t if c.isalpha()), "")
    if x >= 900 and x2 < 1395:                    # Kehrreim
        return "vers"
    if x2 >= 1395 and (x >= 700 or t.startswith("(")):   # Unterschrift, Quelle, Datum
        return "unterschrift"
    if erst.islower() and x >= 900:
        return "vers"
    if t.startswith("("):
        return "notiz"
    return "titel"


def schluessel():
    """Namensschluessel -> (Verfasser, frei?) aus namuna_verfasser.tsv."""
    k = []
    for r in csv.DictReader(open(eingabe("namuna_verfasser.tsv"), encoding="utf-8"), delimiter="\t"):
        for s in r["schluessel"].split("|"):
            if s.strip("- "):
                k.append((s, r["verfasser"], r["status"].startswith("frei")))
    return k


def finde(t, keys):
    """Erster im Text genannter Verfasser (frueheste Fundstelle)."""
    n = lambda x: x.replace("ё", "е").replace("ӣ", "и")
    t = n(t)
    treffer = [(t.find(n(s)), v, frei) for s, v, frei in keys if n(s) in t]
    return min(treffer)[1:] if treffer else None


def wortschatz():
    """Woerter des ganzen Bandes (Textschicht), um gesperrt gesetzte Namen in den Abschnittskoepfen zu heilen."""
    from collections import Counter
    w = Counter()
    for f in (OUT / ORDNER / "ocr").glob("p*.txt"):
        w.update(re.findall(r"[^\W\d_]+", f.read_text(encoding="utf-8").lower()))
    return w


def name_heilen(name, wort):
    """„ШАЙ Х АБУЛАББО С“ -> „Шайх Абулаббос“: Nachbarteile verbinden, wenn das Ganze im Band als Wort vorkommt
    und ein Teil allein nicht; dann Gross-/Kleinschreibung wie bei Namen."""
    t = re.sub(r"\s+", " ", name).strip().split(" ")
    i = 0
    while i < len(t) - 1:
        a, b = t[i], t[i + 1]
        ganz = (a + b).lower()
        teile = [x for x in re.split(r"[-,]", ganz) if x]
        na, nb = wort[a.lower().strip(",")], wort[b.lower().strip(",")]
        n = min(wort[x] for x in teile) if teile else 0
        if n and (min(na, nb) <= 2 or n > min(na, nb)):
            t[i:i + 2] = [a + b]
            continue
        i += 1
    t = [x for x in t if x not in ("–", "-")]
    out = " ".join("-".join(x[:1].upper() + x[1:].lower() for x in w.split("-")) for w in t)
    out = re.sub(r"\s*\([^)]*\d[^)]*\)\s*\d*", "", out)        # Lebensdaten in Klammern, Fussnotenzahl
    out = re.sub(r"\s*,\s*(\w)", lambda m: ", " + m.group(1).upper(), out)
    return out.strip(" ,–-")


def main():
    abschnitte = list(csv.DictReader(open(OUT / ORDNER / "dichter_todesjahre.tsv", encoding="utf-8"), delimiter="\t"))
    vorgabe = {(r["teil"], r["nr"]): r for r in csv.DictReader(
        open(eingabe("namuna_verfasser.tsv"), encoding="utf-8"), delimiter="\t") if r.get("teil")}
    keys = schluessel()
    nf = eingabe("namuna_namen.tsv")
    namen = {r["roh"]: r["name"] for r in csv.DictReader(open(nf, encoding="utf-8"), delimiter="\t")} if nf.exists() else {}
    zeilen_v = {r["verfasser"]: r for r in csv.DictReader(open(eingabe("namuna_verfasser.tsv"), encoding="utf-8"),
                                                          delimiter="\t")}
    wort = wortschatz()
    poems, cur, ab_i, sec = [], None, -1, None
    titel, warte_titel, vorher_aus, prosa = None, False, None, ""

    def neu():
        return {"title": None, "lines": [], "lpages": [], "page": None, "sig": [], "aus": None, "vorher": ""}

    def schliessen():
        nonlocal cur
        if cur and len([x for x in cur["lines"] if x]) >= 2:
            while cur["lines"] and not cur["lines"][-1]:
                cur["lines"].pop(); cur["lpages"].pop()
            cur["abschnitt"] = sec
            poems.append(cur)
        cur = None

    for p in range(TEILE[0][0], ENDE + 1):
        for x, x2, t in zeilen(p):
            a = art(x, x2, t)
            if a == "kopf":
                schliessen()
                ab_i += 1
                sec = abschnitte[ab_i]
                warte_titel, titel, vorher_aus, prosa = True, None, None, ""
                continue
            if warte_titel and a in ("titel", "vers") and t.upper() == t:
                continue                          # Name des Abschnitts (steht in dichter_todesjahre.tsv)
            warte_titel = False
            if sec is None:
                continue
            if a == "prosa":
                if cur and cur["lines"]:
                    schliessen()
                m = re.match(r"^(Назира\s+)?[Аа]з\s+(.+):$", t)
                vorher_aus = finde(m.group(2), keys) if m else vorher_aus
                prosa += " " + t
                titel = None
                continue
            buchst = [c for c in t if c.isalpha()]
            if a == "vers" and (buchst and t.upper() == t or re.match(r"^\d{4}[-–]\d{4}", t)):
                a = "titel"                       # Zwischentitel eines Teils, Zeitraum unter der Teilüberschrift
            if a == "notiz" or (a == "vers" and t.startswith("(") and t.rstrip(".").endswith(")")):
                continue
            if a == "unterschrift":
                if cur and cur["lines"]:
                    cur["sig"].append(t)
                elif poems and poems[-1]["abschnitt"] is sec:
                    poems[-1]["sig"].append(t)
                continue
            if a in ("titel", "trenner"):
                if cur and cur["lines"]:
                    schliessen()
                if a == "titel":
                    titel = t if not titel else titel + " " + t
                continue
            if a == "strophe":
                if cur and cur["lines"] and cur["lines"][-1]:
                    cur["lines"].append(""); cur["lpages"].append(p)
                continue
            # Vers
            if cur and cur["sig"]:
                schliessen()
            if cur is None:
                cur = neu()
                cur["page"], cur["title"], cur["aus"] = p, (None if titel and titel.startswith("Аз ") else titel), vorher_aus
                cur["vorher"], prosa = prosa, ""
                titel = None
            t = re.sub(r"(?:(?<=[^\W\d_])\d{1,2}(?=[\s,.;:!?»)]|$))|(?:(?<=[,.;:!?»])\d{1,2}$)", "", t)   # Fussnotenzeichen
            cur["lines"].append(t); cur["lpages"].append(p)
    schliessen()

    out, weg = [], {}
    for i, pm in enumerate(poems):
        s = pm.pop("abschnitt")
        sig = " ".join(pm.pop("sig"))
        aus = pm.pop("aus")
        vorher = pm.pop("vorher")
        v = None
        if s["teil"] in ("I", "II"):
            v = (name_heilen(s["name"], wort), s["status"].startswith("frei"))
            z = finde(vorher, [k for k in keys if not k[2]])    # Zitat eines ausgeschlossenen Dichters
            if z:
                v = (f"{z[0]} (zitiert bei {v[0]})", False)
        else:
            v = finde(sig, keys) if sig else None
            v = v or aus
            if v is None and (s["teil"], s["nr"]) in vorgabe:
                r = vorgabe[(s["teil"], s["nr"])]
                v = (r["verfasser"], r["status"].startswith("frei"))
        pm.update({"prosa": False, "anker": False, "nummer": None, "von_hand": False, "uebersetzung": False,
                   "abschnitt": f"{s['teil']} {s['nr']}", "abschnitt_zeile": abschnitte.index(s) + 2,
                   "verfasser": v[0] if v else None,
                   "unterschrift": sig or None})
        if s["teil"] in ("I", "II"):
            pm["rechte"] = {"status": "gemeinfrei", "begruendung": s["status"] + ": " + s["begruendung"], "quelle": s["quelle"]}
        elif v and v[0] in zeilen_v:
            r = zeilen_v[v[0]]
            pm["rechte"] = {"status": "gemeinfrei", "begruendung": f"{r['status']}: gest. {r['gestorben']}", "quelle": r["quelle"]}
        if not v or not v[1]:
            if "--weg" in sys.argv:
                print(f"  weg: {s['teil']} {s['nr']} S. {pm['page']} {v[0] if v else '?'}: {pm['lines'][0][:50]} | {sig[:40]}")
            key = v[0] if v else f"unbekannt ({s['teil']} {s['nr']})"
            weg[key] = weg.get(key, 0) + 1
            continue
        if pm.get("verfasser") in namen:      # ein Dichter, ein Name (namuna_namen.tsv)
            pm["verfasser_wie_gedruckt"], pm["verfasser"] = pm["verfasser"], namen[pm["verfasser"]]
        pm["nr"] = len(out) + 1
        out.append(pm)
    ziel = OUT / "gedichte" / f"{ORDNER}.jsonl"
    with open(ziel, "w", encoding="utf-8") as f:
        for pm in out:
            f.write(json.dumps(pm, ensure_ascii=False) + "\n")
    print(f"{ORDNER}: {len(out)} Gedichte aufgenommen, {sum(weg.values())} ausgeschlossen, Abschnitte {ab_i + 1}")
    for k, n in sorted(weg.items(), key=lambda x: -x[1]):
        print(f"  ausgeschlossen: {k}: {n}")


if __name__ == "__main__":
    main()
