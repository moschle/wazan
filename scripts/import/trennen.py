#!/usr/bin/python3
"""Zerlegt die OCR-Seiten (TSV) der Farzona-Baende in Gedichte.

Phase 1 – Zeilenstrom: jede Seite wird zu Ereignissen (Zeile, Titel, Trenner, Strophe, Nummer).
Phase 2 – Anker aus dem Inhaltsverzeichnis (scripts/inhaltsverzeichnis.py): feste Gedichtanfaenge.
Phase 3 – Segmentierung mit verzoegertem Trennen: ein Trenner wirkt erst an der naechsten Verszeile
  und entfaellt, wenn diese Zeile eine Fortsetzung ist (Kleinbuchstabe oder Korrektur "weiter").
Korrekturen aus der Seitenpruefung: data/ocr_farzona/korrekturen.json
  {ordner: [{"s": seite, "z": "Zeilenanfang", "a": "neu"|"weiter"|"titel"|"weg"}]}
  "z" wird normalisiert verglichen (nur Buchstaben, Praefix).
Ausgabe: data/ocr_farzona/gedichte/<ordner>.jsonl (lokal, gitignored)."""
import csv, json, re, statistics, sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from basis import OUT, seiten, flags, eingabe, hand as hand_laden  # noqa: E402  (Standard: data/ocr_farzona)
DEST = OUT / "gedichte"
KORR = eingabe("korrekturen.json")
CYRL = r"А-Яа-яЁёҒғӢӣҚқӮӯҲҳҶҷ"
WORD = re.compile(rf"[{CYRL}]{{2,}}")
W3 = re.compile(rf"[{CYRL}]{{3,}}")
TOCL = re.compile(r"(\.\s?){4,}|…{2,}")
IMPR = re.compile(r"ББК|УДК|ISBN|ІЅВК|Адади нашр|Теъдод|Супориши|Ба чоп|Ба матбаа|Ҷузъи|нусха")
# Uebersetzungsteile (Stichprobe 27.10.2026): Найсон ab S. 213 (Ли Бо, Haiku, Goethe), Себарга ab S. 236
# (Trennblatt ТАРҶУМАҲО; laut Inhaltsverzeichnis Goethe, Puschkin, Achmatowa, Jessenin, Zwetajewa, Abai bis Buchseite 424 = Bandende).
# Baende mit Titeln in Gross-/Kleinschreibung, nur an der Zentrierung erkennbar
ZENTRIERTE_TITEL = {"ФАРЗОНА_ҲАМА_ГУЛ_ҲАМА_ТАРОНА_Ҷ_1", "ФАРЗОНА_ҲАМА_ГУЛ_ҲАМА_ТАРОНА_Ҷ_2"}
# Vierzeilerbaende, deren Sternzeilen als wechselnde Kurzwoerter erkannt werden ("оса:", "яЭ СОЗ.")
KURZZEILE_TRENNT = {"ФАРЗОНА_НАЙСОН"}
UEBERSETZUNG_AB = {"ФАРЗОНА_НАЙСОН": 213, "ФАРЗОНА_СЕБАРГА": 236}
# Baende, deren am Bild abgeschriebenes Verzeichnis (toc_hand) PDF-Seiten nennt: die Ankersuche beginnt fuer jeden
# Eintrag erst auf seiner Seite, damit ein langes Poem (Doston) davor die Suche nicht ueber das Fenster hinaus traegt
TOC_SEITE_FEST = {"gulrukhsor-safieva__oinai-ruz", "gulnoz__koinot", "surush__simobi-makhbus",
                  "surush__faryodi-silsilai-khomushi", "surush__salibi-safed",
                  "surush__ishq-az-sui-khudost", "surush__sheri-man-shirin",
                  "surush__jazirai-tanhoi"}
# Reimwechsel als Gedichtgrenze nur in Ghaselbaenden ohne Titel (in Strophengedichten wechselt der Reim).
GHASEL_BAENDE = {"ФАРЗОНАИ_ХУҶАНДӢ_ДЕВОН_Панҷсад_ғазали_дилангез", "ФАРЗОНА_САД_БАРГИ_ҒАЗАЛ", "ФАРЗОНА_САДУ_ЯК_ҒАЗАЛ"}
# Andere Sammlungen (WAZAN_OCR_BASIS): Eigenschaften aus deren baende.csv
_z, _g, _u = flags()
ZENTRIERTE_TITEL |= _z
GHASEL_BAENDE |= _g
UEBERSETZUNG_AB.update(_u)

def lines_of(tsv):
    rows = {}
    with open(tsv, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if r.get("level") != "5" or not (r.get("text") or "").strip():
                continue
            k = (int(r["block_num"]), int(r["par_num"]), int(r["line_num"]))
            rows.setdefault(k, []).append((int(r["left"]), int(r["top"]), int(r["height"]), float(r["conf"]), r["text"],
                                           int(r["width"])))
    out = []
    for ws in rows.values():
        ws.sort()
        good = [w for w in ws if w[3] >= 60 and WORD.search(w[4])]
        out.append({"top": min(w[1] for w in ws), "text": " ".join(w[4] for w in ws), "n": len(ws),
                    "left": ws[0][0], "right": max(w[0] + w[5] for w in ws),
                    "good": len(good), "good3": sum(1 for w in good if W3.search(w[4])),
                    "conf": sum(w[3] for w in ws) / len(ws)})
    out.sort(key=lambda l: l["top"])
    return out

def is_title(l, rand=None):
    letters = [c for c in l["text"] if c.isalpha()]
    if len(letters) >= 3 and sum(c.isupper() for c in letters) / len(letters) > 0.8 and l["n"] <= 8:
        return True
    # zentrierte kurze Zeile ohne Satzzeichen am Ende (Titel in Gross-/Kleinschreibung, z.B. «Hama gul»)
    if rand and len(letters) >= 3 and l["n"] <= 5 and letters[0].isupper() \
            and not re.search(r"[.,!?;:…»\"]\s*$", l["text"]):
        links, rechts = rand
        breite = rechts - links
        if breite > 0 and l["left"] - links > 0.2 * breite and rechts - l["right"] > 0.2 * breite \
                and abs((l["left"] + l["right"]) / 2 - (links + rechts) / 2) < 0.08 * breite:
            return True
    return False

def norm(s):
    return re.sub(r"[^а-яёғӣқӯҳҷ]", "", s.lower())

def reim(t):
    k = norm(t)
    return k[-3:] if len(k) >= 3 else None

def neues_ghasel(prev_lines, cur_lines):
    """Neue Seite beginnt mit einem Matlaʿ auf anderen Reim als die Vorseite."""
    pv = [reim(l["text"]) for l in prev_lines if l["good3"] >= 2][-8:]
    cv = [reim(l["text"]) for l in cur_lines if l["good3"] >= 2][:2]
    if len(pv) < 4 or len(cv) < 2 or not cv[0] or cv[0] != cv[1]:
        return False
    c = Counter(x for x in pv if x)
    if not c:
        return False
    dom, n = c.most_common(1)[0]
    return n >= 3 and dom != cv[0]

def headers(cache):
    """Kolumnentitel: Text der ersten/letzten Zeilen, der auf vielen Seiten wiederkehrt."""
    c = Counter()
    for ls in cache.values():
        for k in {norm(l["text"]) for l in ls[:2] + ls[-2:] if l["good"] >= 1}:
            if len(k) >= 5:
                c[k] += 1
    return {k for k, v in c.items() if v >= max(5, 0.08 * len(cache))}

# ---------------------------------------------------------------- Phase 1
def grossschrift(t):
    """Zeile fast nur aus Grossbuchstaben (Titel, Abschnittsueberschrift), keine Fussnote."""
    b = [c for c in t if c.isalpha()]
    return len(b) >= 4 and sum(c.isupper() for c in b) >= 0.8 * len(b)

def stream(ordner, pages, toc_pages, versatz=None, weg=()):
    sd = seiten(ordner)
    cache = {p: lines_of(sd / f"p{p:04d}.tsv") for p in range(1, pages + 1)
             if (sd / f"p{p:04d}.tsv").exists()}
    head = headers(cache)
    ends = sorted(max(l["top"] for l in ls if l["good"] >= 2) for ls in cache.values() if any(l["good"] >= 2 for l in ls))
    full = ends[int(len(ends) * 0.9)] if ends else 0
    ev = []                                   # (typ, text, page)
    for p in sorted(cache):
        if p in toc_pages or p in weg:
            continue
        ls = [l for l in cache[p] if not (l["good"] >= 1 and norm(l["text"]) in head)]
        # Kolumnentitel mit OCR-Rauschen ("СЕБАРГА б", "ФАРЗОНА 25"): erste Zeile, kurz, beginnt mit einem Kopfwort
        while ls and len(ls[0]["text"].split()) <= 3 and any(
                len(k) >= 6 and norm(ls[0]["text"]).startswith(k) and len(norm(ls[0]["text"])) <= len(k) + 3 for k in head):
            ls = ls[1:]
        prev = cache.get(p - 1)
        if prev:
            pe = [l["top"] for l in prev if l["good"] >= 2]
            if pe and max(pe) < 0.85 * full:
                ev.append(("PBREAK", "", p))
            elif ordner in GHASEL_BAENDE and neues_ghasel(prev, ls):
                ev.append(("BREAK", "reim", p))
        ev.append(("PAGE", "", p))
        gaps = [b["top"] - a["top"] for a, b in zip(ls, ls[1:])]
        step = statistics.median(gaps) if gaps else 0
        vz = [l for l in ls if l["good"] >= 2]
        rand = (min(l["left"] for l in vz), max(l["right"] for l in vz)) \
            if len(vz) >= 4 and ordner in ZENTRIERTE_TITEL else None
        prev_top = None
        for i, l in enumerate(ls):
            t = l["text"].strip()
            if re.fullmatch(r"[\d\s\-–—•.)(]+", t):
                num = int(re.sub(r"\D", "", t) or -1)
                seitenzahl = versatz is not None and abs(num - (p - versatz)) <= 1
                if not seitenzahl and i < len(ls) - 1:
                    ev.append(("NUM", str(num), p))
                prev_top = None
                continue
            if (IMPR.search(t) and re.search(r"\d", t)) or (TOCL.search(t) and re.search(r"\d\W*$", t) and l["n"] > 3):   # Punktreihe ohne Seitenzahl = Versende
                continue
            if re.match(rf"^\s*[1-9¹²³*!|]\s*[{CYRL}]", t) and len(W3.findall(t)) >= 2 and prev_top is not None and step and \
                    l["top"] - prev_top > 2.5 * step and not grossschrift(t):   # "1 БӮИ НОН": Abschnittstitel
                break                                  # Fussnote: Rest der Seite verwerfen
            if re.match(r"^\s*\S?\s*([хХxX*жЖ]\s*){2,3}\W*$", t) or re.match(r"^\s*[«»]\s*[хХxX][еЕe]?\s*$", t) \
                    or (re.fullmatch(r"[\s*жЖхХоОеЕйxX.«»]+", t) and 2 <= len(re.sub(r"[\s.*«»]", "", t)) <= 5):
                ev.append(("BREAK", "sterne", p)); prev_top = None; continue   # * * * als "3 хх"
            if ordner in KURZZEILE_TRENNT and l["n"] <= 2 and len(re.findall(rf"[{CYRL}]", t)) <= 6:
                ev.append(("BREAK", "sterne", p)); prev_top = None; continue   # Vierzeilerband: Kurzzeile = Zierstern
            if re.match(r"^\s*[-—–]", t) and re.search(r"[-—–]{2,}\s*$|»\s*[-—–]", t) and l["good3"] <= 1:
                continue                           # Fusszierleiste mit Seitenzahl: still verwerfen
            if re.search(rf"[{CYRL}]{{18,}}", t) and l["good3"] <= 1:
                ev.append(("BREAK", "ornament", p)); prev_top = None; continue   # OCR einer Zierleiste
            w3 = W3.findall(t)
            verslike = (len(w3) >= 2 and len(WORD.findall(t)) >= 0.6 * l["n"]) or \
                bool(re.search(rf"[{CYRL}]{{3,}}[!?.,:»]", t))
            noise = (not verslike and l["good3"] == 0 and (l["good"] == 0 or (l["n"] <= 3 and l["conf"] < 55))) \
                or (l["n"] <= 3 and l["good3"] == 0 and re.search(r"\d", t))
            if ordner in GHASEL_BAENDE and i == 0 and l["n"] <= 3:
                noise = True                       # Ornament mit Ghaselnummer ueber dem Text
            if noise:
                ev.append(("BREAK", "ornament", p)); prev_top = None; continue
            if is_title(l, rand):
                if l["good3"] >= 1 and l["conf"] >= 60:
                    ev.append(("TITLE", t, p)); prev_top = l["top"]
                else:
                    ev.append(("BREAK", "ornament", p)); prev_top = None
                continue
            if prev_top is not None and step and l["top"] - prev_top > 3.0 * step:
                ev.append(("BREAK", "abstand", p))
            elif prev_top is not None and step and l["top"] - prev_top > 1.7 * step:
                ev.append(("STANZA", "", p))
            ev.append(("LINE", t, p)); prev_top = l["top"]
    return ev

# ---------------------------------------------------------------- Phase 2
def anchor(ev, toc, window=600, nur_block=False, seite_fest=False):
    # nur_block: Anker nur an Blockanfaengen (Titelzeile oder erste Zeile nach Seiten-/Strophen-/Ornamentgrenze)
    cand = [i for i, e in enumerate(ev) if e[0] == "TITLE" or (e[0] == "LINE" and (
        not nur_block or i == 0 or ev[i - 1][0] != "LINE"))]
    keys = {i: norm(ev[i][1]) for i in cand}
    hits, pos = {}, 0
    for e in toc:
        k = norm(e["titel"])
        if len(k) < 5:
            continue
        best, bi = 0.0, None
        ab = pos
        if seite_fest and str(e.get("seite", "")).isdigit():   # Verzeichnisseite = PDF-Seite (TOC_SEITE_FEST):
            ab = max(pos, next((i for i in cand if ev[i][2] >= int(e["seite"]) - 1), pos))   # Suche ab dort
        start = next((j for j, i in enumerate(cand) if i >= ab), len(cand))
        for i in cand[start:start + window]:
            s = keys[i][:len(k) + 4]
            if not s:
                continue
            r = SequenceMatcher(None, k, s).ratio()
            if r > best:
                best, bi = r, i
                if r > 0.95:
                    break
        if bi is not None and best >= 0.78:
            hits[bi] = e
            pos = bi + 1
    return hits

# ---------------------------------------------------------------- Phase 3
def passt(x, z):
    """Zeile x beginnt mit dem Zeilenanfang z; ohne Buchstaben (Fussnotenzeichen, Seitenzahl) nur die ganze Zeile."""
    return norm(x).startswith(norm(z)) if norm(z) else x.strip() == z.strip()

def korrektur(korr, p, t, used):
    """Korrektur fuer Zeile t auf Seite p (unscharf ueber die ersten 18 Buchstaben); jede nur einmal."""
    k = norm(t)[:18]
    for j, c in enumerate(korr):
        if j in used or c["s"] != p or not c.get("z"):
            continue
        z = norm(c["z"])[:18]
        if not z:
            if t.strip() == c["z"].strip():
                used.add(j)
                return c
            continue
        if k.startswith(z) or (len(z) >= 8 and SequenceMatcher(None, z, k[:len(z)]).ratio() >= 0.8):
            used.add(j)
            return c
    return None

def segment(ev, hits, korr, vierzeiler=False):
    poems, cur, title, tpage = [], [], None, None
    pending, anchored, num, von_hand = False, False, None, False
    pend_num, hart = None, False
    used = set()
    neu_seite = {c["s"] for c in korr if c["a"] == "neu_seite"}
    neu_seite_done = set()
    rest_weg = set()
    def flush():
        nonlocal cur, title, tpage, anchored, num, von_hand
        body = list(cur)
        while body and body[-1][0] == "":
            body.pop()
        verse = [x for x in body if x[0]]
        if len(verse) >= 2 or (verse and title):
            avg = sum(len(x[0].split()) for x in verse) / len(verse)
            poems.append({"title": title, "lines": [x[0] for x in body], "lpages": [x[1] for x in body],
                          "page": tpage or verse[0][1], "prosa": avg > 11, "anker": anchored, "nummer": num,
                          "von_hand": von_hand})
        cur, title, tpage, anchored, num, von_hand = [], None, None, False, None, False
    for i, (typ, t, p) in enumerate(ev):
        if typ == "PAGE":
            n_v = len([x for x in cur if x[0]])
            if vierzeiler and n_v >= 4 and n_v % 4 == 0:
                pending = True
            continue
        if typ in ("BREAK", "PBREAK"):
            pending = pending or bool(cur)
            continue
        if typ == "NUM":
            pending = pending or bool(cur)
            hart = hart or bool(cur)
            pend_num = int(t)
            continue
        if typ == "STANZA":
            if cur and not pending:
                cur.append(("", p))
            continue
        if p in rest_weg:
            continue
        c = korrektur(korr, p, t, used)
        a = c["a"] if c else None
        if a == "ab_weg":
            rest_weg.add(p)
            continue
        if a == "weg":
            continue
        if a == "neu_seite":
            a = None
        if typ == "TITLE" and a == "vers":
            typ = "LINE"
        elif typ == "TITLE" or a == "titel":
            if cur:
                flush()
            elif von_hand and a != "neu":   # weitere Zeile eines von Hand gesetzten (mehrzeiligen) Titels
                continue
            title, tpage, pending = t, p, False
            anchored = i in hits
            if a == "neu":                   # von Hand gesetzter Anfang auf einer Titelzeile
                anchored = von_hand = True
                title = c.get("titel") or t
            elif a == "titel" and c.get("titel"):
                title = c["titel"]
            continue
        # LINE
        first = next((c for c in t if c.isalpha()), "")
        seitenanfang = p in neu_seite and p not in neu_seite_done
        if seitenanfang:
            neu_seite_done.add(p)
        weiter = a in ("weiter", "vers") or (first.islower() and i not in hits and a != "neu" and not seitenanfang
                                             and not hart)
        neu = a == "neu" or (i in hits and a not in ("weiter", "vers")) or seitenanfang
        if cur and (neu or (pending and not weiter)):
            keep_title = title if not [x for x in cur if x[0]] else None
            flush()
            if keep_title:
                title = keep_title
            num = pend_num
        elif not cur and pend_num is not None:
            num = pend_num
        pend_num, hart = None, False
        if c and c.get("titel"):
            title, tpage = c["titel"], p
        if i in hits or a == "neu":          # Korrektur "neu": von Hand gesetzter Gedichtanfang
            anchored = True
        if a == "neu":
            von_hand = True
        pending = False
        if not cur and tpage is None:
            tpage = p
        cur.append((t, p))
    flush()
    return poems

def epigraphe(poems):
    """Ghaselbaende: Bloecke unter 4 Versen sind Epigraph/Widmung des folgenden Ghasels."""
    out, vor = [], None
    for pm in poems:
        n = len([x for x in pm["lines"] if x])
        if vor is not None:
            pm["lines"] = vor["lines"] + pm["lines"]
            pm["lpages"] = vor["lpages"] + pm["lpages"]
            pm["page"] = min(pm["page"], vor["page"])
            pm["title"] = pm["title"] or vor["title"]
            vor = None
            n = len([x for x in pm["lines"] if x])
        if n < 4 and not pm["anker"]:
            vor = pm
            continue
        out.append(pm)
    if vor is not None and out:
        out[-1]["lines"] += vor["lines"]; out[-1]["lpages"] += vor["lpages"]
    return out

def titel_aus_toc(poems, entries):
    """Baende mit Titeln in Gross-/Kleinschreibung (Spalte titel_aus_toc in baende.csv):
    steht die erste Zeile eines titellosen Gedichts im Inhaltsverzeichnis, ist sie der Titel."""
    keys = [norm(e["titel"]) for e in entries if len(norm(e["titel"])) >= 3]
    for pm in poems:
        if pm["title"] or not pm["lines"]:
            continue
        k = norm(pm["lines"][0])
        if k and len(pm["lines"][0].split()) <= 6 and any(
                SequenceMatcher(None, k, e).ratio() >= 0.75 for e in keys):
            pm["title"] = pm["lines"][0].strip()
            pm["lines"], pm["lpages"] = pm["lines"][1:], pm["lpages"][1:]
            while pm["lines"] and not pm["lines"][0]:
                pm["lines"], pm["lpages"] = pm["lines"][1:], pm["lpages"][1:]
    return poems

def datum_nach_gedicht(poems):
    """Baende, in denen unter jedem Gedicht das Jahr steht (Spalte datum_nach_gedicht):
    ein als Nummer erkanntes Jahr gehoert zum vorigen Gedicht, nicht zum folgenden.
    Steht davor eine Ortszeile ("Москва.", "Чолпон- Ота.", "Сиэтл. ( Амрико )"), wird sie als
    Entstehungsort vermerkt (pm["ort"]) und aus dem Verstext genommen."""
    for a, b in zip(poems, poems[1:]):
        n = b.get("nummer")
        if n is not None and 1900 <= n <= 2030:
            a["datum"] = n
            b["nummer"] = None
            while a["lines"] and not a["lines"][-1]:
                a["lines"], a["lpages"] = a["lines"][:-1], a["lpages"][:-1]
            z = a["lines"][-1].strip() if a["lines"] else ""
            if ORTSZEILE.fullmatch(z) and (z[-1] in ".)" or " " not in z or re.search(r"\w\s*[-–]\s*\w", z)):
                a["ort"] = a["lines"][-1].strip()
                a["lines"], a["lpages"] = a["lines"][:-1], a["lpages"][:-1]
    return poems

# Ortszeile unter einem Gedicht: nur grossgeschriebene Namen mit Punkt, Bindestrich, Klammerzusatz
ORTSZEILE = re.compile(r"(?:[А-ЯЁҲҶҚҒӮӢ][^\s.,!?;:()]*\.?(?:\s*[-–—]\s*|\s+)?){1,3}(?:\(\s*[^()]+\))?\s*")

def hand_anwenden(poems, hand):
    """Handpruefung am Seitenbild (basis.hand: data/import/<basis>/hand/ plus <basis>/hand_text/):
    {"titel": {"startseite": "Titel"}, "titel_ersetzen": {"TITEL": "Titel"}, "jahr": {"startseite": 1957},
     "zeilen": [{"s": seite, "z": "Zeilenanfang", "neu": "Text" | null (= streichen), "anhaengen": true}]}
    "anhaengen": die (ggf. ersetzte) Zeile wird an die vorige Verszeile gehaengt (Umbruch einer Langzeile).
    Jede Zeilenkorrektur wirkt genau einmal; nicht gefundene werden gemeldet."""
    offen = list(enumerate(hand.get("zeilen", [])))
    zeichen = hand.get("zeichen", {})            # systematische OCR-Verwechslungen, z. B. "ў" -> "ӯ"
    for pm in poems:
        for a, b in zeichen.items():
            pm["lines"] = [x.replace(a, b) for x in pm["lines"]]
        start = str(min(pm["lpages"]) if pm["lpages"] else pm["page"])
        if start in hand.get("titel", {}):
            pm["title"] = hand["titel"][start]
        elif pm.get("title") in hand.get("titel_ersetzen", {}):   # Titel in Grossbuchstaben -> Schreibung des
            pm["title"] = hand["titel_ersetzen"][pm["title"]]      # Inhaltsverzeichnisses
        if start in hand.get("jahr", {}):
            pm["datum"] = hand["jahr"][start]
        lines, pages = [], []
        for x, pg in zip(pm["lines"], pm["lpages"]):
            hit = next(((j, c) for j, c in offen if c["s"] == pg and x and passt(x, c["z"])), None)
            if hit:
                offen.remove(hit)
                c = hit[1]
                if c.get("neu") is None:
                    continue
                x = c["neu"]
                if c.get("anhaengen") and lines:
                    k = max(i for i, y in enumerate(lines) if y) if any(lines) else len(lines) - 1
                    lines[k] = lines[k].rstrip() + " " + x.strip()
                    continue
            for y in x.split("\n"):                     # Abschrift mehrerer Zeilen, "" = Strophengrenze
                lines.append(y); pages.append(pg)
        pm["lines"], pm["lpages"] = lines, pages
        pm["hand"] = True
    for _, c in offen:
        print(f"  Handkorrektur nicht gefunden: S. {c['s']} „{c['z']}“", file=sys.stderr)
    return poems

def strophen_stuecke(zeilen, n, s):
    """Reihe von n-Zeilern (Rubāʿiyāt) nach Leerzeilen teilen: eine über die Seitengrenze getrennte Strophe wird
    wieder zusammengefügt; in einer zu langen Strophe wird ein klein beginnender (umbrochener) Halbvers an die Zeile
    davor gehängt; ein Block aus mehreren Strophen ohne Leerzeile (2n, 3n Zeilen) wird geteilt. Strophen mit anderer
    Zeilenzahl bleiben ganz und werden gemeldet."""
    gruppen, cur = [], []
    for x, pg in zeilen:
        if x.strip():
            cur.append((x, pg))
        elif cur:
            gruppen.append(cur)
            cur = []
    if cur:
        gruppen.append(cur)
    zus = []
    for g in gruppen:
        if zus and len(zus[-1]) < n and len(zus[-1]) + len(g) <= n + 1 and g[0][1] != zus[-1][-1][1]:
            zus[-1] = zus[-1] + g
        else:
            zus.append(g)
    out = []
    for g in zus:
        if len(g) > n and len(g) % n:      # umbrochener Halbvers (eingerueckt, klein beginnend) gehoert zur Zeile davor
            h = [g[0]]
            for x, pg in g[1:]:
                if x[:1].islower():
                    h[-1] = (h[-1][0].rstrip() + " " + x.strip(), h[-1][1])
                else:
                    h.append((x, pg))
            g = h
        if len(g) > n and len(g) % n == 0:
            out += [g[k:k + n] for k in range(0, len(g), n)]
        else:
            if len(g) != n:
                print(f"  je (Reihe S. {s}): Strophe mit {len(g)} Zeilen auf S. {g[0][1]}: {g[0][0][:40]}",
                      file=sys.stderr)
            out.append(g)
    return out


def bloecke(poems, korr):
    """Korrekturen fuer ganze Gedichte (nach der Trennung):
    {"s": von, "bis": bis, "a": "block", "titel": T}  alle Stuecke, die auf Seite von..bis beginnen, werden
        ein Gedicht (Poem in Abschnitten, z. B. Doston); die Abschnittstitel entfallen. Mit "abschnitte": jeder
        betitelte Abschnitt bleibt ein Gedicht und traegt "teil_von": T.
    {"s": seite, "a": "je", "n": 4}  das (mit "z": so betitelte) Gedicht, das auf dieser Seite beginnt, wird in Gruppen zu n Versen
        geteilt (Dubaitī-Reihe ohne Einzeltitel); jedes Stueck traegt "teil_von" (Titel der Reihe).
        Mit "strophen": true nach Leerzeilen statt nach Verszahl (strophen_stuecke).
    {"s": seite, "z": "Titel", "a": "gedicht_weg"}  ein Gedicht entfaellt (z. B. doppelt gedruckt).
    {"s": seite, "z": "Zeilenanfang", "a": "stueck_weg"}  nach "je": ein Stueck entfaellt (z. B. Bildrauschen der
        Texterkennung, das als eigene Strophe gelesen wurde)."""
    for c in (c for c in korr if c["a"] == "gedicht_weg"):
        n = len(poems)
        poems = [pm for pm in poems if not (pm["page"] == c["s"] and norm(pm.get("title") or "").startswith(norm(c["z"])))]
        if len(poems) == n:
            print(f"  gedicht_weg nicht gefunden: S. {c['s']} {c['z']}", file=sys.stderr)
    for c in (c for c in korr if c["a"] == "block"):
        teil = [pm for pm in poems if c["s"] <= pm["page"] <= c["bis"]]
        if not teil:
            print(f"  block ohne Stuecke: S. {c['s']}-{c['bis']}", file=sys.stderr)
            continue
        gruppen = []
        for pm in teil:   # "abschnitte": jeder Abschnitt mit eigenem Titel bleibt ein Gedicht (Dostons mit
            if not gruppen or (c.get("abschnitte") and pm.get("title")):   # wechselndem Versmass)
                gruppen.append([])
            gruppen[-1].append(pm)
        neue = []
        namen = [(g[0].get("title") or "").strip().capitalize() for g in gruppen]
        gezaehlt = {}
        for g in gruppen:
            ab = (g[0].get("title") or "").strip().capitalize()
            if namen.count(ab) > 1 and not re.search(r"\d", ab) and len(ab.split()) == 1:
                gezaehlt[ab] = gezaehlt.get(ab, 0) + 1          # "Боби" ohne Zahl: Abschnitte durchzaehlen
                ab += f" {gezaehlt[ab]}"
            ti = c["titel"] if (g is gruppen[0] and not (c.get("abschnitte") and len(gruppen) > 1)) \
                or not ab or norm(ab) == norm(c["titel"]) else f"{c['titel']}: {ab}"
            neu = dict(g[0], title=ti, lines=[], lpages=[])
            if c.get("abschnitte") and len(gruppen) > 1:
                neu["teil_von"] = c["titel"]          # Abschnitt eines Dostons: zaehlt einzeln, gehoert zum Ganzen
            for pm in g:
                if neu["lines"]:
                    neu["lines"].append(""); neu["lpages"].append(pm["page"])
                neu["lines"] += pm["lines"]; neu["lpages"] += pm.get("lpages") or [pm["page"]] * len(pm["lines"])
            neue.append(neu)
        i = poems.index(teil[0])
        poems = poems[:i] + neue + [pm for pm in poems[i:] if pm not in teil]
    for c in (c for c in korr if c["a"] == "seitenweise"):
        # {"s": seite, "a": "seitenweise"}: das dort beginnende Stueck (z. B. Abschnitt "Ghaselen") wird je
        # Druckseite ein Gedicht, wenn jede Seite ein eigenes Gedicht traegt (am Bild geprueft, Reimwechsel)
        pm = next((pm for pm in poems if pm["page"] == c["s"]), None)
        if not pm or not pm.get("lpages"):
            print(f"  seitenweise: kein Gedicht mit Seitenangaben auf S. {c['s']}", file=sys.stderr)
            continue
        seiten = {}
        for x, pg in zip(pm["lines"], pm["lpages"]):
            seiten.setdefault(pg, []).append(x)
        neu = []
        for pg, zz in seiten.items():
            while zz and not zz[0]: zz.pop(0)
            while zz and not zz[-1]: zz.pop()
            if zz:
                neu.append(dict(pm, title=pm["title"] if not neu and c.get("titel_behalten") else None,
                                lines=zz, lpages=[pg] * len(zz), page=pg))
        i = poems.index(pm)
        poems = poems[:i] + neu + poems[i + 1:]
    for c in (c for c in korr if c["a"] == "je"):
        pm = next((pm for pm in poems if pm["page"] == c["s"] and not pm.get("teil_von")   # mit "z": das Gedicht
                   and norm(pm.get("title") or "").startswith(norm(c.get("z") or ""))), None)   # mit diesem Titel
        if not pm:
            print(f"  je: kein Gedicht auf S. {c['s']}", file=sys.stderr)
            continue
        zeilen = list(zip(pm["lines"], pm.get("lpages") or [pm["page"]] * len(pm["lines"])))
        verse = [(x, pg) for x, pg in zeilen if x]
        if c.get("strophen"):
            stuecke = strophen_stuecke(zeilen, c["n"], c["s"])
        else:
            stuecke = [verse[k:k + c["n"]] for k in range(0, len(verse), c["n"])]
        reihe = pm.get("title") or c.get("titel") or f"Reihe S. {c['s']}"
        neu = [dict(pm, title=None, lines=[x for x, _ in st], lpages=[pg for _, pg in st], page=st[0][1],
                    teil_von=reihe) for st in stuecke]
        i = poems.index(pm)
        poems = poems[:i] + neu + poems[i + 1:]
    for c in (c for c in korr if c["a"] == "stueck_weg"):   # nach der Teilung: Stueck einer Reihe entfaellt
        n = len(poems)
        poems = [pm for pm in poems if not (pm["page"] == c["s"] and pm["lines"]
                                            and norm(pm["lines"][0]).startswith(norm(c["z"])))]
        if len(poems) == n:
            print(f"  stueck_weg nicht gefunden: S. {c['s']} {c['z']}", file=sys.stderr)
    return poems

def nach_toc_seiten(poems, entries, versatz):
    """Baende, deren Gedichte je auf einer eigenen Seite beginnen (Inhaltsverzeichnis mit Seitenzahl):
    die Grenzen kommen allein aus dem Verzeichnis (Druckseite + Versatz), der Titel auch. Ein Stueck,
    das nicht auf einer Startseite beginnt, wird an das vorige Gedicht angehaengt; ein dabei
    erkannter Scheintitel (umbrochenes Versende, zweite Titelzeile) wird gemeldet und verworfen."""
    start = {}
    for e in entries:
        if str(e.get("seite", "")).isdigit() and versatz is not None:
            start.setdefault(int(e["seite"]) + versatz, e["titel"])
    out = []
    for pm in poems:
        if pm["page"] in start and (not out or out[-1]["page"] != pm["page"]):
            pm["title"] = start[pm["page"]]
            out.append(pm)
        elif pm.get("von_hand"):    # Korrektur "neu": zweites Gedicht auf einer Seite, im Verzeichnis nicht gefuehrt
            out.append(pm)
        elif out:
            prev = out[-1]["lines"]
            if pm.get("title"):
                if pm["page"] == out[-1]["page"] and not any(prev):
                    print(f"  S. {pm['page']}: zweite Titelzeile verworfen: {pm['title']}", file=sys.stderr)
                else:   # umbrochenes Versende, das die Texterkennung gross gelesen hat
                    k = max((i for i, x in enumerate(prev) if x), default=None)
                    if k is not None:
                        prev[k] = prev[k].rstrip() + " " + pm["title"].lower()
                    print(f"  S. {pm['page']}: Scheintitel als Versende angehaengt: {pm['title']}", file=sys.stderr)
            out[-1]["lines"] += [""] + pm["lines"]
            out[-1]["lpages"] = out[-1].get("lpages", []) + [pm["page"]] + pm.get("lpages", [])
        else:
            print(f"  S. {pm['page']}: vor dem ersten Gedicht verworfen", file=sys.stderr)
    fehlt = sorted(set(start) - {pm["page"] for pm in out})
    for s in fehlt:
        print(f"  Startseite {s} ({start[s]}) ohne Gedichtanfang", file=sys.stderr)
    return out

def nur_anker(poems, korr, ab=None, entries=()):
    """Baende, in denen jedes Gedicht im Inhaltsverzeichnis steht (baende.csv: trennung_nach_toc_seiten = anker):
    ein Stueck ohne Anker (Verzeichnistitel oder Korrektur "neu") ist die Fortsetzung des vorigen Gedichts,
    z. B. nach einem Seitenumbruch oder einer Leerzeile, die die Erkennung fuer eine Gedichtgrenze hielt.
    Ausgenommen sind Stuecke in einem "block" (Reihen ohne Einzeltitel im Verzeichnis) und Uebersetzungen (ab)."""
    frei = [(c["s"], c["bis"]) for c in korr if c["a"] == "block"]
    titel = {norm(e["titel"]) for e in entries}     # Titelzeile, die der Anker verfehlt hat (Titel ueber der Korrektur)
    out = []
    for pm in poems:
        if pm["anker"] or not out or any(s <= pm["page"] <= b for s, b in frei) or (ab and pm["page"] >= ab) \
                or (pm.get("title") and norm(pm["title"]) in titel):
            out.append(pm)
            continue
        if pm.get("title"):      # Scheintitel (gross gesetztes Versende, Stempel): als Zeile behalten und melden
            print(f"  S. {pm['page']}: Titel ohne Anker als Zeile angehaengt: {pm['title']}", file=sys.stderr)
            pm["lines"] = [pm["title"]] + pm["lines"]
            pm["lpages"] = [pm["page"]] + pm.get("lpages", [])
        out[-1]["lines"] += [""] + pm["lines"]
        out[-1]["lpages"] = out[-1].get("lpages", []) + [pm["page"]] + pm.get("lpages", [])
    return out

def ergaenzen(poems, hand):
    """Seiten, die im Scan fehlen, aus einer anderen Ausgabe ergaenzen (am Seitenbild und Inhaltsverzeichnis belegt).
    hand/<ordner>.json: "ergaenzt": [{"id", "art": "gedicht" | "fortsetzung", "s": PDF-Seite, "titel", "z": Zeilenanfang
    (fortsetzung: erste Zeile des angerissenen Gedichts), "luecke": "Druckseiten ...", "quelle": "Band, Jahr, Seite"}].
    Der Verstext steht lokal in hand_text/<ordner>.json unter "ergaenzt_text": {id: Text}; fehlt er, bleibt die Luecke
    (mit Meldung). Jedes ergaenzte Gedicht traegt "ergaenzt" mit Luecke und Quelle bis ins Korpus."""
    texte = hand.get("ergaenzt_text", {})
    for e in hand.get("ergaenzt", []):
        text = texte.get(e["id"])
        if text is None:
            print(f"  Ergänzung ohne Text (lokal fehlt hand_text): {e['id']} {e.get('titel', '')}", file=sys.stderr)
            continue
        neu = text.strip("\n").split("\n")
        info = {k: e[k] for k in ("art", "luecke", "quelle") if k in e}
        if e["art"] == "fortsetzung":
            pm = next((pm for pm in poems if pm["page"] == e["s"] and pm["lines"]
                       and passt(next(x for x in pm["lines"] if x), e["z"])), None)
            if pm is None:
                print(f"  Ergänzung: angerissenes Gedicht nicht gefunden: S. {e['s']} „{e['z']}“", file=sys.stderr)
                continue
            pm["lines"] += [""] + neu
            pm["lpages"] += [pm["lpages"][-1]] * (len(neu) + 1)
            pm["ergaenzt"] = info
        else:
            pm = {"title": e.get("titel"), "lines": neu, "lpages": [e["s"]] * len(neu), "page": e["s"], "prosa": False,
                  "anker": False, "nummer": None, "von_hand": True, "hand": True, "ergaenzt": info}
            k = max((i + 1 for i, q in enumerate(poems) if q["page"] <= e["s"]), default=0)
            poems.insert(k, pm)
    return poems

def load_korr():
    return json.load(open(KORR, encoding="utf-8")) if KORR.exists() else {}

def split_band(r, korr_all=None):
    korr_all = korr_all if korr_all is not None else load_korr()
    tf = OUT / "toc" / f"{r['ordner']}.json"
    toc = json.load(open(tf, encoding="utf-8")) if tf.exists() else {"eintraege": []}
    entries = [e for e in toc["eintraege"] if not e.get("sektion")]
    toc_pages = {e["tocseite"] for e in toc["eintraege"]}
    hand = eingabe(f"toc_hand/{r['ordner']}.txt")     # am Bild abgeschriebenes Verzeichnis ersetzt das OCR-Verzeichnis
    if hand.exists():
        entries = [{"titel": l.split("|", 1)[1], "seite": l.split("|", 1)[0]}
                   for l in hand.read_text(encoding="utf-8").splitlines() if "|" in l]
    korr = korr_all.get(r["ordner"], [])
    weg = {c["s"] for c in korr if c["a"] == "seite_weg"}
    ev = stream(r["ordner"], int(r["seiten"]), toc_pages, toc.get("versatz"), weg)
    hits = anchor(ev, entries, nur_block=hand.exists(), seite_fest=r["ordner"] in TOC_SEITE_FEST)
    poems = [pm for pm in segment(ev, hits, korr) if not pm["prosa"]]
    med = statistics.median(len([x for x in pm["lines"] if x]) for pm in poems) if poems else 0
    if med == 4:
        poems = [pm for pm in segment(ev, hits, korr, vierzeiler=True) if not pm["prosa"]]
    if r["ordner"] in GHASEL_BAENDE:
        poems = epigraphe(poems)
    if r.get("trennung_nach_toc_seiten") == "anker":
        poems = nur_anker(poems, korr, UEBERSETZUNG_AB.get(r["ordner"]), entries)
    if r.get("trennung_nach_toc_seiten") == "1":
        poems = nach_toc_seiten(poems, entries, toc.get("versatz"))
    if r.get("titel_aus_toc") == "1":
        poems = titel_aus_toc(poems, entries)
    if r.get("datum_nach_gedicht") == "1":
        poems = datum_nach_gedicht(poems)
    hd = hand_laden(r["ordner"])                       # am Seitenbild geprueft: Titel, Jahr, Zeilen
    if hd is not None and hd.get("zeilen_vor_bloecken"):
        # Zeilen zuerst berichtigen, wenn eine Reihe nach Strophen geteilt wird ("je" mit "strophen"):
        # sonst zerlegen unlesbare Zeilen die Strophen, bevor die Abschrift vom Seitenbild greift
        poems = hand_anwenden(poems, {"zeilen": hd.get("zeilen", []), "zeichen": hd.get("zeichen", {})})
        hd = {k: v for k, v in hd.items() if k not in ("zeilen", "zeichen")}
    if any(c["a"] in ("block", "je", "gedicht_weg", "seitenweise", "stueck_weg") for c in korr):
        poems = bloecke(poems, korr)
    if hd is not None:
        poems = hand_anwenden(poems, hd)
        poems = ergaenzen(poems, hd)
    ab = UEBERSETZUNG_AB.get(r["ordner"])
    for i, pm in enumerate(poems, 1):
        pm["nr"] = i
        pm["uebersetzung"] = bool(ab and pm["page"] >= ab)
    return poems, entries, hits

def main():
    only = sys.argv[1:] or None
    DEST.mkdir(exist_ok=True)
    korr_all = load_korr()
    with open(eingabe("baende.csv"), encoding="utf-8") as f:
        baende = [r for r in csv.DictReader(f) if not only or r["ordner"] in only]
    total = 0
    for r in baende:
        poems, entries, hits = split_band(r, korr_all)
        with open(DEST / f"{r['ordner']}.jsonl", "w", encoding="utf-8") as f:
            for pm in poems:
                f.write(json.dumps(pm, ensure_ascii=False) + "\n")
        total += len(poems)
        n_l = [len([x for x in pm["lines"] if x]) for pm in poems]
        tr = sum(1 for pm in poems if pm["uebersetzung"])
        nums = [pm["nummer"] for pm in poems if pm["nummer"] is not None]
        print(f"{r['ordner']}: {len(poems)} Gedichte (TOC {len(entries)}, Anker {len(hits)}), "
              f"Zeilen median {statistics.median(n_l) if n_l else 0}, nummeriert {len(nums)}"
              + (f", Übersetzungen {tr}" if tr else "") + f", Korrekturen {len(korr_all.get(r['ordner'], []))}")
    print("SUMME", total)

if __name__ == "__main__":
    main()
