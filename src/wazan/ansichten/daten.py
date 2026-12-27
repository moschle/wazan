"""Shared, cached access to the local corpus for the views."""
import gc
import json
import time

import pandas as pd
import streamlit as st

from wazan import WURZEL as W
from wazan.corpus_core import NICHT_GEZAEHLT, abdrucke, form_label
from wazan.i18n import t
from wazan.kindergedichte import DATEI as KINDER, ist_kindergedicht


_STAND = [float("-inf"), 0.0, 0.0]  # when last looked, what was found: corpus or readings, corpus alone
KORPUS = W / "tajik_corpus" / "corpus" / "corpus.json"
OEFFENTLICH = W / "tajik_corpus" / "exports" / "features_public.json"   # the data without texts, in every copy


def neu_lesen():
    """After a view wrote the corpus or a reading: look again at once."""
    _STAND[0] = float("-inf")


def stand() -> float:
    """When the corpus or a reading last changed: the key of every cache built from the corpus.

    Looked up at most once a second: views ask for it many times in one run.
    """
    jetzt = time.monotonic()
    if jetzt - _STAND[0] > 1:
        from wazan.corpus_core import VALIDIERUNG
        pfade = [KORPUS if KORPUS.exists() else OEFFENTLICH, KINDER, *VALIDIERUNG.glob("*.json*")]
        _STAND[:] = [jetzt, max((q.stat().st_mtime for q in pfade if q.exists()), default=0.0),
                     KORPUS.stat().st_mtime if KORPUS.exists() else 0.0]
    return _STAND[1]


@st.cache_resource(show_spinner=False, max_entries=1)
def _korpus(zeitpunkt: float):
    from wazan.corpus_core import Corpus, apply_reading_check
    # hundreds of megabytes of objects that live as long as the app: the garbage collector would walk
    # all of them again and again, while they are read and later while the views compute; so it rests
    # while they are read, and afterwards they are frozen out of its reach
    gc.disable()
    try:
        c = Corpus(W / "tajik_corpus")
        apply_reading_check(c.data)  # readings that arrived by git pull count at once
    finally:
        gc.freeze()
        gc.enable()
    c.lesungen_stand = stand()
    return c


def korpus_objekt():
    """The corpus, read once per state of corpus.json and shared by all views: read it, never change it.

    A new reading does not read the file again: the readings are laid over the statuses in memory, as
    on every load. So a reading by hand costs one line in review.jsonl, not a rewrite of the corpus."""
    jetzt = stand()
    c = _korpus(_STAND[2])
    if c.lesungen_stand != jetzt:
        from wazan.corpus_core import apply_reading_check
        apply_reading_check(c.data)
        c.lesungen_stand = jetzt
    return c


def korpus() -> dict:
    """The data of the corpus, shared and read only (see korpus_objekt)."""
    return korpus_objekt().data


def fassungskorpus() -> dict:
    """What the views of the versions read: the corpus, or the public data where this computer has no texts.
    The public data name every printing, its relation and the deviations as far as they are published."""
    return korpus() if KORPUS.exists() else _oeffentlich(stand())


@st.cache_resource(show_spinner=False, max_entries=1)
def _oeffentlich(zeitpunkt: float) -> dict:
    if not OEFFENTLICH.exists():
        return {}
    d = json.loads(OEFFENTLICH.read_text(encoding="utf-8"))
    return {k: d.get(k) or {} for k in ("authors", "works")} | {"poems": [
        {k: p.get(k) for k in ("id", "title", "author_id", "work_id", "attestations", "fassungen")} for p in d["poems"]]}


def _sicherheit(f):
    from wazan.corpus_core import certainty
    return certainty(f)


def tabelle() -> pd.DataFrame:
    return _tabelle(stand())


@st.cache_data(show_spinner=False, max_entries=1)
def _tabelle(zeitpunkt: float) -> pd.DataFrame:
    d = korpus()
    W_, A = d.get("works", {}), d.get("authors", {})
    rows = []
    for p in d.get("poems", []):
        if p.get("form") in NICHT_GEZAEHLT:      # stays in the corpus, counts nowhere
            continue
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
            "single": p.get("form") == "einzelvers", "children": ist_kindergedicht(p),
            "meter_share": f.get("meter_share"), "radif": f.get("radif_text") or "",
            "mtld": f.get("mtld"),
            "foot_share": f.get("foot_share"), "end_rhyme": f.get("end_rhyme"), "binding": f.get("binding_read"),
            "certainty": None if f.get("meter_status_source", "automatic") == "human" else _sicherheit(f),
            "works": [W_.get(x, {}).get("title", "?") for x in alle],
            "printings": len(alle),
        })
    return pd.DataFrame(rows)


def abdruck_tabelle() -> pd.DataFrame:
    return _abdruck_tabelle(stand())


@st.cache_data(show_spinner=False, max_entries=1)
def _abdruck_tabelle(zeitpunkt: float) -> pd.DataFrame:
    """One row per printing: a poem in three volumes gives three rows.

    kind: 'erst' first printing, 'fassung' wording changed against an earlier printing,
    'wieder' unchanged reprint; first: the row that stands for the poem when each poem
    is counted once.
    """
    from wazan.corpus_core import abdruck_arten
    d = korpus()
    W_ = d.get("works", {})
    index = {p["id"]: p for p in d.get("poems", [])}
    basis = {r["id"]: r for r in tabelle().to_dict("records")}
    rows = []
    for p in d.get("poems", []):
        b = basis.get(p["id"])
        if b is None:                            # not counted (NICHT_GEZAEHLT): no row in tabelle()
            continue
        for i, (wid, art) in enumerate(abdruck_arten(p, d, index)):
            w = W_.get(wid, {})
            rows.append({"id": p["id"], "wid": wid, "aid": b["aid"], "title": b["title"],
                         "author": b["author"], "work": w.get("title", "?"),
                         "year": w.get("composition_year") or w.get("publication_year"),
                         "draft": bool(w.get("is_draft")), "status": b["status"], "meter": b["meter"], "source": b["source"],
                         "lines": b["lines"], "mtld": b["mtld"], "foot_share": b["foot_share"], "binding": b["binding"],
                         "end_rhyme": b["end_rhyme"], "single": b["single"], "children": b["children"],
                         "kind": art, "first": i == 0 and art != "wieder"})
    return pd.DataFrame(rows)


def frei_ohne_einzelverse(g):
    """Share of free verse among the rows that are not single verses (None if there is none left)."""
    g = g[~g["single"].astype(bool)] if len(g) else g
    return float((g["status"] == "free_verse").mean()) if len(g) else None


def baende() -> pd.DataFrame:
    return _baende(stand())


@st.cache_data(show_spinner=False, max_entries=1)
def _baende(zeitpunkt: float) -> pd.DataFrame:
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
            "kinder": int(g["children"].sum()) if n else 0,
            "einzel": int(g["single"].sum()) if n else 0, "frei_ohne": frei_ohne_einzelverse(g),
            "metrisch": anteil(g["status"] == "identified") if n else None,
            "hand": anteil(g["source"] == "human") if n else None})
    df = pd.DataFrame(rows)
    return df.sort_values(["author", "year", "work"], kind="stable").reset_index(drop=True) if len(df) else df


SCHRIFT = "PT Serif, Noto Serif, Georgia, serif"


def zaehlweise(key: str, ort=st, **kw) -> str:
    """The choice how poems are counted ('first': each poem once at its first printing, 'all': every
    printing), one for all pages: a page left drops the state of its widgets, so the choice is kept apart."""
    wahl = ["first", "all"]

    def merken():
        st.session_state["zaehlweise"] = st.session_state[key]
    return ort.radio(t("counting"), wahl, index=wahl.index(st.session_state.get("zaehlweise", "first")),
                     format_func=lambda k: t("count_" + k), key=key, on_change=merken, **kw)


def achse(werte, bis: float = None, linear: bool = False):
    """The scale of a value axis and whether it is widened: where most values crowd in the lower third of
    the axis, a root scale (exponent 0.6) spreads them a little; the ticks keep their true values. bis caps
    the axis (100 for shares). Returns (alt.Scale, widened)."""
    import altair as alt
    w = pd.to_numeric(pd.Series(werte), errors="coerce").dropna()
    if w.empty:
        return alt.Scale(), False
    oben = float(w.max()) * 1.08 or 1.0
    if bis is not None:
        oben = min(oben, bis)
    dicht = not linear and len(w) >= 8 and w.min() >= 0 and float((w <= oben / 3).mean()) >= 0.6
    if dicht:
        return alt.Scale(type="pow", exponent=0.6, domain=[0, oben], nice=True), True
    return alt.Scale(domain=[0, oben], nice=True), False


def achsentitel(titel: str, geweitet: bool) -> str:
    return f"{titel} \\ {t('axis_widened')}" if geweitet else titel


def diagramm(chart):
    """The typography of the app for an Altair chart: serif, black axes, no frame; numbers as the language
    of the interface writes them."""
    import altair as alt
    from wazan.i18n import sprache
    zahlen = {} if sprache() == "en" else {"locale": alt.Locale(number=alt.NumberLocale(
        decimal=",", thousands=".", grouping=[3], currency=["", "\u00a0€"]))}
    return (chart.configure(font=SCHRIFT, **zahlen)
            .configure_view(stroke=None)
            .configure_axis(labelFont=SCHRIFT, titleFont=SCHRIFT, labelFontSize=13, titleFontSize=13,
                            titleFontWeight="normal", labelColor="#000", titleColor="#000",
                            domainColor="#000", tickColor="#000", gridColor="#ddd", titlePadding=10,
                            labelFlush=False)  # the end labels sit on their lines, not pushed inward
            .configure_legend(labelFont=SCHRIFT, titleFont=SCHRIFT, labelFontSize=13, titleFontSize=13,
                              titleFontWeight="normal", symbolStrokeWidth=2))


def korpus_gesperrt() -> bool:
    """True while an import or a recompute holds the corpus (tajik_corpus/corpus/IMPORT.lock): the app then
    writes nothing, since both sides read the whole file, change it and write it back."""
    return (KORPUS.parent / "IMPORT.lock").exists()


def korpus_unveraendert(seit: float) -> bool:
    """True if corpus.json is still the file read at seit (its mtime then) and nobody holds the lock:
    asked directly before writing, so that an open app never writes an old state over a recompute."""
    return not korpus_gesperrt() and (KORPUS.stat().st_mtime if KORPUS.exists() else 0.0) == seit


def keine_texte(titel: str = "") -> None:
    """A page that needs the poem texts, on a computer that has none: say so and name the way to them.
    Ends the page."""
    from wazan.ansichten.verweise import seite
    from wazan.i18n import t
    if titel:
        st.title(titel)
    st.markdown(f"{t('no_texts_here')} {seite('forschungszugang', t('nav_access'))}", unsafe_allow_html=True)
    st.stop()
