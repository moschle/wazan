"""Words: every word of the corpus with where it occurs, filterable and sortable.

Reads the word index (wazan.wortindex), which is rebuilt here whenever corpus.json has changed.
Frequencies are given per 10,000 words with 95 % intervals; raw counts stand beside them.
"""
import re
import sqlite3
from collections import Counter

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from wazan import WURZEL as W
from wazan import wortfelder as wf
from wazan import wortindex as wi
from wazan.ansichten import verweise
from wazan.ansichten.daten import diagramm, korpus
from wazan.corpus_core import infer_period
from wazan.i18n import t

st.title(t("nav_words"))
KORPUS = W / "tajik_corpus" / "corpus" / "corpus.json"
if not KORPUS.exists():
    st.info(t("empty"))
    st.stop()

stand = wi.korpus_stand(KORPUS)
if not wi.aktuell(wi.DATEI, stand):
    with st.spinner(t("wi_building")):
        wi.bauen(korpus(), wi.DATEI, stand)
    st.cache_data.clear()


def abfrage(sql: str, params=()) -> pd.DataFrame:
    con = sqlite3.connect(f"file:{wi.DATEI}?mode=ro", uri=True)
    try:
        return pd.read_sql_query(sql, con, params=params)
    finally:
        con.close()


@st.cache_data(show_spinner=False)
def einheiten(stand_: str, alle_drucke: bool, nach_druck: bool) -> pd.DataFrame:
    """What is counted: each poem once at its first printing, or every printing.

    year: the dating of the poem where there is one (middle of a range), else the year of
    the printing; nach_druck uses the year of the printing throughout.
    """
    g = abfrage("SELECT nr, hash, gedicht_id, titel, autor, werk_id, werk, ort, druckjahr, jahr, jahr_quelle, "
                "einstufung, art, woerter FROM gedichte")
    if alle_drucke:
        d = abfrage("SELECT nr, werk_id, werk, jahr AS druckjahr, ort FROM drucke")
        g = g.drop(columns=["werk_id", "werk", "druckjahr", "ort"]).merge(d, on="nr")
        g["jahr"] = g["druckjahr"]
    else:
        erste = abfrage("SELECT nr FROM drucke WHERE erster = 1")["nr"]
        g = g[g["nr"].isin(erste)].copy()
        if nach_druck:
            g["jahr"] = g["druckjahr"]
    g["jahrzehnt"] = g["jahr"].map(lambda j: int(j) // 10 * 10 if pd.notna(j) else None)
    g["periode"] = g["jahr"].map(lambda j: infer_period(int(j)) if pd.notna(j) else None)
    return g.reset_index(drop=True)


@st.cache_data(show_spinner=False)
def wortformen(stand_: str) -> pd.DataFrame:
    return abfrage("SELECT w.wnr, w.wort, w.grundform, count(*) AS n FROM woerter w "
                   "JOIN vorkommen v USING (wnr) GROUP BY w.wnr")


@st.cache_data(show_spinner=False)
def treffer_je_gedicht(stand_: str, wnr: tuple) -> pd.DataFrame:
    """Hits per poem (nr) for the word forms wnr."""
    if not wnr:
        return pd.DataFrame({"nr": [], "k": []})
    con = sqlite3.connect(f"file:{wi.DATEI}?mode=ro", uri=True)
    try:
        con.execute("CREATE TEMP TABLE gesucht (wnr INTEGER PRIMARY KEY)")
        con.executemany("INSERT INTO gesucht VALUES (?)", [(int(x),) for x in wnr])
        return pd.read_sql_query("SELECT nr, count(*) AS k FROM vorkommen JOIN gesucht USING (wnr) GROUP BY nr", con)
    finally:
        con.close()


@st.cache_data(show_spinner=False)
def zaehlung(stand_: str, nrs: tuple, einheit: str) -> pd.DataFrame:
    """Counts per word form (or base form) for a set of poems: hits, poems, poets, first and last year."""
    con = sqlite3.connect(f"file:{wi.DATEI}?mode=ro", uri=True)
    try:
        con.execute("CREATE TEMP TABLE auswahl (nr INTEGER PRIMARY KEY)")
        con.executemany("INSERT INTO auswahl VALUES (?)", [(int(x),) for x in nrs])
        spalte = "w.grundform" if einheit == "grundform" else "w.wort"
        return pd.read_sql_query(
            f"SELECT {spalte} AS wort, count(*) AS n, count(DISTINCT v.nr) AS gedichte, "
            "count(DISTINCT g.autor) AS dichter, min(g.jahr) AS erstes, max(g.jahr) AS letztes "
            "FROM vorkommen v JOIN auswahl USING (nr) JOIN woerter w USING (wnr) JOIN gedichte g USING (nr) "
            f"GROUP BY {spalte}", con)
    finally:
        con.close()


# ---------------------------------------------------------------- filters, shared by all tabs

with st.expander(t("wi_filter"), expanded=True):
    s1, s2 = st.columns(2)
    zaehl = s1.radio(t("counting"), ["first", "all"], format_func=lambda k: t("count_" + k), key="w_zaehlung")
    jahrart = s2.radio(t("wi_year_basis"), ["datiert", "druck"], format_func=lambda k: t("wi_year_" + k),
                       key="w_jahrart", disabled=zaehl == "all")
    basis = einheiten(stand, zaehl == "all", jahrart == "druck")
    f1, f2, f3 = st.columns([2, 1, 1])
    dichter = f1.multiselect(t("authors"), sorted(basis["autor"].dropna().unique()), key="w_dichter",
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
    ohne_spanne = st.checkbox(t("wi_exact_only"), key="w_genau", help=t("wi_exact_only_txt"))

auswahl = basis[basis["jahr"].between(von, bis)]
if dichter:
    auswahl = auswahl[auswahl["autor"].isin(dichter)]
if orte:
    auswahl = auswahl[auswahl["ort"].isin(orte)]
if stufe == "free_verse":
    auswahl = auswahl[auswahl["einstufung"] == "free_verse"]
elif stufe == "gebunden":
    auswahl = auswahl[auswahl["einstufung"].isin(["identified", "detection_failed"])]
if ohne_spanne:
    auswahl = auswahl[auswahl["jahr_quelle"] != "spanne"]
st.caption(t("wi_selection").format(g=f"{auswahl['nr'].nunique():,}".replace(",", "."),
                                    w=f"{int(auswahl['woerter'].sum()):,}".replace(",", ".")))

GRUPPEN = {"jahrzehnt": t("wi_decade"), "periode": t("wi_period"), "jahr": t("year")}
a_verlauf, a_wandel, a_liste, a_datei = st.tabs([t("wi_tab_course"), t("wi_tab_change"), t("wi_tab_list"),
                                                t("wi_tab_file")])

# ---------------------------------------------------------------- one word or a few, over time

MODI = ["grundform", "lexikon", "genau", "anfang", "ende", "regex"]


def finden(formen: pd.DataFrame, eingabe: str, modus: str) -> pd.DataFrame:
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


with a_verlauf:
    c1, c2, c3 = st.columns([3, 2, 1])
    eingabe = c1.text_input(t("wi_words"), key="w_eingabe", placeholder="шаб, андар, -ция")
    modus = c2.selectbox(t("wi_mode"), MODI, format_func=lambda k: t("wi_mode_" + k), key="w_modus")
    gruppe = c3.selectbox(t("wi_group"), list(GRUPPEN), format_func=GRUPPEN.get, key="w_gruppe")
    st.caption(t("wi_mode_txt_" + modus))
    getrennt = st.checkbox(t("wi_split_poets"), key="w_getrennt")
    gefunden = finden(wortformen(stand), eingabe, modus) if eingabe.strip() else None
    if gefunden is None:
        st.caption(t("wi_course_txt"))
    elif gefunden.empty:
        st.info(t("wi_none"))
    else:
        tr = treffer_je_gedicht(stand, tuple(gefunden["wnr"]))
        e = auswahl.merge(tr, on="nr", how="left").fillna({"k": 0})
        e = e.dropna(subset=[gruppe])
        schluessel = [gruppe] + (["autor"] if getrennt else [])
        zeilen = []
        for k, g in e.groupby(schluessel):
            k = k if isinstance(k, tuple) else (k,)
            rate, ulo, uhi = wi.rate_mit_intervall(g["k"].to_numpy(), g["woerter"].to_numpy())
            zeilen.append({**dict(zip(schluessel, k)), "je": rate, "lo": ulo, "hi": uhi, "treffer": int(g["k"].sum()),
                           "woerter": int(g["woerter"].sum()), "gedichte": int((g["k"] > 0).sum()),
                           "alle": g["nr"].nunique()})
        z = pd.DataFrame(zeilen)
        if getrennt and not dichter:
            # without a choice of poets: the six with the most words, otherwise the chart is unreadable
            meiste = e.groupby("autor")["woerter"].sum().nlargest(6).index
            z = z[z["autor"].isin(meiste)]
            st.caption(t("wi_top_poets"))
        if gruppe == "periode":
            ordnung = ["early_soviet", "late_soviet", "independence", "contemporary"]
            z["x"] = z["periode"].map(lambda p: t("period_" + p) if t("period_" + p) != "period_" + p else p)
            z["stueck"] = 0
            x = alt.X("x:N", title=GRUPPEN[gruppe], sort=[t("period_" + p) for p in ordnung],
                      axis=alt.Axis(labelAngle=0))
        else:
            # years and decades to scale, so that a gap in the corpus shows as a gap
            z["x"] = z[gruppe].astype(int)
            # a decade or year without poems breaks the line instead of bridging the gap
            schritt = 10 if gruppe == "jahrzehnt" else 1
            z = z.sort_values((["autor"] if getrennt else []) + ["x"])
            z["stueck"] = (z.groupby("autor")["x"] if getrennt else z["x"]).diff().gt(schritt).cumsum()
            x = alt.X("x:Q", title=GRUPPEN[gruppe], axis=alt.Axis(format="d", labelAngle=0,
                      tickMinStep=10 if gruppe == "jahrzehnt" else 1),
                      scale=alt.Scale(domain=[int(z["x"].min()) - 2, int(z["x"].max()) + 2], nice=False))
        farbe = alt.Color("autor:N", title=t("author"),
                          scale=alt.Scale(range=["#000", "#777", "#bbb", "#444", "#999"])) if getrennt else alt.value("#000")
        tipp = [alt.Tooltip("x:N", title=GRUPPEN[gruppe]), alt.Tooltip("je:Q", title=t("wi_per10k"), format=".2f"),
                alt.Tooltip("lo:Q", title="95 % ↓", format=".2f"), alt.Tooltip("hi:Q", title="95 % ↑", format=".2f"),
                alt.Tooltip("treffer:Q", title=t("wi_hits")), alt.Tooltip("woerter:Q", title=t("wi_words_total")),
                alt.Tooltip("gedichte:Q", title=t("wi_poems_with"))] + (
            [alt.Tooltip("autor:N", title=t("author"))] if getrennt else [])
        # the interval as a bar at every point, and as a band where points follow without a gap
        striche = alt.Chart(z).mark_rule(strokeWidth=1).encode(
            x=x, y=alt.Y("lo:Q", title=t("wi_per10k")), y2="hi:Q",
            color=farbe if getrennt else alt.value("#999"))
        band = striche if getrennt else striche + alt.Chart(z).mark_area(opacity=.12, color="#000").encode(
            x=x, y="lo:Q", y2="hi:Q", detail="stueck:N")
        linie = alt.Chart(z).mark_line(point=True, strokeWidth=1.5).encode(
            x=x, y=alt.Y("je:Q", title=t("wi_per10k")), color=farbe, tooltip=tipp,
            detail="stueck:N")
        st.altair_chart(diagramm((band + linie).properties(height=340)), use_container_width=True)
        st.caption(t("wi_ci_txt"))
        tab = z.drop(columns=["x", "stueck"], errors="ignore").rename(columns={
            "jahrzehnt": t("wi_decade"), "periode": t("wi_period"), "jahr": t("year"), "autor": t("author"),
            "je": t("wi_per10k"), "lo": "95 % ↓", "hi": "95 % ↑", "treffer": t("wi_hits"),
            "woerter": t("wi_words_total"), "gedichte": t("wi_poems_with"), "alle": t("poems")})
        st.dataframe(tab, hide_index=True, column_config={
            c: st.column_config.NumberColumn(format="%.2f") for c in (t("wi_per10k"), "95 % ↓", "95 % ↑")})
        with st.expander(t("wi_forms").format(n=len(gefunden))):
            st.dataframe(gefunden[["wort", "grundform", "n"]].sort_values("n", ascending=False).rename(
                columns={"wort": t("wi_form"), "grundform": t("wi_lemma"), "n": t("wi_hits")}), hide_index=True)

        st.markdown(f"### {t('wi_attestations')}")
        nrs = set(e.loc[e["k"] > 0, "nr"])
        if nrs:
            con = sqlite3.connect(f"file:{wi.DATEI}?mode=ro", uri=True)
            try:
                con.execute("CREATE TEMP TABLE gesucht (wnr INTEGER PRIMARY KEY)")
                con.executemany("INSERT INTO gesucht VALUES (?)", [(int(x),) for x in gefunden["wnr"]])
                bel = pd.read_sql_query(
                    "SELECT substr(g.hash, 1, 16) || '.' || v.vers || '.' || v.stelle AS beleg, v.nr, "
                    "coalesce(v.gedruckt, w.wort) AS form, g.gedicht_id, g.titel, g.autor, vs.text AS vers "
                    "FROM vorkommen v JOIN gesucht USING (wnr) JOIN woerter w USING (wnr) "
                    "JOIN gedichte g USING (nr) JOIN verse vs ON vs.nr = v.nr AND vs.vers = v.vers", con)
            finally:
                con.close()
            orte_jahre = e[["nr", "jahr", "ort", "werk"]].drop_duplicates("nr")
            bel = bel[bel["nr"].isin(nrs)].merge(orte_jahre, on="nr").sort_values(["jahr", "autor", "gedicht_id"])
            bel["titel"] = bel["titel"].fillna("")
            bel = bel[["beleg", "form", "vers", "titel", "autor", "jahr", "ort", "werk", "gedicht_id"]].reset_index(drop=True)
            st.caption(t("wi_attest_txt").format(n=len(bel)))
            zeigen = bel.head(2000).rename(columns={
                "beleg": t("wi_key"), "form": t("wi_form"), "vers": t("wi_verse"), "titel": t("title"),
                "autor": t("author"), "jahr": t("year"), "ort": t("city"), "werk": t("work"), "gedicht_id": "ID"})
            verweise.tabelle(zeigen, {None: lambda i: ("gedicht", bel.at[i, "gedicht_id"])}, key="w_belege",
                             hide_index=True, column_config={t("year"): st.column_config.NumberColumn(format="%d")})
            st.download_button(t("wi_download"), bel.to_csv(index=False).encode("utf-8"),
                               file_name="belege.csv", mime="text/csv")

# ---------------------------------------------------------------- what comes, what goes


def zeitraum_feld(spalte, titel, vorgabe, key):
    with spalte:
        st.markdown(f"**{titel}**")
        return st.slider(t("year"), lo, hi, vorgabe, key=key) if lo < hi else (lo, hi)


with a_wandel:
    st.caption(t("wi_change_txt"))
    mitte = (lo + hi) // 2
    k1, k2 = st.columns(2)
    za = zeitraum_feld(k1, "A", (lo, min(mitte, hi)), "w_za")
    zb = zeitraum_feld(k2, "B", (min(mitte + 1, hi), hi), "w_zb")
    o1, o2, o3, o4 = st.columns(4)
    einheit = o1.radio(t("wi_unit"), ["wort", "grundform"], format_func=lambda k: t("wi_unit_" + k), key="w_einheit")
    zeige = o2.selectbox(t("wi_show"), ["alle", "neu", "weg", "mehr", "weniger"],
                         format_func=lambda k: t("wi_show_" + k), key="w_zeige")
    min_n = o3.number_input(t("wi_min_hits"), 1, 1000, 5, key="w_min_n")
    min_d = o4.number_input(t("wi_min_poets"), 1, 50, 2, key="w_min_d", help=t("wi_min_poets_txt"))
    ga, gb = auswahl[auswahl["jahr"].between(*za)], auswahl[auswahl["jahr"].between(*zb)]
    # a poem reprinted within one window counts once there (the counts below are per poem)
    na = int(ga.drop_duplicates("nr")["woerter"].sum())
    nb = int(gb.drop_duplicates("nr")["woerter"].sum())
    st.caption(t("wi_ab").format(a=f"{za[0]}–{za[1]}", ga=ga["nr"].nunique(), na=f"{na:,}".replace(",", "."),
                                 b=f"{zb[0]}–{zb[1]}", gb=gb["nr"].nunique(), nb=f"{nb:,}".replace(",", ".")))
    if not na or not nb:
        st.info(t("wi_empty_window"))
    else:
        ca = zaehlung(stand, tuple(sorted(set(ga["nr"]))), einheit).set_index("wort")
        cb = zaehlung(stand, tuple(sorted(set(gb["nr"]))), einheit).set_index("wort")
        v = pd.DataFrame(wi.vergleich(Counter(ca["n"].to_dict()), na, Counter(cb["n"].to_dict()), nb,
                                      Counter(ca["gedichte"].to_dict()), Counter(cb["gedichte"].to_dict()),
                                      Counter(ca["dichter"].to_dict()), Counter(cb["dichter"].to_dict())))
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
        spalten = {"wort": t("wi_unit_" + einheit), "a_je": f"A {t('wi_per10k')}", "a_lo": "A 95 % ↓",
                   "a_hi": "A 95 % ↑", "b_je": f"B {t('wi_per10k')}", "b_lo": "B 95 % ↓", "b_hi": "B 95 % ↑",
                   "log2": "log₂ B/A", "g2": "G²", "a": f"A {t('wi_hits')}", "b": f"B {t('wi_hits')}",
                   "gedichte_a": f"A {t('poems')}", "gedichte_b": f"B {t('poems')}",
                   "dichter_a": f"A {t('authors')}", "dichter_b": f"B {t('authors')}"}
        st.caption(t("wi_rows").format(n=len(v)))
        st.dataframe(v[list(spalten)].rename(columns=spalten), hide_index=True, height=520, column_config={
            **{spalten[c]: st.column_config.NumberColumn(format="%.2f")
               for c in ("a_je", "a_lo", "a_hi", "b_je", "b_lo", "b_hi", "log2")},
            "G²": st.column_config.NumberColumn(format="%.1f")})
        st.download_button(t("wi_download"), v.to_csv(index=False).encode("utf-8"), file_name="wandel.csv",
                           mime="text/csv", key="w_dl_wandel")
        st.caption(t("wi_g2_txt"))

# ---------------------------------------------------------------- the plain word list

with a_liste:
    einheit_l = st.radio(t("wi_unit"), ["wort", "grundform"], format_func=lambda k: t("wi_unit_" + k),
                         key="w_einheit_l", horizontal=True)
    nges = int(auswahl.drop_duplicates("nr")["woerter"].sum())
    li = zaehlung(stand, tuple(sorted(set(auswahl["nr"]))), einheit_l)
    li["je"] = wi.JE * li["n"] / nges if nges else np.nan
    filt = st.text_input(t("wi_list_filter"), key="w_listfilter", placeholder="-изм, ҳаво")
    if filt.strip():
        teile = [wi.normal(x.strip()) for x in filt.split(",") if x.strip()]
        li = li[li["wort"].map(lambda w: any(
            w.endswith(x[1:]) if x.startswith("-") else w.startswith(x[:-1]) if x.endswith("-") else x in w
            for x in teile))]
    li = li.sort_values("n", ascending=False)
    st.caption(t("wi_rows").format(n=len(li)))
    spalten = {"wort": t("wi_unit_" + einheit_l), "n": t("wi_hits"), "je": t("wi_per10k"), "gedichte": t("poems"),
               "dichter": t("authors"), "erstes": t("wi_first"), "letztes": t("wi_last")}
    st.dataframe(li[list(spalten)].rename(columns=spalten), hide_index=True, height=560, column_config={
        t("wi_per10k"): st.column_config.NumberColumn(format="%.2f"),
        t("wi_first"): st.column_config.NumberColumn(format="%d"),
        t("wi_last"): st.column_config.NumberColumn(format="%d")})
    st.download_button(t("wi_download"), li.to_csv(index=False).encode("utf-8"), file_name="wortliste.csv",
                       mime="text/csv", key="w_dl_liste")

# ---------------------------------------------------------------- the index as a file

with a_datei:
    st.markdown(t("wi_file_txt").format(pfad=wi.DATEI))
    st.code("SELECT beleg, gedruckt, autor, jahr, ort, werk, titel\nFROM belege\nWHERE grundform = 'шаб'\n"
            "ORDER BY jahr;", language=None)
    st.code(wi.SCHEMA.strip(), language=None)
