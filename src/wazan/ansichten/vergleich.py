import difflib
import html
from collections import Counter

import altair as alt
import pandas as pd
import streamlit as st

from wazan import wortfelder as wf
from wazan.ansichten import verweise
from wazan.ansichten.daten import SCHRIFT, abdruck_tabelle, diagramm, korpus, korpus_objekt, stand
from wazan.corpus_analysis import compare_groups, group_poems, profile_groups
from wazan.corpus_core import GEAENDERT, abdruck_arten
from wazan.i18n import prozent, t, zahl


# everything computed from the corpus is kept until the corpus or a reading changes (stand)
@st.cache_data(show_spinner=False, max_entries=6)
def profile(zeitpunkt, by, alle):
    return profile_groups(korpus_objekt(), by, alle)


@st.cache_data(show_spinner=False, max_entries=6)
def gruppen(zeitpunkt, by, alle):
    return sorted(group_poems(korpus_objekt(), by, alle))


@st.cache_data(show_spinner=False, max_entries=20)
def zwei_gruppen(zeitpunkt, by, a, b, alle):
    return compare_groups(korpus_objekt(), by, a, b, alle)


@st.cache_resource(show_spinner=False, max_entries=2)
def drucke(zeitpunkt, alle):
    """Every poem once per printing that counts, with the text of that printing (read only)."""
    d = korpus()
    index = {p["id"]: p for p in d["poems"]}
    gedichte = []
    for p in d["poems"]:
        belege = {a.get("work_id"): a for a in reversed(p.get("attestations") or [])}
        arten = abdruck_arten(p, d, index)
        if not alle:
            arten = [x for x in arten[:1] if x[1] != "wieder"]
        for i, (w, art) in enumerate(arten):
            text = belege.get(w, {}).get("text") if i and art == "fassung" else None
            gedichte.append({"id": p["id"], "title": p["title"], "author_id": p["author_id"], "work_id": w,
                             "text": text or p["text"]})
    return gedichte


@st.cache_data(show_spinner=False, max_entries=20)
def wortfeld_zaehlung(zeitpunkt, aktiv, by, alle):
    """Hits per group and the list of every hit, for the chosen fields."""
    WK = korpus()["works"]
    gedichte = drucke(zeitpunkt, alle)

    def gruppe(p):
        """Volumes and authors by their id, so that two volumes of the same title stay apart."""
        w = WK.get(p["work_id"], {})
        return {"work": p["work_id"], "author": p["author_id"],
                "year": w.get("composition_year") or w.get("publication_year") or "?"}[by]
    z = wf.korpus_zaehlung(gedichte, aktiv, gruppe)
    treffer = [{"id": p["id"], "wid": p["work_id"], "title": p["title"],
                "work": WK.get(p["work_id"], {}).get("title", ""), "nr": nr, "feld": f, "vers": vers,
                "formen": ", ".join(formen)}
               for p in gedichte for f, r in wf.treffer(p["text"], aktiv).items()
               for nr, vers, formen in r["verse"]]
    return z, treffer


@st.cache_resource(show_spinner=False, max_entries=1)
def fassungs_paare(zeitpunkt):
    """One entry per pair: title, earlier work, later work, both texts, the relation, the ids (read only)."""
    d = korpus()
    P, WK = {p["id"]: p for p in d["poems"]}, d["works"]
    paare, gesehen = [], set()
    for p in d["poems"]:
        for v in p.get("fassungen") or []:
            k = tuple(sorted((p["id"], v["poem_id"])))
            if k not in gesehen and v["poem_id"] in P:
                gesehen.add(k)
                o = P[v["poem_id"]]
                paare.append((p["title"], WK[p["work_id"]]["title"], WK[o["work_id"]]["title"], p["text"], o["text"], v,
                              (p["id"], p["work_id"], o["work_id"])))
        for a in p.get("attestations") or []:  # reprints whose wording changed (full comparison)
            if a.get("beziehung") in GEAENDERT and a.get("text"):
                paare.append((p["title"], WK[p["work_id"]]["title"], WK.get(a["work_id"], {}).get("title", "?"),
                              p["text"], a["text"], a, (p["id"], p["work_id"], a["work_id"])))
    return paare


ZEIT = stand()

st.title(t("nav_compare"))
corpus = korpus_objekt()
if not corpus.data["poems"]:
    st.info(t("empty"))
    st.stop()

GRUPPEN = {"work": t("work"), "author": t("author"), "decade": t("year")}
zaehlung = st.radio(t("counting"), ["first", "all"], format_func=lambda k: t("count_" + k),
                    horizontal=True, key="v_zaehlung")
alle = zaehlung == "all"
st.caption(t("count_txt_" + zaehlung))
# only the open tab runs: on a corpus of thousands of poems every tab costs seconds
a_ueb, a_prof, a_vgl, a_wf, a_fas = st.tabs([t("overview"), t("profiles"), t("two_groups"), t("word_fields"), t("versions")],
                                            key="v_reiter", on_change="rerun")

with a_ueb:
    if a_ueb.open:
        abd = abdruck_tabelle()
        df = abd if alle else abd[abd["first"]]
        st.markdown(f"### {t('timeline')}")
        ansicht = st.radio(t("tl_view"), ["linien", "baende"], format_func=lambda k: t("tl_" + k),
                           horizontal=True, key="v_ansicht")
        # one row per volume: counts and the values that can be compared
        WERTE = {
            "frei": (t("free_share"), True), "frei_ohne": (t("free_share_single"), True), "frei_zeilen": (t("free_share_lines"), True),
            "nimai": (t("nimai_share"), True), "reim": (t("rhyme_cont_share"), True),
            "frei_ohne_reim": (t("free_no_rhyme_share"), True),
            "zeilen": (t("lines_mean"), False), "mtld": ("MTLD (Median)", False)}

        def band_werte(g):
            frei = g["status"] == "free_verse"
            z = g["lines"].fillna(0)
            return pd.Series({
                "n": len(g), "kurz": bool(g["lines"].median() <= 4) if g["lines"].notna().any() else False,
                "frei": 100 * frei.mean(),
                "frei_ohne": 100 * frei[~g["single"].astype(bool)].mean() if not g["single"].all() else None, "frei_zeilen": 100 * z[frei].sum() / z.sum() if z.sum() else None,
                "nimai": 100 * (frei & (g["foot_share"].fillna(0) >= 0.7)).mean(),
                "reim": 100 * (g["end_rhyme"] == "continuous").mean(),
                "frei_ohne_reim": 100 * (frei & (g["end_rhyme"] != "continuous")).mean(),
                "zeilen": g["lines"].mean(), "mtld": g["mtld"].median()})
        @st.cache_data(show_spinner=False, max_entries=2)
        def baende(zeitpunkt, alle_abdrucke):
            quelle = abd if alle_abdrucke else abd[abd["first"]]
            return (quelle.dropna(subset=["year"]).groupby(["author", "wid", "work", "year"])
                    .apply(band_werte, include_groups=False).reset_index())
        bd = baende(ZEIT, alle).copy()
        bd["year"] = bd["year"].astype(int)
        bd["n"] = bd["n"].astype(int)
        farbe = alt.Scale(range=["#000", "#888", "#bbb"])

        if ansicht == "linien":
            c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
            # with many poets the lines run together: choose who is shown, or click a name in the legend
            alle_namen = list(bd.groupby("author")["n"].sum().sort_values(ascending=False).index)
            gezeigt = c1.multiselect(t("authors_cap"), alle_namen, placeholder=t("tl_alle_dichter"),
                                     key="v_linien_wahl")
            massstab = c2.checkbox(t("tl_massstab"), key="v_massstab", help=t("tl_massstab_txt"))
            # volumes of one author in one year are one point, weighed by their poems; a point is hollow
            # when only volumes of short forms (median at most 4 lines) stand behind it
            def jahr(g):
                return pd.Series({"n": g["n"].sum(), "pct": round((g["frei"] * g["n"]).sum() / g["n"].sum(), 1),
                                  "kurz": bool(g["kurz"].all()),
                                  "baende": "; ".join(f"{w} ({n})" for w, n in zip(g["work"], g["n"]))})
            z = bd[bd["author"].isin(gezeigt or alle_namen)].groupby(["author", "year"]).apply(
                jahr, include_groups=False).reset_index()
            z["anteil"] = z["pct"].map(lambda x: prozent(x / 100, 1))
            tipp = [alt.Tooltip("author:N", title=t("author")), alt.Tooltip("year:O", title=t("year")),
                    alt.Tooltip("n:Q", title=t("poems")), alt.Tooltip("anteil:N", title=t("free_share")),
                    alt.Tooltip("baende:N", title=t("volumes"))]
            # the legend below the chart, in columns, every name visible; a click on a name brings that
            # poet forward (shift-click for more), a double click shows all again
            legende = alt.Legend(orient="bottom", columns=4, symbolLimit=0, labelLimit=220, columnPadding=24,
                                 symbolStrokeWidth=1.5, symbolType="stroke", title=None)
            hervor = alt.selection_point(fields=["author"], bind="legend")
            basis = alt.Chart(z).encode(
                x=(alt.X("year:Q", title=t("year"), axis=alt.Axis(format="d", labelAngle=0),
                         scale=alt.Scale(domain=[int(z["year"].min()) - 1, int(z["year"].max()) + 1]))
                   if massstab else alt.X("year:O", title=t("year"), axis=alt.Axis(labelAngle=0))),
                y=alt.Y("pct:Q", title=t("share_free_pct"), scale=alt.Scale(domain=[0, 100])),
                color=alt.Color("author:N", title=t("author"), scale=farbe, legend=legende),
                opacity=alt.condition(hervor, alt.value(1), alt.value(0.12)))
            linie = basis.mark_line(strokeWidth=1.5).encode(
                strokeDash=alt.StrokeDash("author:N", title=t("author"), legend=legende)).add_params(hervor)
            voll = basis.mark_point(size=45, filled=True).encode(tooltip=tipp).transform_filter("!datum.kurz")
            hohl = basis.mark_point(size=45, fill="white", strokeWidth=1.5).encode(
                tooltip=tipp).transform_filter("datum.kurz")
            st.space("small")
            st.altair_chart(diagramm((linie + voll + hohl).properties(height=400 + 22 * -(-len(set(z["author"])) // 4))), use_container_width=True)
            st.caption(t("tl_linien_txt"))
        else:
            c1, c2 = st.columns(2)
            # one author against all others is the purpose of this view; the small multiples are the option
            namen_n = bd.groupby("author")["n"].sum().sort_values(ascending=False)
            dichter = c2.selectbox(t("author"), list(namen_n.index) + [""],
                                   format_func=lambda x: x or t("tl_all_small"), key="v_dichter")
            wahl = ["alle"] + list(WERTE) if dichter else list(WERTE)
            wert = c1.selectbox(t("tl_value"), wahl, key="v_wert",
                                format_func=lambda k: t("tl_alle_werte") if k == "alle" else WERTE[k][0])
            groesse = alt.Size("n:Q", title=t("poems"), scale=alt.Scale(range=[20, 400]),
                               legend=alt.Legend(orient="top", direction="horizontal"))
            jahre = bd.loc[bd["n"] >= 5, "year"]
            x = alt.X("year:Q", title=t("year"), axis=alt.Axis(format="d", labelAngle=0),
                      scale=alt.Scale(domain=[int(jahre.min()) - 1, int(jahre.max()) + 1]))

            def mittel(g):
                return pd.Series({"w": (g["w"] * g["n"]).sum() / g["n"].sum()})

            def feld(eigen, wert, achse=True):
                """The volumes of one author over the faint volumes of all others, with the line of the
                yearly means weighed by poems."""
                titel, prozentwert = WERTE[wert]
                daten = bd[(bd["n"] >= 5) & bd[wert].notna()].copy()
                daten["w"] = daten[wert].round(1)
                y = alt.Y("w:Q", title=(titel + (" (%)" if prozentwert else "")) if achse else None,
                          scale=alt.Scale(domain=[0, 100]) if prozentwert else alt.Scale(zero=False))
                tipp = [alt.Tooltip("author:N", title=t("author")), alt.Tooltip("work:N", title=t("work")),
                        alt.Tooltip("year:Q", title=t("year"), format="d"), alt.Tooltip("n:Q", title=t("poems")),
                        alt.Tooltip("w:Q", title=titel)]
                andere = alt.Chart(daten[daten["author"] != eigen]).mark_circle(color="#ddd", opacity=0.7).encode(
                    x=x, y=y, size=groesse)
                e = daten[daten["author"] == eigen]
                linie = alt.Chart(e.groupby("year").apply(mittel, include_groups=False).reset_index()).mark_line(
                    color="#000", strokeWidth=1).encode(x=x, y="w:Q")
                voll = alt.Chart(e[~e["kurz"]]).mark_circle(color="#000", opacity=1).encode(
                    x=x, y=y, size=groesse, tooltip=tipp)
                hohl = alt.Chart(e[e["kurz"]]).mark_point(color="#000", fill="white", strokeWidth=1.5,
                                                          opacity=1).encode(x=x, y=y, size=groesse, tooltip=tipp)
                return andere + linie + voll + hohl

            def raster(felder):
                reihen = [felder[i:i + 3] for i in range(0, len(felder), 3)]
                return diagramm(alt.vconcat(*[alt.hconcat(*r, spacing=12) for r in reihen])
                                .configure_title(font=SCHRIFT, fontSize=14, fontWeight="normal", anchor="start"))

            if dichter and wert == "alle":
                # an overview of one author: every value at once, each against all others
                st.markdown(f"**{dichter}**")
                st.altair_chart(raster([feld(dichter, k, achse=False).properties(width=140, height=140,
                                                                                  title=WERTE[k][0])
                                        for k in WERTE]), use_container_width=False)
            elif dichter:
                st.altair_chart(diagramm(feld(dichter, wert).properties(height=380, title=dichter)),
                                use_container_width=True)
            else:
                st.altair_chart(raster([feld(n, wert).properties(width=140, height=140, title=n)
                                        for n in namen_n.index]), use_container_width=False)
            st.caption(t("tl_baende_txt"))

        def balken(daten, spalte):
            """Horizontal bars of counts, one row per value, whole numbers on the axis."""
            return diagramm(alt.Chart(daten).mark_bar(color="#000", size=14).encode(
                x=alt.X("n:Q", title=t("poems"), axis=alt.Axis(tickMinStep=1, format="d")),
                y=alt.Y(f"{spalte}:N", sort="-x", title=None, axis=alt.Axis(labelLimit=260)),
                tooltip=[alt.Tooltip(f"{spalte}:N", title=" "), alt.Tooltip("n:Q", title=t("poems"))])
                .properties(height=alt.Step(26)))

        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"### {t('metres')}")
            m = df[df["meter"] != ""]["meter"].str.split().str[:2].str.join(" ").value_counts().head(12).reset_index()
            m.columns = ["meter", "n"]
            st.altair_chart(balken(m, "meter"), use_container_width=True)
        with c2:
            st.markdown(f"### {t('forms')}")
            s = df["status"].value_counts().reset_index()
            s.columns = ["status", "n"]
            s["status"] = s["status"].map(lambda x: t("status_" + x) if x else "?")
            s = s.groupby("status", as_index=False)["n"].sum()
            st.altair_chart(balken(s, "status"), use_container_width=True)

        st.markdown(f"### {t('volumes')}")
        st.caption(t("volumes_txt"))

        def frei(x):
            return (x == "free_verse").mean() if len(x) else None
        baende = []
        for (wid, aid, au_, wk_, jahr), g in abd.groupby(["wid", "aid", "author", "work", "year"], dropna=False, sort=False):
            teil = {k: g[g["kind"] == k] for k in ("erst", "fassung", "wieder")}
            baende.append({"wid": wid, "aid": aid, "author": au_, "work": wk_ + (f" ({t('draft')})" if g["draft"].any() and t("draft") not in wk_ else ""),
                           "year": jahr, "n": len(g), **{k: len(v) for k, v in teil.items()},
                           **{"frei_" + k: frei(v["status"]) for k, v in teil.items()}})
        baende = pd.DataFrame(baende).sort_values(["author", "year", "work"], kind="stable").reset_index(drop=True)
        anteil = {"frei_" + k: (lambda x: "" if pd.isna(x) else prozent(x)) for k in ("erst", "fassung", "wieder")}
        st.caption(t("click_opens"))
        verweise.tabelle(baende.drop(columns=["wid", "aid"]).style.format(
                             {**anteil, "year": lambda x: "" if pd.isna(x) else str(int(x))}),
                         {"author": lambda i: ("autor", baende.iloc[i]["aid"]), None: lambda i: ("band", baende.iloc[i]["wid"])},
                     key="v_baende", column_config={"author": t("author"), "work": t("work"), "year": t("year"),
                                    "n": t("poems_in_volume"), "erst": t("first_prints"), "fassung": t("changed_versions"),
                                    "wieder": t("reprints"), "frei_erst": t("free_first"),
                                    "frei_fassung": t("free_versions"), "frei_wieder": t("free_reprints")},
                     hide_index=True, use_container_width=True)


with a_prof:
    if a_prof.open:
        by = st.selectbox(t("group_by"), list(GRUPPEN), format_func=GRUPPEN.get, key="p_by")
        rows = []
        for name, d in profile(ZEIT, by, alle).items():
            n = d["n_poems"]
            rows.append({GRUPPEN[by]: str(name), t("poems"): n,
                         t("free_share"): d["meter_status"].get("free_verse", 0) / n if n else None,
                         t("free_share_single"): d["free_share_without_single"],
                         t("free_share_lines"): d["free_lines_share"],
                         t("verse_lines"): d["lines_total"], t("parts"): d["parts"],
                         t("radif"): d["radif_share"],
                         "MTLD (Median)": d["numeric"]["mtld"]["median"]})
        st.caption(t("parts_txt") + (" " + t("click_opens") if by != "decade" else ""))
        dd = korpus()
        # a name links only if it names one volume or author: the profile pools volumes of the same title
        namen = ([(w.get("title"), k) for k, w in dd["works"].items()] if by == "work" else
                 [(a.get("name"), k) for k, a in dd["authors"].items()] if by == "author" else [])
        zahl_namen = Counter(n for n, _ in namen)
        ids = {n: k for n, k in namen if zahl_namen[n] == 1}
        verweise.tabelle(pd.DataFrame(rows).style.format({t("free_share"): prozent, t("radif"): prozent,
                                                      t("free_share_single"): lambda x: "" if x is None or pd.isna(x) else prozent(x),
                                                      t("free_share_lines"): lambda x: "" if x is None or pd.isna(x) else prozent(x),
                                                      "MTLD (Median)": lambda x: zahl(x, 1)}),
                         {None: lambda i: ({"work": "band", "author": "autor"}.get(by), ids.get(rows[i][GRUPPEN[by]]))},
                         key="p_tab", hide_index=True, use_container_width=True)

with a_vgl:
    if a_vgl.open:
        by = st.selectbox(t("group_by"), list(GRUPPEN), format_func=GRUPPEN.get, key="v_by")
        gr = gruppen(ZEIT, by, alle)
        if len(gr) >= 2:
            c1, c2 = st.columns(2)
            a = c1.selectbox(t("group_a"), gr, index=0, key="v_a")
            b = c2.selectbox(t("group_b"), gr, index=1, key="v_b")
            if a != b:
                res = zwei_gruppen(ZEIT, by, a, b, alle)
                if alle:
                    st.caption(t("no_test_all"))
                elif res["underpowered"]:
                    st.caption(t("few"))
                # fixed internal keys: a group may be called like a header ("d", "Größe")
                werte = pd.DataFrame([{
                    "groesse": t("f_" + k), "a": v["a"]["mean"], "b": v["b"]["mean"],
                    "d": (v.get("test") or {}).get("cohens_d")} for k, v in res["features"].items()],
                    ).astype({"a": float, "b": float, "d": float})
                mit_d = bool(werte["d"].notna().any())  # an effect size only where a test was computed
                if not mit_d:
                    werte = werte.drop(columns="d")
                st.dataframe(werte.style.format(zahl, subset=list(werte.columns[1:])),
                             column_config={"groesse": t("feature"), "a": f"A \\ {a}", "b": f"B \\ {b}"},
                             hide_index=True, use_container_width=True)
                st.caption(t("mean_values") + (" " + t("cohen") if mit_d else ""))

with a_wf:
    if a_wf.open:
        st.write(t("wf_txt"))
        felder = wf.laden()
        namen = list(felder)
        c1, c2 = st.columns([2, 1])
        wahl = c1.multiselect(t("fields"), namen, default=namen[-4:], key="wf_wahl")
        by = c2.selectbox(t("group_by"), ["work", "author", "year"],
                          format_func=lambda k: {"work": t("work"), "author": t("author"), "year": t("year")}[k], key="wf_by")
        suche = st.text_input(t("search"), key="wf_suche")
        aktiv = {n: felder[n] for n in wahl}
        if suche.strip():
            aktiv[suche.strip()] = [w.strip() for w in suche.split(",") if w.strip()]
        d = korpus()
        WK, AU = d["works"], d["authors"]

        def gruppen_name(g):
            return {"work": lambda: WK.get(g, {}).get("title", "?"),
                    "author": lambda: AU.get(g, {}).get("name", "?")}.get(by, lambda: str(g))()
        if aktiv:
            # counted by printing, a poem counts once in every work that carries it
            # (a version kept as an attestation with its own wording); else each poem once, at its first printing
            z, treffer = wortfeld_zaehlung(ZEIT, aktiv, by, alle)
            spalten = {f"f{i}": f for i, f in enumerate(aktiv)}  # internal keys: a search may be called like a header
            reihen = sorted(z, key=lambda g: (gruppen_name(g), str(g)))
            if by != "year":
                st.caption(t("click_opens"))
            verweise.tabelle(pd.DataFrame([{"gruppe": gruppen_name(g), **{k: z[g][f]["gesamt"] for k, f in spalten.items()}}
                                           for g in reihen]),
                             {None: lambda i: ({"work": "band", "author": "autor"}.get(by), reihen[i])},
                             key="wf_tab", column_config={"gruppe": GRUPPEN.get(by, t("year")), **spalten},
                             hide_index=True, use_container_width=True)
            with st.expander(t("every_hit")):
                if treffer:
                    th = pd.DataFrame(treffer)
                    st.caption(f"{len(th)} {t('hits')} \\ {t('click_opens')}")
                    verweise.tabelle(th.drop(columns=["id", "wid"]),
                                     {"work": lambda i: ("band", th.iloc[i]["wid"]), None: lambda i: ("gedicht", th.iloc[i]["id"])},
                                     key="wf_treffer", hide_index=True, use_container_width=True,
                                     column_config={"title": t("poem"), "work": t("work"), "nr": t("nr"),
                                                    "feld": t("field"), "vers": t("line"), "formen": t("forms_found")})
        with st.expander(t("edit_field")):
            alt = st.selectbox(t("fields"), [""] + namen, format_func=lambda x: x or t("new_field"), key="wf_alt")
            name = st.text_input(t("name"), alt, key="wf_name")
            woerter = st.text_area(t("words"), "\n".join(felder.get(alt, [])), key="wf_woerter")
            if st.button(t("save")) and name.strip():
                neu = dict(felder)
                if alt and alt != name:
                    neu.pop(alt, None)
                neu[name.strip()] = [w for w in woerter.replace(",", "\n").splitlines() if w.strip()]
                wf.speichern(neu)
                st.rerun()

with a_fas:
    if a_fas.open:
        st.write(t("versions_txt"))
        paare = list(fassungs_paare(ZEIT))
        if paare:
            arten = sorted({x[5]["beziehung"] for x in paare})
            wahl = st.multiselect(t("relation"), arten, format_func=lambda k: t("rel_" + k), placeholder=t("all"), key="f_art")
            paare = [x for x in paare if not wahl or x[5]["beziehung"] in wahl]
            paare.sort(key=lambda x: -(x[5].get("geaendert") or 1 - x[5].get("wortuebereinstimmung", 0)))
        if paare:
            st.caption(t("click_opens"))
            verweise.tabelle(pd.DataFrame([{
                t("poems"): titel, "a": wa, "b": wb,
                t("relation"): t("rel_" + v["beziehung"]),
                "": t("decided") if v.get("entschieden") else t("provisional"),
                t("words_changed"): None if v.get("geaendert") is None else prozent(v["geaendert"], 1),
                t("matching"): prozent(v.get("wortuebereinstimmung"))} for titel, wa, wb, _, _, v, _ in paare]),
                {"a": lambda i: ("band", paare[i][6][1]), "b": lambda i: ("band", paare[i][6][2]),
                 None: lambda i: ("gedicht", paare[i][6][0])},
                key="f_tab", hide_index=True, use_container_width=True)
            i = st.selectbox(t("line_by_line"), range(len(paare)),
                             format_func=lambda k: f"{paare[k][0]} \\ {paare[k][1]} \\ {paare[k][2]}")
            _, wa, wb, ta, tb, _, _ = paare[i]
            st.markdown(difflib.HtmlDiff(wrapcolumn=60).make_table(
                [z for z in ta.splitlines() if z.strip()], [z for z in tb.splitlines() if z.strip()],
                html.escape(wa), html.escape(wb)), unsafe_allow_html=True)
            st.caption(t("local_note"))
