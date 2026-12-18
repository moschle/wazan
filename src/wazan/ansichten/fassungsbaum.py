"""Versions of a poem as a horizontal tree: every printing a node, placed by its year; an edge
from the text a printing was compared with to the printing, drawn by the relation found
(unchanged reprint, revision, heavy revision, new version).

Two kinds of links make up a family: the attestations of one poem record (reprints, compared
in full with the poem's own text) and the `fassungen` between poem records (versions kept as
poems of their own). Families are the connected parts of the `fassungen` links.
"""
import html

import streamlit as st

from wazan.ansichten.daten import korpus, stand
from wazan.corpus_core import GEAENDERT
from wazan.i18n import prozent, t

BREITE, HOEHE, SPALTE, ZEILE = 200, 50, 330, 74
STRICH = {"wiederabdruck": ("#999", "1", ""), "ueberarbeitung": ("#000", "1.3", ""),
          "starke_ueberarbeitung": ("#000", "1.3", "6 4"), "neufassung": ("#000", "1.3", "1.5 4"),
          None: ("#bbb", "1", "2 3")}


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
    return {p["id"]: p for p in korpus().get("poems", [])}


def _daten():
    """The shared corpus and its poems by id (both read only)."""
    return korpus(), _index(stand())


def graph(familie):
    """Nodes {(poem id, work id): data} and edges [(from, to, relation, share text, decided)]."""
    d, P = _daten()
    W = d.get("works", {})
    knoten, kanten, gesehen = {}, [], set()
    for pid in familie:
        p = P[pid]
        basis = (pid, p["work_id"])
        belege = {a.get("work_id"): a for a in reversed(p.get("attestations") or [])}
        for wid in [p["work_id"]] + [w for w in belege if w != p["work_id"]]:
            w = W.get(wid, {})
            knoten[(pid, wid)] = {"titel": belege.get(wid, {}).get("title_as_given") or p.get("title", ""),
                                  "band": w.get("title", wid), "jahr": _jahr(w), "entwurf": bool(w.get("is_draft")),
                                  "basis": wid == p["work_id"]}
            if wid != p["work_id"]:
                a = belege[wid]
                anteil = f"{prozent(a['geaendert'], 1)} {t('words_changed_of')}" if a.get("geaendert") is not None else ""
                kanten.append((basis, (pid, wid), a.get("beziehung"), anteil, bool(a.get("entschieden"))))
        for v in p.get("fassungen") or []:
            o = P.get(v.get("poem_id"))
            k = tuple(sorted((pid, v.get("poem_id"))))
            if not o or k in gesehen:
                continue
            gesehen.add(k)
            a, b = basis, (o["id"], o["work_id"])
            if (_jahr(W.get(b[1], {})) or 9999, b) < (_jahr(W.get(a[1], {})) or 9999, a):
                a, b = b, a
            anteil = f"{prozent(v['wortuebereinstimmung'])} {t('matching')}" if v.get("wortuebereinstimmung") is not None else ""
            kanten.append((a, b, v.get("beziehung"), anteil, bool(v.get("entschieden"))))
    return knoten, kanten


def anordnen(knoten, kanten):
    """Columns by year (undated at the end), rows so that a printing sits level with its source."""
    jahre = sorted({k["jahr"] for k in knoten.values() if k["jahr"]})
    spalte = {n: jahre.index(k["jahr"]) if k["jahr"] else len(jahre) for n, k in knoten.items()}
    quellen = {}
    for a, b, *_ in kanten:
        quellen.setdefault(b, []).append(a)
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


def svg(familie, aktuell=None, adresse=None) -> str:
    """The tree as inline SVG. adresse(art, key) gives the address a node links to (see verweise.adresse)."""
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
    for a, b, rel, anteil, entschieden in kanten:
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
        titel = (t("rel_" + rel) if rel else t("reprint")) + (f", {anteil}" if anteil else "") + \
            (f" \\ {t('decided')}" if entschieden else "")
        teile.append(f"<text x='{lx}' y='{ly}' class='kante' text-anchor='{anker}'>"
                     f"<title>{html.escape(titel)}</title>{html.escape(t('kurz_' + (rel or 'wiederabdruck')))}</text>")
    for n, k in knoten.items():
        x, y = xy(n)
        an = n[0] == aktuell
        teile.append(f"<g><title>{html.escape(k['titel'])} \\ {html.escape(k['band'])}</title>"
                     f"<rect x='{x}' y='{y}' width='{BREITE}' height='{HOEHE}' fill='{'#e4e4e4' if an else '#fff'}' "
                     f"stroke='#000' stroke-width='{1.6 if k['basis'] else 0.8}'/>")
        kopf = f"<text x='{x + 8}' y='{y + 20}' class='titel'>{html.escape(_kurz(k['titel'], 28))}</text>"
        if adresse and not an:
            kopf = f"<a href='{html.escape(adresse('gedicht', n[0]))}' target='_self'>{kopf}</a>"
        band = _kurz(k["band"], 30) + (f" ({t('draft')})" if k["entwurf"] and t("draft") not in k["band"] else "")
        teile.append(kopf + f"<text x='{x + 8}' y='{y + 38}' class='band'>{html.escape(band)}</text></g>")
    teile.append("</svg>")
    return "".join(teile)


def legende() -> str:
    eintraege = []
    for rel in ("wiederabdruck", "ueberarbeitung", "starke_ueberarbeitung", "neufassung"):
        farbe, staerke, muster = STRICH[rel]
        eintraege.append(f"<span><svg width='36' height='8'><line x1='0' y1='4' x2='36' y2='4' stroke='{farbe}' "
                         f"stroke-width='{staerke}'" + (f" stroke-dasharray='{muster}'" if muster else "") +
                         f"/></svg> {html.escape(t('rel_' + rel))}</span>")
    return "<div class='baum-legende'>" + "".join(eintraege) + "</div>"


def kennzahlen(familie) -> dict:
    """Counts of a family for the overview table."""
    knoten, kanten = graph(familie)
    rel = [k[2] for k in kanten]
    jahre = [k["jahr"] for k in knoten.values() if k["jahr"]]
    return {"drucke": len(knoten), "gedichte": len(familie),
            **{r: rel.count(r) for r in GEAENDERT}, "wieder": rel.count("wiederabdruck") + rel.count(None),
            "von": min(jahre) if jahre else None, "bis": max(jahre) if jahre else None}


def uebersicht() -> list:
    """One row per family with more than one printing, the most branched first."""
    return _uebersicht(stand())


@st.cache_data(show_spinner=False, max_entries=1)
def _uebersicht(zeitpunkt: float) -> list:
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
