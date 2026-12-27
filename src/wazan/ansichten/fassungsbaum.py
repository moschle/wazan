"""Versions of a poem as a horizontal tree: every printing a node, placed by its year; an edge
from the text a printing was compared with to the printing, drawn by the relation found
(unchanged reprint, revision, heavy revision, new version).

Two kinds of links make up a family: the attestations of one poem record (reprints, compared
in full, verse by verse where their wording is at hand) and the `fassungen` between poem records (versions kept as
poems of their own). Families are the connected parts of the `fassungen` links.

A printing hangs from the earlier printing whose wording is closest to it, the poem's own text first
where two are equally close: a reprint of a revised version is a reprint of the revision, not a second
revision. Where the corpus keeps the later printing as the poem's text, that text hangs from the earlier
printing, not the other way round.
"""
import html
import json

import streamlit as st

from wazan import synopse
from wazan.abgleich import dichternamen, ohne_beitext, vergleiche
from wazan.ansichten.daten import fassungskorpus, stand
from wazan import WURZEL
from wazan.corpus_core import GEAENDERT, software_version, text_hash
from wazan.i18n import prozent, t

BREITE, HOEHE, SPALTE, ZEILE = 200, 50, 295, 74
STRICH = {"wiederabdruck": ("#999", "1", ""), "ueberarbeitung": ("#000", "1.3", ""),
          "starke_ueberarbeitung": ("#000", "1.3", "6 4"), "neufassung": ("#000", "1.3", "1.5 4"),
          None: ("#bbb", "1", "2 3")}


ZEICHEN = {"geaendert": "~", "umgestellt": "↕", "entfallen": "−", "neu": "+"}


def _jahr(w):
    return w.get("publication_year") or w.get("composition_year")


def familien() -> dict:
    """poem id -> sorted tuple of the poem ids of its family (itself alone if it has no versions)."""
    return _familien(stand())


@st.cache_resource(show_spinner=False, max_entries=1)
def _familien(zeitpunkt: float) -> dict:
    d, _ = _daten()
    ids = {p["id"] for p in d.get("poems", [])}
    eltern = {i: i for i in ids}

    def wurzel(i):
        while eltern[i] != i:
            eltern[i] = eltern[eltern[i]]
            i = eltern[i]
        return i
    for p in d.get("poems", []):
        for v in p.get("fassungen") or []:
            if v.get("poem_id") in ids:
                eltern[wurzel(p["id"])] = wurzel(v["poem_id"])
    gruppen = {}
    for i in ids:
        gruppen.setdefault(wurzel(i), []).append(i)
    return {i: tuple(sorted(g)) for g in gruppen.values() for i in g}


@st.cache_resource(show_spinner=False, max_entries=1)
def _index(zeitpunkt: float):
    return {p["id"]: p for p in fassungskorpus().get("poems", [])}


def _daten():
    """The shared corpus and its poems by id (both read only)."""
    return fassungskorpus(), _index(stand())


def gedicht(pid) -> dict:
    """The poem record (read only); empty if there is none."""
    return _daten()[1].get(pid) or {}


def abweichungen(pid) -> list:
    """The published deviations of a poem's printings, for a computer without the texts: one row per passage,
    in the terms of fassungen.aenderungen. Of a passage that needs research access only the length is known."""
    d, P = _daten()
    p, W = P[pid], d.get("works", {})
    basis = p["work_id"]

    def lang(n):
        return t("words_with_access").format(n=n) if n else ""
    zeilen = []
    for a in p.get("attestations") or []:
        wid = a.get("work_id")
        if wid == basis:
            continue
        # the pairs run from the poem's own text to the printing; shown is always the earlier volume first
        gedreht = (_jahr(W.get(wid, {})) or 9999) < (_jahr(W.get(basis, {})) or 9999)
        von, nach = (wid, basis) if gedreht else (basis, wid)
        paare = [(x, y, False) for x, y in a.get("stellen") or []]
        paare += [(lang(x), lang(y), True) for x, y in a.get("stellen_gesperrt") or []]
        for x, y, gesperrt in paare:
            x, y = (y, x) if gedreht else (x, y)
            zeilen.append({"id": pid, "aid": p["author_id"], "von": von, "fassung": nach,
                           "title": a.get("title_as_given") or p.get("title", ""),
                           "author": d["authors"].get(p["author_id"], {}).get("name", "?"),
                           "band_a": W.get(von, {}).get("title", von), "jahr_a": _jahr(W.get(von, {})),
                           "band_b": W.get(nach, {}).get("title", nach), "jahr_b": _jahr(W.get(nach, {})),
                           "beziehung": a.get("beziehung"), "art": "geaendert" if x and y else "entfallen" if x else "neu",
                           "frueher": x, "spaeter": y, "gesperrt": gesperrt})
    return zeilen


def textzeugen(familie) -> dict:
    """The printings of a family whose wording is at hand: (poem id, work id) -> text."""
    _, P = _daten()
    aus = {}
    for pid in familie:
        p = P[pid]
        if p.get("text"):
            aus[(pid, p["work_id"])] = p["text"]
        for a in p.get("attestations") or []:
            if a.get("text") and a.get("work_id") != p["work_id"]:
                aus[(pid, a["work_id"])] = a["text"]
    return aus


@st.cache_data(show_spinner=False, max_entries=2000)
def vergleich(a: str, b: str, namen: tuple = ()) -> dict:
    """The relation of two texts and the number of verses changed, moved, dropped and new."""
    r = vergleiche(ohne_beitext(a, namen), ohne_beitext(b, namen))
    return {**{k: r[k] for k in ("beziehung", "geaendert", "woerter_geaendert")},
            "verse": synopse.zaehlen(synopse.gegenueberstellen(a, b, namen=namen))}


def verse_kurz(verse) -> str:
    """The same in signs for the narrow space at an edge: '~3 ↕2 −1 +2'."""
    return " ".join(ZEICHEN[k] + str(n) for k, n in (verse or {}).items() if n)


def verse_text(verse) -> str:
    """'3 geändert, 2 umgestellt' or ''."""
    return ", ".join(f"{n} {t('art_' + k)}" for k, n in (verse or {}).items() if n)


def graph(familie, genau=True):
    """Nodes {(poem id, work id): data} and edges, each {von, nach, beziehung, anteil, entschieden, verse}.

    beziehung None: the wording of the printing is not at hand, nothing was compared. genau=False keeps to
    what the corpus has stored and hangs every printing from the poem's own text (for counts over all families).
    """
    d, P = _daten()
    W = d.get("works", {})
    texte = textzeugen(familie) if genau else {}
    knoten, kanten, gesehen = {}, [], set()

    def jahr(n):
        return _jahr(W.get(n[1], {})) or 9999
    for pid in familie:
        p = P[pid]
        basis, namen = (pid, p["work_id"]), dichternamen(d, p)
        belege = {a.get("work_id"): a for a in reversed(p.get("attestations") or [])}
        for wid in sorted([p["work_id"]] + [w for w in belege if w != p["work_id"]],
                          key=lambda w: (w != p["work_id"], jahr((pid, w)), w)):
            w, n = W.get(wid, {}), (pid, wid)
            knoten[n] = {"titel": belege.get(wid, {}).get("title_as_given") or p.get("title", ""),
                         "band": w.get("title", wid), "jahr": _jahr(w), "entwurf": bool(w.get("is_draft")),
                         "basis": wid == p["work_id"], "seite": belege.get(wid, {}).get("page"),
                         "hash": text_hash(texte[n]) if n in texte else ""}
        hier = [n for n in knoten if n[0] == pid]
        for n in hier:
            # what could be its source: every earlier printing, and the poem's own text if of the same year
            frueher = [m for m in hier if m != n and (jahr(m) < jahr(n) or (m == basis and jahr(m) == jahr(n)))]
            if n != basis and n not in texte:
                # nothing to compare: the stored relation to the poem's own text, the earlier of the two first
                a = belege[n[1]]
                von, nach = (basis, n) if basis in frueher else (n, basis)
                kanten.append({"von": von, "nach": nach, "beziehung": a.get("beziehung"), "geaendert": a.get("geaendert"),
                               "entschieden": bool(a.get("entschieden")), "verse": {}})
                continue
            beste = None
            for m in sorted((m for m in frueher if m in texte), key=lambda m: (m != basis, -jahr(m), m)):
                r = vergleich(texte[m], texte[n], namen)
                if beste is None or r["woerter_geaendert"] < beste[1]["woerter_geaendert"]:
                    beste = (m, r)
            if beste is None:
                continue  # the earliest printing whose wording is at hand: nothing to hang it from
            m, r = beste
            a = belege.get((m if n == basis else n)[1], {}) if basis in (m, n) else {}
            entschieden = bool(a.get("entschieden"))
            kanten.append({"von": m, "nach": n, "beziehung": a["beziehung"] if entschieden else r["beziehung"],
                           "geaendert": r["geaendert"], "entschieden": entschieden, "verse": r["verse"]})
        for v in p.get("fassungen") or []:
            o = P.get(v.get("poem_id"))
            k = tuple(sorted((pid, v.get("poem_id"))))
            if not o or k in gesehen:
                continue
            gesehen.add(k)
            a, b = sorted((basis, (o["id"], o["work_id"])), key=lambda n: (jahr(n), n))
            verse = vergleich(texte[a], texte[b], namen)["verse"] if a in texte and b in texte else {}
            kanten.append({"von": a, "nach": b, "beziehung": v.get("beziehung"), "geaendert": v.get("geaendert"),
                           "gleich": v.get("wortuebereinstimmung"), "entschieden": bool(v.get("entschieden")), "verse": verse})
    return knoten, kanten


def anordnen(knoten, kanten):
    """Columns by year (undated at the end), rows so that a printing sits level with its source."""
    jahre = sorted({k["jahr"] for k in knoten.values() if k["jahr"]})
    spalte = {n: jahre.index(k["jahr"]) if k["jahr"] else len(jahre) for n, k in knoten.items()}
    quellen = {}
    for k in kanten:
        quellen.setdefault(k["nach"], []).append(k["von"])
    lage, belegt = {}, {}
    # A printing takes the row of its source if the row is free from the source to it, else the next
    # row that is; the row is then taken in every column the edge crosses, so no line runs through a box.
    for n in sorted(knoten, key=lambda n: (spalte[n], not knoten[n]["basis"], n)):
        qs = [q for q in quellen.get(n, []) if q in lage]
        von = min((lage[q][0] + 1 for q in qs), default=spalte[n])
        von = min(von, spalte[n])
        z = min((lage[q][1] for q in qs), default=0)
        while any(z in belegt.get(s, set()) for s in range(von, spalte[n] + 1)):
            z += 1
        for s in range(von, spalte[n] + 1):
            belegt.setdefault(s, set()).add(z)
        lage[n] = (spalte[n], z)
    return lage, jahre


def _kurz(s, n):
    s = str(s)
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def _anteil(k) -> str:
    if k.get("geaendert") is not None:
        return f"{prozent(k['geaendert'], 1)} {t('words_changed_of')}"
    return f"{prozent(k['gleich'])} {t('matching')}" if k.get("gleich") is not None else ""


def svg(familie, aktuell=(), adresse=None) -> str:
    """The tree as inline SVG.

    aktuell: the printings shown below the tree, drawn grey. adresse(art, key, **more) gives the address a
    node links to (see verweise.adresse): the poem with this printing beside the text it derives from.
    """
    knoten, kanten = graph(familie)
    lage, jahre = anordnen(knoten, kanten)
    spalten = max(s for s, _ in lage.values()) + 1
    zeilen = max(z for _, z in lage.values()) + 1
    breite, hoehe = 160 + (spalten - 1) * SPALTE + BREITE, 40 + zeilen * ZEILE

    def xy(n):
        s, z = lage[n]
        return 10 + s * SPALTE, 34 + z * ZEILE
    teile = [f"<svg class='baum' xmlns='http://www.w3.org/2000/svg' width='{breite}' height='{hoehe}' "
             f"viewBox='0 0 {breite} {hoehe}' role='img'>"]
    for s in range(spalten):
        j = jahre[s] if s < len(jahre) else "o. J."
        teile.append(f"<text x='{10 + s * SPALTE}' y='16' class='jahr'>{j}</text>")
    herkunft = {k["nach"]: k["von"] for k in kanten if k["von"][0] == k["nach"][0]}
    for k in kanten:
        a, b, rel, anteil = k["von"], k["nach"], k["beziehung"], _anteil(k)
        (x1, y1), (x2, y2) = xy(a), xy(b)
        x1, y1, y2 = x1 + BREITE, y1 + HOEHE / 2, y2 + HOEHE / 2
        farbe, staerke, muster = STRICH.get(rel, STRICH[None])
        if x2 <= x1:  # same column or earlier: a bow on the right, the label beside it
            x2 += BREITE
            bogen = max(x1, x2) + 40
            weg = f"M{x1},{y1} C{bogen},{y1} {bogen},{y2} {x2},{y2}"
            lx, ly, anker = bogen - 6, (y1 + y2) / 2 + 4, "start"
        elif y1 != y2 and x2 - x1 > SPALTE:  # over several columns: change rows after the source, then run on
            weg = f"M{x1},{y1} C{x1 + 50},{y1} {x1 + 50},{y2} {x1 + 100},{y2} L{x2},{y2}"
            lx, ly, anker = x1 + 110, y2 - 6, "start"
        else:
            mx = (x1 + x2) / 2
            weg = f"M{x1},{y1} C{mx},{y1} {mx},{y2} {x2},{y2}"
            lx, ly, anker = (x1 + x2) / 2, (y1 + y2) / 2 - 6, "middle"
        teile.append(f"<path d='{weg}' fill='none' stroke='{farbe}' "
                     f"stroke-width='{staerke}'" + (f" stroke-dasharray='{muster}'" if muster else "") + "/>")
        zahlen = verse_text(k["verse"])
        titel = " \\ ".join(x for x in (t("rel_" + rel) if rel else t("rel_offen"), zahlen, anteil,
                                       t("decided") if k["entschieden"] else "") if x)
        kante = f"<title>{html.escape(titel)}</title>{html.escape(t('kurz_' + (rel or 'offen')))}"
        # below the line the verses concerned or, where the wording is not at hand, the share of words changed
        unten = _kurz(verse_kurz(k["verse"]), 22) if zahlen else prozent(k["geaendert"], 1) if k.get("geaendert") else ""
        if unten:
            kante += f"</text><text x='{lx}' y='{ly + 19}' class='kante' text-anchor='{anker}'>{html.escape(unten)}"
        teile.append(f"<text x='{lx}' y='{ly}' class='kante' text-anchor='{anker}'>{kante}</text>")
    for n, k in knoten.items():
        x, y = xy(n)
        an = n in aktuell
        teile.append(f"<g><title>{html.escape(k['titel'])} \\ {html.escape(k['band'])}"
                     + (f" \\ SHA-256 {k['hash'][:12]}" if k["hash"] else "") + "</title>"
                     f"<rect x='{x}' y='{y}' width='{BREITE}' height='{HOEHE}' fill='{'#e4e4e4' if an else '#fff'}' "
                     f"stroke='#000' stroke-width='{1.6 if k['basis'] else 0.8}'/>")
        kopf = f"<text x='{x + 8}' y='{y + 20}' class='titel'>{html.escape(_kurz(k['titel'], 25))}</text>"
        if adresse:
            zwei = {"von": herkunft[n][1], "fassung": n[1]} if n in herkunft else {}
            kopf = f"<a href='{html.escape(adresse('gedicht', n[0], **zwei))}' target='_self'>{kopf}</a>"
        band = _kurz(k["band"], 27) + (f" ({t('draft')})" if k["entwurf"] and t("draft") not in k["band"] else "")
        teile.append(kopf + f"<text x='{x + 8}' y='{y + 38}' class='band'>{html.escape(band)}</text></g>")
    teile.append("</svg>")
    return "".join(teile)


def legende(zeichen: bool = True) -> str:
    """The relations; zeichen: also the signs for verses, which need the wording."""
    eintraege = []
    for rel in ("wiederabdruck", "ueberarbeitung", "starke_ueberarbeitung", "neufassung", "offen"):
        farbe, staerke, muster = STRICH.get(rel, STRICH[None])
        eintraege.append(f"<span><svg width='36' height='8'><line x1='0' y1='4' x2='36' y2='4' stroke='{farbe}' "
                         f"stroke-width='{staerke}'" + (f" stroke-dasharray='{muster}'" if muster else "") +
                         f"/></svg> {html.escape(t('rel_' + rel))}</span>")
    if zeichen:
        eintraege.append("<span>" + " ".join(f"{z} {html.escape(t('art_' + k))}" for k, z in ZEICHEN.items()) + "</span>")
    return "<div class='baum-legende'>" + "".join(eintraege) + "</div>"


def kennzahlen(familie) -> dict:
    """Counts of a family for the overview table."""
    knoten, kanten = graph(familie)   # as the tree draws it, so that list and tree give the same counts
    rel = [k["beziehung"] for k in kanten]
    jahre = [k["jahr"] for k in knoten.values() if k["jahr"]]
    return {"drucke": len(knoten), "gedichte": len(familie),
            **{r: rel.count(r) for r in GEAENDERT}, "wieder": rel.count("wiederabdruck"), "offen": rel.count(None),
            "von": min(jahre) if jahre else None, "bis": max(jahre) if jahre else None}


def uebersicht() -> list:
    """One row per family with more than one printing, the most branched first."""
    return _uebersicht(stand())


ABLAGE = WURZEL / "tajik_corpus" / "eigene" / "fassungen_uebersicht.json"


@st.cache_data(show_spinner=False, max_entries=1)
def _uebersicht(zeitpunkt: float) -> list:
    """Comparing every printing takes about 20 s for the full corpus, so the rows are kept beside the
    corpus (not in the repository) for as long as corpus, readings and version stay the same."""
    schluessel = [zeitpunkt, software_version()]
    try:
        ablage = json.loads(ABLAGE.read_text(encoding="utf-8"))
        if ablage.get("stand") == schluessel:
            return ablage["zeilen"]
    except (OSError, ValueError):
        pass  # nothing kept yet, or not readable: compute
    zeilen = _uebersicht_rechnen()
    try:
        ABLAGE.parent.mkdir(parents=True, exist_ok=True)
        ABLAGE.write_text(json.dumps({"stand": schluessel, "zeilen": zeilen}, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass  # cannot be kept here: computed again next time
    return zeilen


def _uebersicht_rechnen() -> list:
    d, P = _daten()
    W, A = d.get("works", {}), d.get("authors", {})
    zeilen = []
    for fam in set(familien().values()):
        z = kennzahlen(fam)
        if z["drucke"] < 2:
            continue
        erstes = min(fam, key=lambda i: (_jahr(W.get(P[i]["work_id"], {})) or 9999, i))
        p = P[erstes]
        zeilen.append({"id": erstes, "aid": p["author_id"], "title": p.get("title", ""),
                       "author": A.get(p["author_id"], {}).get("name", "?"), **z})
    return sorted(zeilen, key=lambda r: (-(r["ueberarbeitung"] + r["starke_ueberarbeitung"] + r["neufassung"]),
                                         -r["drucke"], r["author"], r["title"]))
