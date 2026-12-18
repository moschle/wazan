"""Shared, cached access to the local corpus for the views."""


import pandas as pd
import streamlit as st

from wazan import WURZEL as W
from wazan.corpus_core import abdrucke, form_label


@st.cache_data(show_spinner=False)
def korpus() -> dict:
    from wazan.corpus_core import Corpus, apply_reading_check
    d = Corpus(W / "tajik_corpus").data
    apply_reading_check(d)  # readings that arrived by git pull count at once
    return d


def _sicherheit(f):
    from wazan.corpus_core import certainty
    return certainty(f)


@st.cache_data(show_spinner=False)
def tabelle() -> pd.DataFrame:
    d = korpus()
    W_, A = d.get("works", {}), d.get("authors", {})
    rows = []
    for p in d.get("poems", []):
        alle = abdrucke(p, W_)
        w, f = W_.get(alle[0], {}), p.get("features", {})
        rows.append({
            "id": p["id"], "title": p.get("title", ""), "incipit": p.get("incipit", ""),
            "aid": p["author_id"], "wid": alle[0],
            "author": A.get(p["author_id"], {}).get("name", "?"), "work": w.get("title", "?"),
            "year": w.get("composition_year") or w.get("publication_year"),
            "status": f.get("meter_status"), "source": f.get("meter_status_source", "automatic"),
            "meter": f.get("meter") if f.get("meter") not in (None, "unknown") else "",
            "form": form_label(f.get("stanza_form")) or "", "lines": f.get("lines"),
            "meter_share": f.get("meter_share"), "radif": f.get("radif_text") or "",
            "mtld": f.get("mtld"),
            "foot_share": f.get("foot_share"), "end_rhyme": f.get("end_rhyme"),
            "certainty": None if f.get("meter_status_source", "automatic") == "human" else _sicherheit(f),
            "works": [W_.get(x, {}).get("title", "?") for x in alle],
            "printings": len(alle),
        })
    return pd.DataFrame(rows)


@st.cache_data(show_spinner=False)
def abdruck_tabelle() -> pd.DataFrame:
    """One row per printing: a poem in three volumes gives three rows.

    kind: 'erst' first printing, 'fassung' wording changed against an earlier printing,
    'wieder' unchanged reprint; first: the row that stands for the poem when each poem
    is counted once.
    """
    from wazan.corpus_core import abdruck_arten
    d = korpus()
    W_ = d.get("works", {})
    index = {p["id"]: p for p in d.get("poems", [])}
    basis = tabelle().set_index("id")
    rows = []
    for p in d.get("poems", []):
        b = basis.loc[p["id"]]
        for i, (wid, art) in enumerate(abdruck_arten(p, d, index)):
            w = W_.get(wid, {})
            rows.append({"id": p["id"], "wid": wid, "aid": b["aid"], "title": b["title"],
                         "author": b["author"], "work": w.get("title", "?"),
                         "year": w.get("composition_year") or w.get("publication_year"),
                         "draft": bool(w.get("is_draft")), "status": b["status"], "meter": b["meter"], "source": b["source"],
                         "lines": b["lines"], "mtld": b["mtld"], "foot_share": b["foot_share"],
                         "end_rhyme": b["end_rhyme"],
                         "kind": art, "first": i == 0 and art != "wieder"})
    return pd.DataFrame(rows)


@st.cache_data(show_spinner=False)
def baende() -> pd.DataFrame:
    """One row per volume: its imprint, what it prints and the share of each status among its poems.

    The shares count every poem the volume prints, reprints included, with the status of the poem.
    """
    d = korpus()
    W_, A = d.get("works", {}), d.get("authors", {})
    abd = abdruck_tabelle()
    rows = []
    for wid, w in W_.items():
        g = abd[abd["wid"] == wid] if len(abd) else abd
        n = len(g)

        def anteil(maske):
            return float(maske.mean()) if n else None
        rows.append({
            "wid": wid, "aid": w.get("author_id"), "author": A.get(w.get("author_id"), {}).get("name", "?"),
            "work": w.get("title", "?"), "year": w.get("publication_year") or w.get("composition_year"),
            "publisher": w.get("publisher") or "", "city": w.get("city") or "",
            "source_type": w.get("source_type") or "unknown", "draft": bool(w.get("is_draft")),
            "note": w.get("notes") or "", "n": n,
            **{k: int((g["kind"] == k).sum()) if n else 0 for k in ("erst", "fassung", "wieder")},
            "frei": anteil(g["status"] == "free_verse") if n else None,
            "metrisch": anteil(g["status"] == "identified") if n else None,
            "hand": anteil(g["source"] == "human") if n else None})
    df = pd.DataFrame(rows)
    return df.sort_values(["author", "year", "work"], kind="stable").reset_index(drop=True) if len(df) else df


SCHRIFT = "PT Serif, Noto Serif, Georgia, serif"


def diagramm(chart):
    """The typography of the app for an Altair chart: serif, black axes, no frame."""
    return (chart.configure(font=SCHRIFT)
            .configure_view(stroke=None)
            .configure_axis(labelFont=SCHRIFT, titleFont=SCHRIFT, labelFontSize=13, titleFontSize=13,
                            titleFontWeight="normal", labelColor="#000", titleColor="#000",
                            domainColor="#000", tickColor="#000", gridColor="#ddd", titlePadding=10)
            .configure_legend(labelFont=SCHRIFT, titleFont=SCHRIFT, labelFontSize=13, titleFontSize=13,
                              titleFontWeight="normal", symbolStrokeWidth=2))
