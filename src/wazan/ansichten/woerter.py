"""Words: every word of the corpus with the poems it stands in, filterable and sortable.

Reads the word index in data/wortindex/ (wazan.wortindex), which ships with wazan and works without
the local corpus. Frequencies are given per 10,000 words with 95 % intervals; raw counts stand beside them.
"""
import re

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from wazan import WURZEL as W
from wazan import wortfelder as wf
from wazan import wortindex as wi
from wazan.ansichten import verweise
from wazan.ansichten.daten import diagramm
from wazan.corpus_core import infer_period
from wazan.i18n import t


def zahl_t(n: int) -> str:
    """12.345: whole numbers with the point of the house style."""
    return f"{n:,}".replace(",", ".")


st.title(t("nav_words"))
KORPUS = W / "tajik_corpus" / "corpus" / "corpus.json"


def stand_datei():
    p = wi.ORDNER / wi.STAND
    return p.stat().st_mtime if p.exists() else 0


@st.cache_data(show_spinner=False)
def index(_marke):
    return wi.laden()


marke = stand_datei()
geladen = index(marke)
if geladen is None:
    st.info(t("wi_missing"))
    st.stop()
WOE, FORMEN, GED, DRU, STAND = geladen
GRUNDFORM = dict(zip(FORMEN["wort"], FORMEN["grundform"]))
MODI = ["grundform", "lexikon", "genau", "anfang", "ende", "regex"]
SEITE = "src/wazan/ansichten/woerter.py"

# a word named in the address (a link from a list, from a poem or from outside) is searched at once
_q = st.query_params
if _q.get("wort") and st.session_state.get("w_adresse") != (_q["wort"], _q.get("modus")):
    st.session_state["w_adresse"] = (_q["wort"], _q.get("modus"))
    st.session_state["w_eingabe"] = _q["wort"]
    st.session_state["w_mit"] = _q.get("mit", "")
    st.session_state["w_ohne"] = _q.get("ohne", "")
    if _q.get("modus") in MODI:
        st.session_state["w_modus"] = _q["modus"]
    st.session_state["w_reiter"] = t("wi_tab_search")


def wort_oeffnen(wort: str, modus: str = "genau"):
    """Search this word: the page again, with the word in its address."""
    st.switch_page(SEITE, query_params={"wort": wort, "modus": modus, "lang": st.session_state.get("lang", "de")})


def wort_tabelle(daten, woerter, modus: str, key: str, **kw):
    """st.dataframe whose rows lead to the search for the word of the row."""
    ereignis = st.dataframe(daten, on_select="rerun", selection_mode="single-cell", key=key, **kw)
    zellen = ereignis.selection.cells if ereignis else []
    if zellen:
        st.session_state.pop(key, None)
        wort_oeffnen(str(woerter[zellen[0][0]]), modus)


@st.cache_data(show_spinner=False)
def einheiten(_marke, alle_drucke: bool, nach_druck: bool) -> pd.DataFrame:
    """What is counted: each poem once at its first printing, or every printing.

    jahr: the dating of the poem where there is one (middle of a range), else the year of the first
    printing; nach_druck uses the year of the printing throughout.
    """
    g = GED.copy()
    if alle_drucke:
        g = g.drop(columns=["band_id", "band", "ort"]).merge(
            DRU[["gedicht", "band_id", "band", "jahr", "ort"]].rename(columns={"jahr": "djahr"}), on="gedicht")
        g["jahr"] = g["djahr"]
    else:
        g = g[g["gedicht"].isin(DRU.loc[DRU["erster"] == 1, "gedicht"])].copy()
        if nach_druck:
            g["jahr"] = g["druckjahr"]
    g["jahrzehnt"] = g["jahr"].map(lambda j: int(j) // 10 * 10 if pd.notna(j) else None)
    g["periode"] = g["jahr"].map(lambda j: infer_period(int(j)) if pd.notna(j) else None)
    return g.reset_index(drop=True)


def zaehlung(gedichte: pd.Series, einheit: str) -> pd.DataFrame:
    """Per word form (or base form) in a set of poems: occurrences, poems, poets, first and last year."""
    w = WOE[WOE["gedicht"].isin(set(gedichte))].merge(GED[["gedicht", "dichter", "jahr"]], on="gedicht")
    if einheit == "grundform":
        w["wort"] = w["wort"].map(GRUNDFORM)
    return w.groupby("wort").agg(n=("n", "sum"), gedichte=("gedicht", "nunique"), dichter=("dichter", "nunique"),
                                 erstes=("jahr", "min"), letztes=("jahr", "max")).reset_index()


@st.cache_data(show_spinner=False, max_entries=4)
def zeitvergleich(ga: tuple, na: int, gb: tuple, nb: int, einheit: str) -> pd.DataFrame:
    """Two sets of poems against each other, word by word; half a minute for the whole index, so kept."""
    ca = zaehlung(pd.Series(ga), einheit).set_index("wort")
    cb = zaehlung(pd.Series(gb), einheit).set_index("wort")
    return pd.DataFrame(wi.vergleich(ca["n"].to_dict(), na, cb["n"].to_dict(), nb,
                                     ca["gedichte"].to_dict(), cb["gedichte"].to_dict(),
                                     ca["dichter"].to_dict(), cb["dichter"].to_dict()))


@st.cache_data(show_spinner=False, max_entries=8)
def diversitaet(gedichte: tuple, gruppen: tuple, einheit: str, n: int) -> pd.DataFrame:
    """Per group of poems: poems, words, different words, the different words expected in n words drawn at
    random (wi.erwartete_typen) and the share of words that occur once."""
    zu = pd.DataFrame({"gedicht": gedichte, "gruppe": gruppen}).drop_duplicates()
    w = WOE.merge(zu, on="gedicht")
    if einheit == "grundform":
        w["wort"] = w["wort"].map(GRUNDFORM)
    je = w.groupby(["gruppe", "wort"], sort=False)["n"].sum().reset_index()
    zeilen = []
    for gruppe, teil in je.groupby("gruppe", sort=True):
        f = teil["n"].to_numpy()
        zeilen.append({"gruppe": gruppe, "woerter": int(f.sum()), "verschiedene": len(f),
                       "erwartet": wi.erwartete_typen(f, n), "einmal": float((f == 1).sum() / len(f))})
    d = pd.DataFrame(zeilen, columns=["gruppe", "woerter", "verschiedene", "erwartet", "einmal"])
    return d.merge(zu.groupby("gruppe").size().rename("gedichte").reset_index(), on="gruppe")


# ---------------------------------------------------------------- filters, shared by all tabs

with st.expander(t("wi_filter"), expanded=not _q.get("wort")):
    s1, s2 = st.columns(2)
    zaehl = s1.radio(t("counting"), ["first", "all"], format_func=lambda k: t("count_" + k), key="w_zaehlung")
    jahrart = s2.radio(t("wi_year_basis"), ["datiert", "druck"], format_func=lambda k: t("wi_year_" + k),
                       key="w_jahrart", disabled=zaehl == "all")
    basis = einheiten(marke, zaehl == "all", jahrart == "druck")
    f1, f2, f3 = st.columns([2, 1, 1])
    dichter = f1.multiselect(t("authors"), sorted(basis["dichter"].dropna().unique()), key="w_dichter",
                             placeholder=t("wi_all"))
    orte = f2.multiselect(t("city"), sorted(o for o in basis["ort"].dropna().unique() if o), key="w_orte",
                          placeholder=t("wi_all"))
    stufe = f3.selectbox(t("status"), ["alle", "free_verse", "gebunden"], key="w_stufe",
                         format_func=lambda k: {"alle": t("wi_all"), "free_verse": t("status_free_verse"),
                                                "gebunden": t("wi_bound")}[k])
    jahre = basis["jahr"].dropna()
    if jahre.empty:
        st.info(t("wi_no_years"))
        st.stop()
    lo, hi = int(jahre.min()), int(jahre.max())
    von, bis = st.slider(t("year"), lo, hi, (lo, hi), key="w_jahre") if lo < hi else (lo, hi)
    ohne_spanne = st.checkbox(t("wi_exact_only"), key="w_genau")

auswahl = basis[basis["jahr"].between(von, bis)]
if dichter:
    auswahl = auswahl[auswahl["dichter"].isin(dichter)]
if orte:
    auswahl = auswahl[auswahl["ort"].isin(orte)]
if stufe == "free_verse":
    auswahl = auswahl[auswahl["einstufung"] == "free_verse"]
elif stufe == "gebunden":
    auswahl = auswahl[auswahl["einstufung"].isin(["identified", "detection_failed"])]
if ohne_spanne:
    auswahl = auswahl[auswahl["jahr_quelle"] != "spanne"]
st.caption(t("wi_selection").format(g=f"{auswahl['gedicht'].nunique():,}".replace(",", "."),
                                    w=f"{int(auswahl.drop_duplicates('gedicht')['woerter'].sum()):,}".replace(",", ".")))

GRUPPEN = {"jahrzehnt": t("wi_decade"), "periode": t("wi_period"), "jahr": t("year")}
# only the open tab runs: every tab counts over the whole index
a_ueber, a_verlauf, a_wandel, a_vielfalt, a_liste, a_datei = st.tabs([
    t("wi_tab_overview"), t("wi_tab_search"), t("wi_tab_change"), t("wi_tab_diversity"), t("wi_tab_list"),
    t("wi_tab_file")],
    key="w_reiter", on_change="rerun")

# ---------------------------------------------------------------- search: one word or a few, over time


def finden(eingabe: str, modus: str) -> pd.DataFrame:
    """The word forms of the index that an input names (several words: any of them)."""
    formen = FORMEN
    woerter = [wi.normal(w.strip()) for w in eingabe.split(",") if w.strip()]
    if not woerter:
        return formen.iloc[0:0]
    if modus == "grundform":
        return formen[formen["wort"].map(lambda f: any(wf.passt(f, w) for w in woerter))]
    if modus == "lexikon":
        return formen[formen["grundform"].isin(woerter)]
    if modus == "genau":
        return formen[formen["wort"].isin(woerter)]
    if modus == "anfang":
        return formen[formen["wort"].str.startswith(tuple(woerter))]
    if modus == "ende":
        return formen[formen["wort"].str.endswith(tuple(woerter))]
    try:
        muster = re.compile("|".join(f"(?:{w})" for w in woerter))
    except re.error:
        st.error(t("wi_bad_regex"))
        return formen.iloc[0:0]
    return formen[formen["wort"].map(lambda f: bool(muster.fullmatch(f)))]


def gedichte_mit(eingabe: str, modus: str, alle: bool) -> set:
    """The poems that hold the words of an input: every one of them (alle) or any of them."""
    mengen = [set(WOE.loc[WOE["wort"].isin(set(finden(w, modus)["wort"])), "gedicht"])
              for w in eingabe.split(",") if w.strip()]
    if not mengen:
        return set()
    return set.intersection(*mengen) if alle else set.union(*mengen)


@st.cache_data(show_spinner=False, max_entries=20)
def nachbarn(_marke, mit: tuple, alle: tuple, einheit: str) -> pd.DataFrame:
    """Words that stand in the poems with the word more often than in the other poems of the selection.

    Counted by poem, not by occurrence: in how many poems with the word (and without it) a word stands.
    """
    w = WOE[WOE["gedicht"].isin(set(alle))]
    if einheit == "grundform":
        w = w.assign(wort=w["wort"].map(GRUNDFORM)).drop_duplicates(["gedicht", "wort"])
    w = w[~w["wort"].isin(wi.FUNKTIONSWOERTER)]
    drin = w["gedicht"].isin(set(mit))
    a, b = w[drin]["wort"].value_counts(), w[~drin]["wort"].value_counts()
    na, nb = len(mit), len(alle) - len(mit)
    z = pd.DataFrame({"a": a}).join(b.rename("b"), how="left").fillna({"b": 0})
    z = z[z["a"] >= 3].reset_index(names="wort")
    if z.empty or not nb:
        return z.assign(anteil_a=[], anteil_b=[], g2=[])
    z["anteil_a"], z["anteil_b"] = z["a"] / na, z["b"] / nb
    z["g2"] = [wi.log_likelihood(int(x), na, int(y), nb) for x, y in zip(z["a"], z["b"])]
    return z[z["anteil_a"] > z["anteil_b"]].sort_values("g2", ascending=False).head(200).reset_index(drop=True)


def verse_lokal(belege: pd.DataFrame, formen: set, grenze: int = 300) -> pd.DataFrame:
    """The verses with the word, from the texts on this computer; the index itself holds no verse."""
    from wazan.ansichten.daten import korpus
    from wazan.wortfelder import gedichtkoerper
    lokal = {p["id"]: p for p in korpus().get("poems", [])}
    zeilen = []
    for r in belege.head(grenze).itertuples():
        p = lokal.get(r.id)
        if not p:
            continue
        for nr, vers in enumerate(gedichtkoerper(p.get("text", "")), 1):
            if any(wi.normal(f) in formen for f in wi.woerter(vers)):
                zeilen.append({"vers": vers.strip(), "nr": nr, "titel": r.titel, "dichter": r.dichter,
                               "jahr": r.jahr, "id": r.id})
    return pd.DataFrame(zeilen)


with a_verlauf:
    if a_verlauf.open:
        c1, c2, c3 = st.columns([3, 2, 1])
        eingabe = c1.text_input(t("wi_search"), key="w_eingabe", placeholder="шаб, андар, озодӣ")
        modus = c2.selectbox(t("wi_mode"), MODI, format_func=lambda k: t("wi_mode_" + k), key="w_modus")
        gruppe = c3.selectbox(t("wi_group"), list(GRUPPEN), format_func=GRUPPEN.get, key="w_gruppe")
        k1, k2, k3 = st.columns([2, 2, 2], vertical_alignment="bottom")
        mit = k1.text_input(t("wi_and"), key="w_mit")
        ohne = k2.text_input(t("wi_not"), key="w_ohne")
        getrennt = k3.checkbox(t("wi_split_poets"), key="w_getrennt")
        gefunden = finden(eingabe, modus) if eingabe.strip() else None
        if gefunden is not None and gefunden.empty:
            st.info(t("wi_none"))
        elif gefunden is not None:
            treffer = WOE[WOE["wort"].isin(set(gefunden["wort"]))]
            # and / not: by poem. A poem that lacks the second word, or holds the excluded one, counts no hit
            if mit.strip():
                treffer = treffer[treffer["gedicht"].isin(gedichte_mit(mit, modus, alle=True))]
            if ohne.strip():
                treffer = treffer[~treffer["gedicht"].isin(gedichte_mit(ohne, modus, alle=False))]
            je_gedicht = treffer.groupby("gedicht")["n"].sum().rename("k").reset_index()
            e = auswahl.merge(je_gedicht, on="gedicht", how="left").fillna({"k": 0})
            mit_wort = e[e["k"] > 0].drop_duplicates("gedicht")
            if mit_wort.empty:
                st.info(t("wi_none_here"))
                st.stop()
            jahre_w = mit_wort["jahr"].dropna()
            st.markdown(" \\ ".join([
                f"{zahl_t(int(mit_wort['k'].sum()))} {t('wi_hits')}",
                f"{zahl_t(len(mit_wort))} {t('poems')}",
                f"{mit_wort['dichter'].nunique()} {t('authors')}",
                f"{treffer['wort'].nunique()} {t('wi_forms_short')}"]
                + ([f"{int(jahre_w.min())}–{int(jahre_w.max())}"] if len(jahre_w) else [])))
            e = e.dropna(subset=[gruppe])
            schluessel = [gruppe] + (["dichter"] if getrennt else [])
            zeilen = []
            for k, g in e.groupby(schluessel):
                k = k if isinstance(k, tuple) else (k,)
                rate, ulo, uhi = wi.rate_mit_intervall(g["k"].to_numpy(), g["woerter"].to_numpy())
                zeilen.append({**dict(zip(schluessel, k)), "je": rate, "lo": ulo, "hi": uhi, "treffer": int(g["k"].sum()),
                               "woerter": int(g["woerter"].sum()), "gedichte": int((g["k"] > 0).sum()),
                               "alle": g["gedicht"].nunique()})
            z = pd.DataFrame(zeilen)
            if getrennt and not dichter:
                # without a choice of poets: the six with the most words, otherwise the chart is unreadable
                meiste = e.groupby("dichter")["woerter"].sum().nlargest(6).index
                z = z[z["dichter"].isin(meiste)]
                st.caption(t("wi_top_poets"))
            if gruppe == "periode":
                ordnung = ["classical", "soviet_early", "soviet_mid", "soviet_late", "independence", "contemporary"]
                z["x"] = z["periode"].map(lambda p: t("period_" + p))
                z["stueck"] = 0
                x = alt.X("x:N", title=GRUPPEN[gruppe], sort=[t("period_" + p) for p in ordnung],
                          axis=alt.Axis(labelAngle=0))
            else:
                # years and decades to scale; a decade or year without poems breaks the line
                z["x"] = z[gruppe].astype(int)
                schritt = 10 if gruppe == "jahrzehnt" else 1
                z = z.sort_values((["dichter"] if getrennt else []) + ["x"])
                z["stueck"] = (z.groupby("dichter")["x"] if getrennt else z["x"]).diff().gt(schritt).cumsum()
                x = alt.X("x:Q", title=GRUPPEN[gruppe], axis=alt.Axis(format="d", labelAngle=0,
                          tickMinStep=10 if gruppe == "jahrzehnt" else 1),
                          scale=alt.Scale(domain=[int(z["x"].min()) - 2, int(z["x"].max()) + 2], nice=False))
            farbe = alt.Color("dichter:N", title=t("author"),
                              scale=alt.Scale(range=["#000", "#777", "#bbb", "#444", "#999"])) if getrennt else alt.value("#000")
            tipp = [alt.Tooltip("x:N", title=GRUPPEN[gruppe]), alt.Tooltip("je:Q", title=t("wi_per10k"), format=".2f"),
                    alt.Tooltip("lo:Q", title="95 % ↓", format=".2f"), alt.Tooltip("hi:Q", title="95 % ↑", format=".2f"),
                    alt.Tooltip("treffer:Q", title=t("wi_hits")), alt.Tooltip("woerter:Q", title=t("wi_words_total")),
                    alt.Tooltip("gedichte:Q", title=t("wi_poems_with"))] + (
                [alt.Tooltip("dichter:N", title=t("author"))] if getrennt else [])
            # the interval as a bar at every point, and as a band where points follow without a gap
            striche = alt.Chart(z).mark_rule(strokeWidth=1).encode(
                x=x, y=alt.Y("lo:Q", title=t("wi_per10k")), y2="hi:Q",
                color=farbe if getrennt else alt.value("#999"))
            band = striche if getrennt else striche + alt.Chart(z).mark_area(opacity=.12, color="#000").encode(
                x=x, y="lo:Q", y2="hi:Q", detail="stueck:N")
            linie = alt.Chart(z).mark_line(point=True, strokeWidth=1.5).encode(
                x=x, y=alt.Y("je:Q", title=t("wi_per10k")), color=farbe, tooltip=tipp, detail="stueck:N")
            st.altair_chart(diagramm((band + linie).properties(height=340)), width="stretch")

            formen_je = (treffer.assign(f=[f"{w} ×{n}" if n > 1 else w for w, n in zip(treffer["wort"], treffer["n"])])
                         .groupby("gedicht")["f"].agg(", ".join).rename("formen").reset_index())
            bel = (e[e["k"] > 0][["gedicht", "id", "titel", "dichter", "jahr", "ort", "band", "k"]]
                   .merge(formen_je, on="gedicht").sort_values(["jahr", "dichter", "id"]).reset_index(drop=True))
            bel = bel[["gedicht", "formen", "k", "titel", "dichter", "jahr", "ort", "band", "id"]]
            zurueck = {"wort": eingabe, "modus": modus}  # the poem page offers the way back to this search
            JAHR = {t("year"): st.column_config.NumberColumn(format="%d")}
            # one table at a time, and only the one shown is computed
            TEILE = {"gedichte": t("wi_attestations"), "verse": t("wi_verses"), "formen": t("wi_forms_short"),
                     "zahlen": t("wi_numbers"), "nachbarn": t("wi_neighbours")}
            if not KORPUS.exists():   # the index holds no verse; they come from the texts on this computer
                del TEILE["verse"]
            teil = st.radio(t("wi_show"), list(TEILE), format_func=TEILE.get, horizontal=True, key="w_teil",
                            label_visibility="collapsed")
            if teil == "gedichte":
                zeigen = bel.head(2000).rename(columns={
                    "gedicht": t("wi_key"), "formen": t("wi_forms_short"), "k": t("wi_hits"), "titel": t("title"),
                    "dichter": t("author"), "jahr": t("year"), "ort": t("city"), "band": t("work"), "id": "ID"})
                verweise.tabelle(zeigen, {None: lambda i: ("gedicht", bel.at[i, "id"], zurueck)}, key="w_belege",
                                 hide_index=True, column_config=JAHR)
                st.download_button(t("wi_download"), bel.to_csv(index=False).encode("utf-8"),
                                   file_name="gedichte_mit_wort.csv", mime="text/csv")
            elif teil == "verse":
                ve = verse_lokal(bel, set(treffer["wort"]))
                if ve.empty:
                    st.caption(t("wi_verses_none"))
                else:
                    verweise.tabelle(ve.drop(columns=["id"]).rename(columns={
                        "vers": t("wi_verse"), "nr": t("nr"), "titel": t("title"), "dichter": t("author"),
                        "jahr": t("year")}), {None: lambda i: ("gedicht", ve.at[i, "id"], zurueck)}, key="w_verse_tab",
                        hide_index=True, column_config={**JAHR, t("wi_verse"): st.column_config.TextColumn(width="large")})
            elif teil == "formen":
                hier = treffer.groupby("wort")["n"].sum().rename("hier").reset_index()
                fo = gefunden[["wort", "grundform"]].merge(hier, on="wort").sort_values("hier", ascending=False)
                wort_tabelle(fo.rename(columns={"wort": t("wi_form"), "grundform": t("wi_lemma"), "hier": t("wi_hits")}),
                             list(fo["wort"]), "genau", key="w_formen", hide_index=True)
            elif teil == "zahlen":
                tab = z.drop(columns=["x", "stueck"], errors="ignore").rename(columns={
                    "jahrzehnt": t("wi_decade"), "periode": t("wi_period"), "jahr": t("year"), "dichter": t("author"),
                    "je": t("wi_per10k"), "lo": "95 % ↓", "hi": "95 % ↑", "treffer": t("wi_hits"),
                    "woerter": t("wi_words_total"), "gedichte": t("wi_poems_with"), "alle": t("poems")})
                st.dataframe(tab, hide_index=True, column_config={
                    c: st.column_config.NumberColumn(format="%.2f") for c in (t("wi_per10k"), "95 % ↓", "95 % ↑")})
            else:
                einheit_n = st.radio(t("wi_unit"), ["grundform", "wort"], format_func=lambda k: t("wi_unit_" + k),
                                     key="w_n_einheit", horizontal=True)
                alle_g = tuple(auswahl["gedicht"].unique())
                nb = nachbarn(marke, tuple(bel["gedicht"]), alle_g, einheit_n)
                eigene = set(treffer["wort"]) | set(gefunden["grundform"])
                nb = nb[~nb["wort"].isin(eigene)].reset_index(drop=True)
                spalten = {"wort": t("wi_unit_" + einheit_n), "a": t("wi_nb_a"), "anteil_a": t("wi_nb_share_a"),
                           "anteil_b": t("wi_nb_share_b"), "g2": "G²"}
                zeig_n = nb.assign(anteil_a=nb["anteil_a"] * 100, anteil_b=nb["anteil_b"] * 100)[list(spalten)]
                wort_tabelle(zeig_n.rename(columns=spalten), list(nb["wort"]),
                             "lexikon" if einheit_n == "grundform" else "genau", key="w_nachbarn_tab", hide_index=True,
                             column_config={t("wi_nb_share_a"): st.column_config.NumberColumn(format="%.1f %%"),
                                            t("wi_nb_share_b"): st.column_config.NumberColumn(format="%.1f %%"),
                                            "G²": st.column_config.NumberColumn(format="%.1f")})

# ---------------------------------------------------------------- overview: words across the decades

MIN_JAHRZEHNT = 5000  # a decade with fewer words says too little about what is missing in it


@st.cache_data(show_spinner=False)
def ueberblick(_marke, gedichte: tuple, jahrzehnte: tuple, einheit: str):
    w = WOE[WOE["gedicht"].isin(set(gedichte))].merge(
        pd.DataFrame({"gedicht": gedichte, "zeit": jahrzehnte}), on="gedicht")
    if einheit == "grundform":
        w["wort"] = w["wort"].map(GRUNDFORM)
    w = w[~w["wort"].isin(wi.FUNKTIONSWOERTER)]
    return w.groupby(["wort", "zeit"])["n"].sum().reset_index()


with a_ueber:
    if a_ueber.open:
        eindeutig = auswahl.drop_duplicates("gedicht").dropna(subset=["jahrzehnt"])
        je_jz = eindeutig.groupby("jahrzehnt")["woerter"].sum()
        gross = je_jz[je_jz >= MIN_JAHRZEHNT]
        u1, u2, u3 = st.columns([1, 1, 2])
        einheit_u = u1.radio(t("wi_unit"), ["grundform", "wort"], format_func=lambda k: t("wi_unit_" + k), key="w_u_einheit")
        bild = u2.radio(t("wi_ov_view"), ["linien", "kreise"], format_func=lambda k: t("wi_ov_" + k), key="w_u_bild")
        anzahl = u3.slider(t("wi_ov_n"), 5, 25, 10, key="w_u_n")
        if len(gross) < 2:
            st.info(t("wi_ov_none").format(m=f"{MIN_JAHRZEHNT:,}".replace(",", ".")))
        else:
            sel = eindeutig[eindeutig["jahrzehnt"].isin(gross.index)]
            z = ueberblick(marke, tuple(sel["gedicht"]), tuple(sel["jahrzehnt"].astype(int)), einheit_u)
            vl = wi.verlaeufe(z, gross)
            durch = vl[vl["art"] == "durchgehend"]
            unregel = vl[vl["art"].isin(["aufgetaucht", "verschwunden", "luecke"])].nlargest(anzahl, "staerke")
            ART = {"aufgetaucht": t("wi_art_auf"), "verschwunden": t("wi_art_weg"), "luecke": t("wi_art_luecke")}
            unregel = unregel.assign(etikett=[
                f"{w} · " + ART[a].format(v=int(v), b=int(b) + 9) for w, a, v, b in zip(unregel["wort"], unregel["art"],
                                                                             unregel["von"], unregel["bis"])])
            gruppen = [(t("wi_ov_frequent"), durch.nlargest(anzahl, "gesamt").assign(etikett=lambda d: d["wort"])),
                       (t("wi_ov_rare"), durch.nsmallest(anzahl, "gesamt").assign(etikett=lambda d: d["wort"])),
                       (t("wi_ov_irregular"), unregel)]
            zeiten = [int(j) for j in gross.index]
            for titel, g in gruppen:
                st.markdown(f"### {titel}")
                if g.empty:
                    st.caption(t("wi_none"))
                    continue
                gitter = pd.MultiIndex.from_product([g["wort"], gross.index], names=["wort", "zeit"]).to_frame(index=False)
                d = gitter.merge(z, on=["wort", "zeit"], how="left").fillna({"n": 0})
                d["je"] = wi.JE * d["n"] / d["zeit"].map(gross)
                d = d.merge(g[["wort", "etikett", "gesamt"]], on="wort")
                d["zeit"] = d["zeit"].astype(int)
                ordnung = list(g["etikett"])
                tipp = [alt.Tooltip("wort:N", title=t("wi_unit_" + einheit_u)), alt.Tooltip("zeit:O", title=t("wi_decade")),
                        alt.Tooltip("je:Q", title=t("wi_per10k"), format=".2f"), alt.Tooltip("n:Q", title=t("wi_hits"))]
                if bild == "kreise":
                    y = alt.Y("etikett:N", sort=ordnung, title=None, axis=alt.Axis(labelLimit=320))
                    x = alt.X("zeit:O", title=t("wi_decade"), sort=zeiten, axis=alt.Axis(labelAngle=0, orient="top"))
                    linien = alt.Chart(d).mark_rule(color="#e4e4e4").encode(y=y)
                    kreise = alt.Chart(d[d["n"] > 0]).mark_circle(color="#000", opacity=.85).encode(
                        x=x, y=y, size=alt.Size("je:Q", title=t("wi_per10k"), scale=alt.Scale(range=[8, 900]),
                                                legend=None), tooltip=tipp)
                    st.altair_chart(diagramm((linien + kreise).properties(height=30 * len(ordnung) + 30)),
                                    width="stretch")
                else:
                    # one line per word across the decades, as the lines per poet in the comparison;
                    # a click on a word in the legend brings it forward (shift-click for more)
                    legende = alt.Legend(orient="bottom", columns=4, symbolLimit=0, labelLimit=260, columnPadding=24,
                                         symbolStrokeWidth=1.5, symbolType="stroke", title=None)
                    hervor = alt.selection_point(fields=["etikett"], bind="legend")
                    basis_l = alt.Chart(d).encode(
                        x=alt.X("zeit:Q", title=t("wi_decade"), axis=alt.Axis(format="d", labelAngle=0, values=zeiten),
                                scale=alt.Scale(domain=[zeiten[0] - 3, zeiten[-1] + 3], nice=False)),
                        y=alt.Y("je:Q", title=t("wi_per10k")),
                        color=alt.Color("etikett:N", sort=ordnung, scale=alt.Scale(range=["#000", "#888", "#bbb"]),
                                        legend=legende),
                        opacity=alt.condition(hervor, alt.value(1), alt.value(0.12)))
                    linie = basis_l.mark_line(strokeWidth=1.5).encode(
                        strokeDash=alt.StrokeDash("etikett:N", sort=ordnung, legend=legende)).add_params(hervor)
                    punkte = basis_l.mark_point(size=40, filled=True).encode(tooltip=tipp)
                    st.altair_chart(diagramm((linie + punkte).properties(height=340 + 22 * -(-len(ordnung) // 4))),
                                    width="stretch")

# ---------------------------------------------------------------- what comes, what goes


def zeitraum_feld(spalte, titel, vorgabe, key):
    with spalte:
        st.markdown(f"**{titel}**")
        return st.slider(t("year"), lo, hi, vorgabe, key=key) if lo < hi else (lo, hi)


with a_wandel:
    if a_wandel.open:
        mitte = (lo + hi) // 2
        k1, k2 = st.columns(2)
        za = zeitraum_feld(k1, "A", (lo, min(mitte, hi)), "w_za")
        zb = zeitraum_feld(k2, "B", (min(mitte + 1, hi), hi), "w_zb")
        o1, o2, o3, o4 = st.columns(4)
        einheit = o1.radio(t("wi_unit"), ["wort", "grundform"], format_func=lambda k: t("wi_unit_" + k), key="w_einheit")
        zeige = o2.selectbox(t("wi_show"), ["alle", "neu", "weg", "mehr", "weniger"],
                             format_func=lambda k: t("wi_show_" + k), key="w_zeige")
        min_n = o3.number_input(t("wi_min_hits"), 1, 1000, 5, key="w_min_n")
        min_d = o4.number_input(t("wi_min_poets"), 1, 50, 2, key="w_min_d")
        # a poem reprinted within one window counts once there
        ga = auswahl[auswahl["jahr"].between(*za)].drop_duplicates("gedicht")
        gb = auswahl[auswahl["jahr"].between(*zb)].drop_duplicates("gedicht")
        na, nb = int(ga["woerter"].sum()), int(gb["woerter"].sum())
        st.caption(t("wi_ab").format(a=f"{za[0]}–{za[1]}", ga=len(ga), na=f"{na:,}".replace(",", "."),
                                     b=f"{zb[0]}–{zb[1]}", gb=len(gb), nb=f"{nb:,}".replace(",", ".")))
        if not na or not nb:
            st.info(t("wi_empty_window"))
        else:
            v = zeitvergleich(tuple(ga["gedicht"]), na, tuple(gb["gedicht"]), nb, einheit)
            v = v[(v["a"] + v["b"] >= min_n) & (np.maximum(v["dichter_a"], v["dichter_b"]) >= min_d)]
            if zeige == "neu":
                v = v[v["a"] == 0]
            elif zeige == "weg":
                v = v[v["b"] == 0]
            elif zeige == "mehr":
                v = v[(v["log2"] > 0) & (v["g2"] >= 3.84)]
            elif zeige == "weniger":
                v = v[(v["log2"] < 0) & (v["g2"] >= 3.84)]
            v = v.sort_values("g2", ascending=False)
            spalten = {"wort": t("wi_unit_" + einheit), "a_je": f"A {t('wi_per10k')}", "b_je": f"B {t('wi_per10k')}",
                       "log2": "log₂ B/A", "g2": "G²", "a_lo": "A 95 % ↓", "a_hi": "A 95 % ↑",
                       "b_lo": "B 95 % ↓", "b_hi": "B 95 % ↑", "a": f"A {t('wi_hits')}", "b": f"B {t('wi_hits')}",
                       "gedichte_a": f"A {t('poems')}", "gedichte_b": f"B {t('poems')}",
                       "dichter_a": f"A {t('authors')}", "dichter_b": f"B {t('authors')}"}
            v = v.reset_index(drop=True)
            st.caption(t("wi_rows").format(n=len(v)))
            wort_tabelle(v[list(spalten)].rename(columns=spalten), list(v["wort"]),
                         "lexikon" if einheit == "grundform" else "genau", key="w_wandel_tab",
                         hide_index=True, height=520, column_config={
                **{spalten[c]: st.column_config.NumberColumn(format="%.2f")
                   for c in ("a_je", "a_lo", "a_hi", "b_je", "b_lo", "b_hi", "log2")},
                "G²": st.column_config.NumberColumn(format="%.1f")})
            st.download_button(t("wi_download"), v.to_csv(index=False).encode("utf-8"), file_name="wandel.csv",
                               mime="text/csv", key="w_dl_wandel")

# ---------------------------------------------------------------- lexical diversity

with a_vielfalt:
    if a_vielfalt.open:
        o1, o2, o3 = st.columns(3)
        nach = o1.selectbox(t("wi_group"), ["jahrzehnt", "dichter", "band"], key="w_v_nach",
                            format_func={"jahrzehnt": t("wi_decade"), "dichter": t("author"), "band": t("work")}.get)
        einheit_v = o2.radio(t("wi_unit"), ["wort", "grundform"], format_func=lambda k: t("wi_unit_" + k),
                             key="w_v_einheit", horizontal=True)
        umfang = o3.selectbox(t("wi_sample"), [1_000, 5_000, 10_000, 50_000], index=2, key="w_v_umfang",
                              format_func=lambda k: f"{k:,}".replace(",", "."))
        teil = auswahl.dropna(subset=[nach]).drop_duplicates(["gedicht", nach])
        v = diversitaet(tuple(teil["gedicht"]), tuple(teil[nach]), einheit_v, umfang)
        mass = t("wi_expected").format(n=f"{umfang:,}".replace(",", "."))
        if nach == "jahrzehnt" and v["erwartet"].notna().sum() > 1:
            st.altair_chart(diagramm(alt.Chart(v.dropna(subset=["erwartet"])).mark_line(color="#000", point=alt.OverlayMarkDef(color="#000", size=40)).encode(
                x=alt.X("gruppe:O", title=t("wi_decade"), axis=alt.Axis(labelAngle=0)),
                y=alt.Y("erwartet:Q", title=mass, scale=alt.Scale(zero=False)),
                tooltip=[alt.Tooltip("gruppe:O", title=t("wi_decade")), alt.Tooltip("erwartet:Q", title=mass, format=".0f"),
                         alt.Tooltip("woerter:Q", title=t("wi_tokens"))]).properties(height=300)), width="stretch")
        else:
            v = v.sort_values("erwartet", ascending=False, na_position="last")
        spalten = {"gruppe": {"jahrzehnt": t("wi_decade"), "dichter": t("author"), "band": t("work")}[nach],
                   "gedichte": t("poems"), "woerter": t("wi_tokens"), "verschiedene": t("wi_types"),
                   "erwartet": mass, "einmal": t("wi_once")}
        v = v.reset_index(drop=True)
        st.dataframe(v[list(spalten)].rename(columns=spalten), hide_index=True,
                     height=min(520, 38 + 35 * len(v)), column_config={
            mass: st.column_config.NumberColumn(format="%.0f"),
            t("wi_once"): st.column_config.NumberColumn(format="percent")})
        st.download_button(t("wi_download"), v.to_csv(index=False).encode("utf-8"), file_name="diversitaet.csv",
                           mime="text/csv", key="w_dl_vielfalt")

# ---------------------------------------------------------------- the plain word list

with a_liste:
    if a_liste.open:
        einheit_l = st.radio(t("wi_unit"), ["wort", "grundform"], format_func=lambda k: t("wi_unit_" + k),
                             key="w_einheit_l", horizontal=True)
        eindeutig = auswahl.drop_duplicates("gedicht")
        nges = int(eindeutig["woerter"].sum())
        li = zaehlung(eindeutig["gedicht"], einheit_l)
        li["je"] = wi.JE * li["n"] / nges if nges else np.nan
        filt = st.text_input(t("wi_list_filter"), key="w_listfilter", placeholder="-изм, ҳаво")
        if filt.strip():
            teile = [wi.normal(x.strip()) for x in filt.split(",") if x.strip()]
            li = li[li["wort"].map(lambda w: any(
                w.endswith(x[1:]) if x.startswith("-") else w.startswith(x[:-1]) if x.endswith("-") else x in w
                for x in teile))]
        li = li.sort_values("n", ascending=False).reset_index(drop=True)
        st.caption(t("wi_rows").format(n=len(li)))
        spalten = {"wort": t("wi_unit_" + einheit_l), "n": t("wi_hits"), "je": t("wi_per10k"), "gedichte": t("poems"),
                   "dichter": t("authors"), "erstes": t("wi_first"), "letztes": t("wi_last")}
        wort_tabelle(li[list(spalten)].rename(columns=spalten), list(li["wort"]),
                     "lexikon" if einheit_l == "grundform" else "genau", key="w_liste_tab",
                     hide_index=True, height=560, column_config={
            t("wi_per10k"): st.column_config.NumberColumn(format="%.2f"),
            t("wi_first"): st.column_config.NumberColumn(format="%d"),
            t("wi_last"): st.column_config.NumberColumn(format="%d")})
        st.download_button(t("wi_download"), li.to_csv(index=False).encode("utf-8"), file_name="wortliste.csv",
                           mime="text/csv", key="w_dl_liste")

# ---------------------------------------------------------------- the index as files

with a_datei:
    if a_datei.open:
        st.markdown(t("wi_file_txt").format(g=f"{STAND.get('gedichte', 0):,}".replace(",", "."),
                                            f=f"{STAND.get('wortformen', 0):,}".replace(",", "."),
                                            d=STAND.get("erstellt", "?")))
        st.code(wi.__doc__.split("\n\n")[2].strip(), language=None)
        st.code("import pandas as pd\n"
                "w = pd.read_csv('data/wortindex/woerter.tsv.gz', sep='\\t')\n"
                "g = pd.read_csv('data/wortindex/gedichte.tsv', sep='\\t')\n"
                "shab = w[w.wort == 'шаб'].merge(g, on='gedicht')\n"
                "shab.groupby(shab.jahr // 10 * 10).n.sum()", language=None)
        st.download_button(t("wi_download_zip"), wi.als_zip(), file_name="wazan_wortindex.zip",
                           mime="application/zip", key="w_dl_zip")
        # the index is a file of the repository: who keeps the full corpus rebuilds it here after a change
        if KORPUS.exists() and KORPUS.stat().st_mtime > stand_datei():
            st.markdown(f"### {t('wi_rebuild')}")
            st.caption(t("wi_stale"))
            from wazan.ansichten.daten import tabelle
            lokal = len(tabelle())
            sicher = st.checkbox(t("wi_rebuild_sure").format(alt=zahl_t(int(STAND.get("gedichte", 0))), neu=zahl_t(lokal)),
                                 key="w_neu_sicher")
            if st.button(t("wi_rebuild"), disabled=not sicher):
                from wazan.corpus_core import Corpus
                with st.spinner(t("wi_building")):
                    wi.schreiben(Corpus(W / "tajik_corpus").data)
                st.cache_data.clear()
                st.rerun()
