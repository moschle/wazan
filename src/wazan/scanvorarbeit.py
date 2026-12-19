"""Pre-sorting of a scanned poetry volume: scripts around the answers of the local model (ki.py).

The model looks at single pages and tends to see too many poem starts. Everything that can be
decided without it is decided here, and every claim of the model is checked:

    ohne_modell          pages without text, and plain contents pages, need no model
    kolumnentitel        lines repeated at the top of many pages are running heads, never titles
    anfaenge_pruefen     a start counts only if its title line is set apart in the typesetting
    verzeichnis_lesen    table of contents: by script where title and page number share a line,
                         from the model where the recognition split them into columns
    abgleich             every start against the table of contents; paratext zones; missing entries
    pruefliste           what a person still has to look at

A page is a dict {"seite": PDF page, "zeilen": [...], "seitenart", "anfaenge", "setzt_fort",
"verzeichnis", "pruefart"} (zeilen as from ki.zeilen_aus_tsv, the rest as from ki.seite_ordnen).
Nothing here decides what enters the corpus: the result is a check list for the import chain.
"""
from __future__ import annotations

import re
from collections import Counter
from difflib import SequenceMatcher

KYR = re.compile(r"[А-Яа-яЁёҲҳҶҷӢӣҚқҒғӮӯ]")
STERNE = re.compile(r"[\s*•✦✶☆★⁂]{3,}|\d{1,3}\.?|[IVXLC]{1,6}\.?")
KOPF_VERZEICHNIS = re.compile(r"МУНДАРИҶА|МУНДАРИЧА|ФЕҲРИСТ|ФЕХРИСТ", re.I)
EINTRAG = re.compile(r"^(?P<t>.*?[А-Яа-яЁёҲҳҶҷӢӣҚқҒғӮӯ!?»\")].*?)[\s.…·_,:;\-–—|]{2,}(?P<p>\d{1,3})\W{0,3}$")
PARATEXT = re.compile(r"^(шарҳи ҳол|сарсухан|пешгуфтор|муқаддима|пасгуфтор|хотима|аз муаллиф|аз мураттиб|"
                      r"аз ношир|ба ҷои (пеш|сар|пас)|эзоҳ|тавзеҳ|луғат|феҳрист|мундариҷа|дар бораи)", re.I)
GATTUNG = re.compile(r"^(шеърҳо|ашъор|ғазалҳо|ғазалиёт|рубоиёт|рубоиҳо|дубайтиҳо|чорпораҳо|достонҳо|достон|"
                     r"қасидаҳо|қитъаҳо|мухаммасҳо|маснавиҳо|фардҳо|сурудҳо|таронаҳо|тарҷумаҳо)$", re.I)
TEXTARTEN_OHNE_GEDICHT = {"vorwort_nachwort", "anmerkungen", "prosa"}
SEITEN_NUR_UEBERSCHRIFT = {"titelei", "bild_oder_leer"}   # a page that carries a heading and nothing else
MIN_WOERTER = 6           # fewer words with letters on a page: picture or blank, no model needed
MIN_EINTRAEGE = 5         # lines "title .... 12" from which a page is a contents page by script
MIN_SEITEN_KOPF = 3       # a top line on at least this many pages is a running head
SCHRIFT_GROSS = 1.25      # letter height against body text from which a line counts as set apart
AEHNLICH = 0.75           # similarity from which a title line and a contents entry are the same title


def _norm(t):
    return re.sub(r"[^а-яёҳҷӣқғӯ ]", "", t.lower()).strip()


def gleicher_titel(a, b):
    za, zb = re.findall(r"\d+", a), re.findall(r"\d+", b)
    if za and zb and za != zb:          # 'Шеъри 1' is not 'Шеъри 2'
        return False
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return False
    kurz, lang = sorted((a, b), key=len)
    return SequenceMatcher(None, a, b).ratio() >= AEHNLICH or (len(kurz) >= 8 and lang.startswith(kurz))


def ohne_modell(zeilen):
    """Page type that the script can tell by itself, else None; such pages skip the model:
    'bild_oder_leer' if the page carries (almost) no text, 'inhaltsverzeichnis' if most lines
    read 'title .... page number' (the script then reads the entries, see verzeichnis_lesen)."""
    woerter = [w for z in zeilen for w in z["text"].split() if len(KYR.findall(w)) >= 3]
    if len(woerter) < MIN_WOERTER:
        return "bild_oder_leer"
    eintraege = sum(1 for z in zeilen if EINTRAG.match(z["text"].strip()))
    if eintraege >= MIN_EINTRAEGE and eintraege >= 0.5 * len(zeilen):
        return "inhaltsverzeichnis"
    return None


def kolumnentitel(seiten):
    """Texts that stand as first line on several pages (page numbers ignored): running heads."""
    oben = Counter()
    for s in seiten:
        if s["zeilen"]:
            t = re.sub(r"[\d\W]+", " ", s["zeilen"][0]["text"]).strip()
            if len(t) > 3:
                oben[t] += 1
    return {t for t, n in oben.items() if n >= MIN_SEITEN_KOPF}


def ist_kolumnentitel(zeile, koepfe):
    return re.sub(r"[\d\W]+", " ", zeile["text"]).strip() in koepfe


def ist_abgesetzt(zeile, koepfe=()):
    """A line that can open a poem: capitals, larger type, asterisks or a number; never a running head."""
    t = zeile["text"].strip()
    if STERNE.fullmatch(t):
        return True
    if ist_kolumnentitel(zeile, koepfe):
        return False
    b = KYR.findall(t)
    return len(b) >= 2 and (sum(c.isupper() for c in b) / len(b) >= 0.8 or zeile["h"] >= SCHRIFT_GROSS)


def anfaenge_pruefen(seiten):
    """Keeps a reported start only if its title line, or one of the two lines above it, is set
    apart (the model often names the dedication or the first verse instead). Where the model names
    a first verse but no title line, the three lines above that verse are searched for a set-apart
    line with letters (a bare number, Arabic or Roman, may be the page number). Writes
    s["anfaenge_geprueft"] and s["anfaenge_verworfen"]; returns the running heads found."""
    koepfe = kolumnentitel(seiten)
    for s in seiten:
        gut, weg, belegt = [], [], set()
        z = s["zeilen"]
        for a in s.get("anfaenge") or []:
            t = a.get("titelzeile")
            v = a.get("erste_verszeile")
            if t:
                treffer = next((k for k in (t, t - 1, t - 2)
                                if 1 <= k <= len(z) and ist_abgesetzt(z[k - 1], koepfe)), None)
            else:
                treffer = next((k for k in (v - 1, v - 2, v - 3) if 1 <= k <= len(z)
                                and ist_abgesetzt(z[k - 1], koepfe) and not re.fullmatch(r"\W*(\d+|[IVXLC]+)\W*", z[k - 1]["text"])
                                ), None) if v else None
            if s.get("seitenart") == "gedicht" and treffer and treffer not in belegt:
                belegt.add(treffer)
                gut.append({"titelzeile": treffer, "titel": z[treffer - 1]["text"]})
            else:
                k = t or v
                weg.append({"titelzeile": t, "erste_verszeile": v,
                            "text": z[k - 1]["text"] if k and 1 <= k <= len(z) else "",
                            "grund": "Seite ist laut Modell keine Gedichtseite" if s.get("seitenart") != "gedicht"
                            else "ohne Titelzeile" if not t
                            else "Titelzeile doppelt gemeldet" if treffer else "Titelzeile nicht abgesetzt"})
        s["anfaenge_geprueft"], s["anfaenge_verworfen"] = gut, weg
    return koepfe


def verzeichnis_lesen(seiten):
    """Entries of the table of contents, [{titel, druckseite, tocseite, quelle}], plus section lines
    without page number. On each contents page the script reads lines 'title .... 12'; where that
    yields fewer entries than the model paired (columns split by the recognition), the model's
    pairs are the base. Entries of the other reading whose title the base lacks are added, so that
    no entry read by either is lost. `quelle` says which."""
    eintraege, sektionen = [], []
    for s in seiten:
        if s.get("seitenart") != "inhaltsverzeichnis":
            continue
        z = s["zeilen"]
        skript = []
        for zeile in z:
            t = zeile["text"].strip()
            if KOPF_VERZEICHNIS.search(t):
                continue
            m = EINTRAG.match(t)
            if m and len(KYR.findall(m["t"])) >= 2:
                skript.append({"titel": m["t"].strip(" .…·_-–—,"), "druckseite": int(m["p"]),
                               "tocseite": s["seite"], "quelle": "Skript"})
            elif len(KYR.findall(t)) >= 3 and not re.search(r"\d", t) and ist_abgesetzt(zeile):
                sektionen.append({"titel": t, "tocseite": s["seite"]})
        modell = [{"titel": z[e["titelzeile"] - 1]["text"].strip(" .…·_-–—,"), "druckseite": e["druckseite"],
                   "tocseite": s["seite"], "quelle": s.get("pruefart") or "lokale KI"}
                  for e in s.get("verzeichnis") or [] if 1 <= e["titelzeile"] <= len(z)]
        grund, rest = (skript, modell) if len(skript) >= len(modell) else (modell, skript)
        eintraege += grund + [e for e in rest if not any(gleicher_titel(e["titel"], g["titel"]) for g in grund)]
    return eintraege, sektionen


def seitenversatz(seiten, eintraege):
    """PDF page minus printed page. First from printed page numbers standing alone at the top or
    bottom of pages, else from titles found both in the contents and as a checked start."""
    diff = Counter()
    for s in seiten:
        z = s["zeilen"]
        for zeile in z[:1] + z[-2:]:
            m = re.fullmatch(r"\W*(\d{1,3})\W*", zeile["text"])
            if m and 0 <= s["seite"] - int(m.group(1)) < 40:
                diff[s["seite"] - int(m.group(1))] += 1
    if not diff:
        for e in eintraege:
            for s in seiten:
                if any(gleicher_titel(a["titel"], e["titel"]) for a in s.get("anfaenge_geprueft") or []):
                    diff[s["seite"] - e["druckseite"]] += 1
    return diff.most_common(1)[0][0] if diff else None


def abgleich(seiten):
    """Checks the starts (anfaenge_pruefen) and holds them against the table of contents.

    Returns {"kolumnentitel", "versatz", "eintraege", "sektionen", "zonen", "anfaenge", "zaehlung"}:
    - each entry gets pdfseite and status 'gefunden' | 'gefunden_andere_seite' (same title one page
      off: the page number in the contents is to be checked) | 'fehlt' | 'paratext' | 'ausserhalb'
      (its page was not read);
    - a paratext zone runs from an entry that names a preface, biography, notes etc. (by its
      title, because its page is prose, or because its page carries only this heading and it is
      not a genre word such as ШЕЪРҲО) to the next entry; verses quoted there are no poems;
    - each start gets status 'bestaetigt' (entry on its page) | 'ohne_eintrag' | 'paratext_zone'.
    Without a table of contents every start is 'ohne_eintrag' and "versatz" is None: such a
    volume has to be read in full, as the corpus rule demands."""
    koepfe = anfaenge_pruefen(seiten)
    eintraege, sektionen = verzeichnis_lesen(seiten)
    sektionen += [e for e in eintraege if GATTUNG.match(e["titel"].strip())]     # 'ШЕЪРҲО' is no poem
    eintraege = [e for e in eintraege if not GATTUNG.match(e["titel"].strip())]
    versatz = seitenversatz(seiten, eintraege)
    nach_seite = {s["seite"]: s for s in seiten}
    for e in eintraege:
        e["pdfseite"] = e["druckseite"] + versatz if versatz is not None else None
    geordnet = sorted((e for e in eintraege if e["pdfseite"]), key=lambda e: e["pdfseite"])
    gelesen = sorted(nach_seite)
    zonen = []
    for i, e in enumerate(geordnet):
        s = nach_seite.get(e["pdfseite"])
        art = s.get("seitenart") if s else None
        para = bool(PARATEXT.match(e["titel"].strip())) or art in TEXTARTEN_OHNE_GEDICHT or (
            art in SEITEN_NUR_UEBERSCHRIFT and not GATTUNG.match(e["titel"].strip())
            and any(gleicher_titel(zeile["text"], e["titel"]) for zeile in s["zeilen"])     # the heading stands there
            and not any(gleicher_titel(a["titel"], e["titel"]) for a in s.get("anfaenge_geprueft") or []))
        if para:
            if i + 1 < len(geordnet):
                bis = geordnet[i + 1]["pdfseite"] - 1
            elif PARATEXT.match(e["titel"].strip()) or art in TEXTARTEN_OHNE_GEDICHT:
                # last entry: an afterword or notes run on to the contents page or to the end of the volume
                bis = next((p - 1 for p in gelesen if p > e["pdfseite"]
                            and nach_seite[p].get("seitenart") == "inhaltsverzeichnis"), gelesen[-1])
            else:
                bis = e["pdfseite"]
            zonen.append({"von": e["pdfseite"], "bis": max(bis, e["pdfseite"]), "eintrag": e["titel"]})
            e["status"] = "paratext"
    anfaenge = []
    for s in seiten:
        for a in s.get("anfaenge_geprueft") or []:
            zone = next((z for z in zonen if z["von"] <= s["seite"] <= z["bis"]), None)
            # same title on the entry's page; failing that on a neighbouring page (a page number in
            # the contents that was printed or read wrongly): the title carries the match
            e = next((e for abstand in (0, 1) for e in geordnet
                      if abs(e["pdfseite"] - s["seite"]) == abstand and "anfang" not in e
                      and e.get("status") != "paratext" and gleicher_titel(a["titel"], e["titel"])), None)
            if e:
                e["anfang"], e["status"] = True, "gefunden"
                if e["pdfseite"] != s["seite"]:
                    e["status"] = "gefunden_andere_seite"
            anfaenge.append({"seite": s["seite"], "titelzeile": a["titelzeile"], "titel": a["titel"],
                             "status": "paratext_zone" if zone else "bestaetigt" if e else "ohne_eintrag",
                             **({"zone": zone["eintrag"]} if zone else {}),
                             **({"seite_laut_verzeichnis": e["pdfseite"]} if e and e["pdfseite"] != s["seite"] else {})})
    for e in eintraege:
        e.pop("anfang", None)
        if "status" not in e:
            e["status"] = "fehlt" if e["pdfseite"] in nach_seite else "ausserhalb"
    return {"kolumnentitel": sorted(koepfe), "versatz": versatz, "eintraege": eintraege, "sektionen": sektionen,
            "zonen": zonen, "anfaenge": anfaenge,
            "zaehlung": {"seiten": len(seiten),
                         "seitenarten": dict(Counter(s.get("seitenart") or "unlesbar" for s in seiten)),
                         "anfaenge": dict(Counter(a["status"] for a in anfaenge)),
                         "eintraege": dict(Counter(e["status"] for e in eintraege)),
                         "vom_modell_gemeldet_verworfen": sum(len(s.get("anfaenge_verworfen") or []) for s in seiten)}}


def pruefliste(band, befund, seiten, luecken=None):
    """Markdown list of everything a person still has to check at the page image. `luecken`:
    {"ohne_texterkennung": [pages], "ohne_antwort": [pages]}, pages the run did not cover."""
    z = befund["zaehlung"]
    arten = ", ".join(f"{k} {v}" for k, v in sorted(z["seitenarten"].items()))
    pruefarten = sorted({s["pruefart"] for s in seiten if s.get("pruefart")})
    out = [f"# Vorarbeit {band}", "",
           f"Seiten: {z['seiten']} ({arten}).",
           f"Prüfart: {'; '.join(pruefarten) or 'nur Skript'}; danach Skriptprüfung (Satz, Kolumnentitel, "
           "Inhaltsverzeichnis). Kein Mensch hat diese Angaben geprüft.",
           f"Seitenversatz (PDF-Seite minus Druckseite): {befund['versatz']}.",
           f"Kolumnentitel: {', '.join(befund['kolumnentitel']) or 'keine'}.", ""]
    if not befund["eintraege"]:
        out += ["**Kein Inhaltsverzeichnis gefunden.** Der Band ist ganz zu lesen und so zu vermerken.", ""]
    for schluessel, satz in (("ohne_texterkennung", "Seiten ohne Texterkennung (nicht untersucht)"),
                             ("ohne_antwort", "Seiten ohne gültige Antwort (Lauf abgebrochen oder Texterkennung, "
                                              "Prompt oder Modell seither geändert; nicht untersucht)")):
        if (luecken or {}).get(schluessel):
            out += [f"**{satz}:** {', '.join(str(p) for p in luecken[schluessel])}.", ""]

    def tabelle(titel, kopf, zeilen):
        if zeilen:
            out.extend([f"## {titel} ({len(zeilen)})", "", "| " + " | ".join(kopf) + " |",
                        "|" + "---|" * len(kopf)] + ["| " + " | ".join(str(x) for x in r) + " |" for r in zeilen] + [""])
    tabelle("Einträge ohne Gedichtanfang auf ihrer Seite", ["Druckseite", "PDF-Seite", "Titel", "gelesen von"],
            [(e["druckseite"], e["pdfseite"], e["titel"], e["quelle"]) for e in befund["eintraege"]
             if e["status"] == "fehlt"])
    offen = [e for e in befund["eintraege"] if e["status"] == "ausserhalb"]
    if befund["versatz"] is None:
        tabelle("Einträge ohne Zuordnung (Seitenversatz nicht bestimmbar)", ["Druckseite", "Titel", "gelesen von"],
                [(e["druckseite"], e["titel"], e["quelle"]) for e in offen])
    elif offen:
        out.extend([f"Einträge, deren Seite nicht gelesen wurde: {len(offen)} (Druckseiten "
                    f"{min(e['druckseite'] for e in offen)}–{max(e['druckseite'] for e in offen)}).", ""])
    tabelle("Seitenzahl im Verzeichnis weicht um eine Seite ab", ["PDF-Seite", "laut Verzeichnis", "Titel"],
            [(a["seite"], a["seite_laut_verzeichnis"], a["titel"]) for a in befund["anfaenge"]
             if "seite_laut_verzeichnis" in a])
    tabelle("Gedichtanfänge ohne Eintrag", ["PDF-Seite", "Zeile", "Titelzeile"],
            [(a["seite"], a["titelzeile"], a["titel"]) for a in befund["anfaenge"] if a["status"] == "ohne_eintrag"])
    tabelle("Paratext-Zonen (dort gemeldete Anfänge zählen nicht)", ["PDF-Seiten", "Eintrag", "Anfänge darin"],
            [(f"{zo['von']}–{zo['bis']}", zo["eintrag"],
              sum(1 for a in befund["anfaenge"] if a.get("zone") == zo["eintrag"])) for zo in befund["zonen"]])
    tabelle("Seiten, die das Modell nicht lesbar beantwortet hat", ["PDF-Seite"],
            [(s["seite"],) for s in seiten if s.get("seitenart") is None])
    tabelle("Vom Modell gemeldet, vom Skript verworfen", ["PDF-Seite", "Zeile", "Text der Zeile", "Grund"],
            [(s["seite"], v["titelzeile"] or v.get("erste_verszeile") or "", v.get("text", ""), v["grund"])
             for s in seiten for v in s.get("anfaenge_verworfen") or []])
    tabelle("Seiten mit wenig Text, nicht ans Modell gegeben", ["PDF-Seite", "Text"],
            [(s["seite"], " / ".join(z["text"] for z in s["zeilen"])[:120]) for s in seiten
             if s.get("seitenart") == "bild_oder_leer" and any(KYR.search(z["text"]) for z in s["zeilen"])])
    tabelle("Bestätigte Gedichtanfänge (Eintrag im Verzeichnis)", ["PDF-Seite", "Titel"],
            [(a["seite"], a["titel"]) for a in befund["anfaenge"] if a["status"] == "bestaetigt"])
    return "\n".join(out)
