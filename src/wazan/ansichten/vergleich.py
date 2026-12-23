from collections import Counter

import altair as alt
import pandas as pd
import streamlit as st

from wazan.ansichten import verweise
from wazan.ansichten.daten import SCHRIFT, abdruck_tabelle, achse, achsentitel, diagramm, korpus, korpus_objekt, stand, zaehlweise
from wazan.corpus_analysis import compare_groups, group_poems, profile_groups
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


ZEIT = stand()

st.title(t("nav_compare"))
corpus = korpus_objekt()
if not corpus.data["poems"]:
    from wazan.ansichten.daten import keine_texte
    keine_texte()

GRUPPEN = {"work": t("work"), "author": t("author"), "decade": t("year"), "children": t("children")}


def gruppe(by, name):
    """The name of a group as shown: the two groups of the children's poems have names of their own."""
    return t("group_" + name) if by == "children" else name


zaehlung = zaehlweise("v_zaehlung", horizontal=True)
alle = zaehlung == "all"
# only the open tab runs: on a corpus of thousands of poems every tab costs seconds
a_ueb, a_prof, a_vgl = st.tabs([t("overview"), t("profiles"), t("two_groups")], key="v_reiter", on_change="rerun")

with a_ueb:
    if a_ueb.open:
        abd = abdruck_tabelle()
        df = abd if alle else abd[abd["first"]]
        st.caption(f"{len(df):,}".replace(",", ".") + f" {t('poems')} \\ {df['wid'].nunique()} {t('volumes')} \\ {df['aid'].nunique()} {t('authors')}")
        st.markdown(f"### {t('timeline')}")
        c = st.columns(2)
        ansicht = c[0].radio(t("tl_view"), ["linien", "baende"], format_func=lambda k: t("tl_" + k),
                             horizontal=True, key="v_ansicht")
        kinder = "mit"
        if df["children"].any():
            kinder = c[1].radio(t("children"), ["mit", "ohne", "nur"], format_func=lambda k: t("children_" + k),
                                horizontal=True, key="v_kinder")
            if kinder != "mit":
                abd, df = (x[x["children"] == (kinder == "nur")] for x in (abd, df))
        # one row per volume: counts and the values that can be compared
        WERTE = {
            "frei": (t("free_share"), True), "frei_ohne": (t("free_share_single"), True), "frei_zeilen": (t("free_share_lines"), True),
            "nimai": (t("nimai_share"), True), "frei_eng": (t("free_narrow_share"), True),
            "silben": (t("syllabic_share"), True), "reim": (t("rhyme_cont_share"), True),
            "frei_ohne_reim": (t("free_no_rhyme_share"), True),
            "zeilen": (t("lines_mean"), False)}

        def band_werte(g):
            frei = g["status"] == "free_verse"
            z = g["lines"].fillna(0)
            # Nimāʾī: read by hand where a reading names the binding, else by the repeated foot
            nimai = frei & g["binding"].eq("nimai").where(g["binding"].notna(), g["foot_share"].fillna(0) >= 0.7)
            return pd.Series({
                "n": len(g), "kurz": bool(g["lines"].median() <= 4) if g["lines"].notna().any() else False,
                "frei": 100 * frei.mean(),
                "frei_ohne": 100 * frei[~g["single"].astype(bool)].mean() if not g["single"].all() else None, "frei_zeilen": 100 * z[frei].sum() / z.sum() if z.sum() else None,
                "nimai": 100 * nimai.mean(), "frei_eng": 100 * (frei & ~nimai).mean(),
                "silben": 100 * g["binding"].eq("silben").mean(),
                "reim": 100 * (g["end_rhyme"] == "continuous").mean(),
                "frei_ohne_reim": 100 * (frei & (g["end_rhyme"] != "continuous")).mean(),
                "zeilen": g["lines"].mean()})
        @st.cache_data(show_spinner=False, max_entries=6)
        def baende(zeitpunkt, alle_abdrucke, kinder):  # kinder: part of the key, abd is already filtered
            quelle = abd if alle_abdrucke else abd[abd["first"]]
            return (quelle.dropna(subset=["year"]).groupby(["author", "wid", "work", "year"])
                    .apply(band_werte, include_groups=False).reset_index())
        bd = baende(ZEIT, alle, kinder).copy()
        bd["year"] = bd["year"].astype(int)
        bd["n"] = bd["n"].astype(int)
        farbe = alt.Scale(range=["#000", "#888", "#bbb"])

        if ansicht == "linien":
            c1, c2, c3 = st.columns([3, 1, 1], vertical_alignment="bottom")
            # with many poets the lines run together: choose who is shown, or click a name in the legend
            alle_namen = list(bd.groupby("author")["n"].sum().sort_values(ascending=False).index)
            # with more than a dozen authors the ten with the most poems come first; the others can be added
            gezeigt = c1.multiselect(t("authors_cap"), alle_namen, placeholder=t("tl_alle_dichter"),
                                     default=alle_namen[:10] if len(alle_namen) > 12 else None, key="v_linien_wahl")
            massstab = c2.checkbox(t("tl_massstab"), value=True, key="v_massstab")
            linear = c3.checkbox(t("axis_linear"), key="v_linear")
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
            skala, geweitet = achse(z["pct"], bis=100, linear=linear)
            basis = alt.Chart(z).encode(
                x=(alt.X("year:Q", title=t("year"), axis=alt.Axis(format="d", labelAngle=0),
                         scale=alt.Scale(domain=[int(z["year"].min()) - 1, int(z["year"].max()) + 1]))
                   if massstab else alt.X("year:O", title=t("year"), axis=alt.Axis(labelAngle=0))),
                y=alt.Y("pct:Q", title=achsentitel(t("share_free_pct"), geweitet), scale=skala),
                color=alt.Color("author:N", title=t("author"), scale=farbe, legend=legende),
                opacity=alt.condition(hervor, alt.value(1), alt.value(0.12)))
            linie = basis.mark_line(strokeWidth=1.5).encode(
                strokeDash=alt.StrokeDash("author:N", title=t("author"), legend=legende)).add_params(hervor)
            voll = basis.mark_point(size=45, filled=True).encode(tooltip=tipp).transform_filter("!datum.kurz")
            hohl = basis.mark_point(size=45, fill="white", strokeWidth=1.5).encode(
                tooltip=tipp).transform_filter("datum.kurz")
            st.space("small")
            st.altair_chart(diagramm((linie + voll + hohl).properties(height=400 + 22 * -(-len(set(z["author"])) // 4))), width="stretch")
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

            def feld(eigen, wert, mit_achse=True):
                """The volumes of one author over the faint volumes of all others, with the line of the
                yearly means weighed by poems."""
                titel, prozentwert = WERTE[wert]
                daten = bd[(bd["n"] >= 5) & bd[wert].notna()].copy()
                daten["w"] = daten[wert].round(1)
                skala, geweitet = achse(daten["w"], bis=100) if prozentwert else (alt.Scale(zero=False), False)
                y = alt.Y("w:Q", title=achsentitel(titel + (" (%)" if prozentwert else ""), geweitet) if mit_achse else None,
                          scale=skala)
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
                st.altair_chart(raster([feld(dichter, k, mit_achse=False).properties(width=140, height=140,
                                                                                  title=WERTE[k][0])
                                        for k in WERTE]), width="content")
            elif dichter:
                st.altair_chart(diagramm(feld(dichter, wert).properties(height=380, title=dichter)),
                                width="stretch")
            else:
                st.altair_chart(raster([feld(n, wert).properties(width=140, height=140, title=n)
                                        for n in namen_n.index]), width="content")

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
            st.altair_chart(balken(m, "meter"), width="stretch")
        with c2:
            st.markdown(f"### {t('forms')}")
            s = df["status"].value_counts().reset_index()
            s.columns = ["status", "n"]
            s["status"] = s["status"].map(lambda x: t("status_" + x) if x else "?")
            s = s.groupby("status", as_index=False)["n"].sum()
            st.altair_chart(balken(s, "status"), width="stretch")

        st.markdown(f"### {t('volumes')}")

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
        verweise.tabelle(baende.drop(columns=["wid", "aid"]).style.format(
                             {**anteil, "year": lambda x: "" if pd.isna(x) else str(int(x))}),
                         {"author": lambda i: ("autor", baende.iloc[i]["aid"]), None: lambda i: ("band", baende.iloc[i]["wid"])},
                     key="v_baende", column_config={"author": t("author"), "work": t("work"), "year": t("year"),
                                    "n": t("poems_in_volume"), "erst": t("first_prints"), "fassung": t("changed_versions"),
                                    "wieder": t("reprints"), "frei_erst": t("free_first"),
                                    "frei_fassung": t("free_versions"), "frei_wieder": t("free_reprints")},
                     hide_index=True, width="stretch")


with a_prof:
    if a_prof.open:
        by = st.selectbox(t("group_by"), list(GRUPPEN), format_func=GRUPPEN.get, key="p_by")
        rows = []
        for name, d in profile(ZEIT, by, alle).items():
            n = d["n_poems"]
            rows.append({GRUPPEN[by]: gruppe(by, str(name)), t("poems"): n,
                         t("free_share"): d["meter_status"].get("free_verse", 0) / n if n else None,
                         t("nimai_share"): d["nimai_share"], t("free_narrow_share"): d["free_narrow_share"],
                         t("syllabic_share"): d["syllabic_share"],
                         t("status_detection_failed"): d["meter_status"].get("detection_failed", 0) / n if n else None,
                         t("free_share_single"): d["free_share_without_single"],
                         t("free_share_lines"): d["free_lines_share"],
                         t("verse_lines"): d["lines_total"], t("parts"): d["parts"],
                         t("radif"): d["radif_share"]})
        werte_p = [t(k) for k in ("free_share", "nimai_share", "free_narrow_share", "syllabic_share",
                                  "status_detection_failed", "radif")]
        p1, p2 = st.columns([1, 2], vertical_alignment="bottom")
        bild_p = p1.radio(t("wi_ov_view"), ["tabelle", "balken"], format_func=lambda k: t("view_" + k), horizontal=True,
                          key="p_bild")
        if bild_p == "balken" and rows:
            wert_p = p2.selectbox(t("tl_value"), werte_p, key="p_wert")
            b = pd.DataFrame(rows)[[GRUPPEN[by], t("poems"), wert_p]].dropna()
            b.columns = ["gruppe", "n", "w"]
            b["gruppe"] = b["gruppe"].astype(str)
            if by != "decade":  # groups without an order of their own: by value, the 60 highest
                b = b.sort_values("w", ascending=False).head(60)
            if len(rows) > len(b):
                st.caption(t("shown_of").format(n=len(b), m=len(rows)))
            st.altair_chart(diagramm(alt.Chart(b).mark_bar(color="#000", size=12).encode(
                x=alt.X("w:Q", title=wert_p, axis=alt.Axis(format=".0%" if b["w"].max() >= 0.1 else ".1%", tickCount=5)),
                y=alt.Y("gruppe:N", sort=list(b["gruppe"]), title=None, axis=alt.Axis(labelLimit=560)),
                tooltip=[alt.Tooltip("gruppe:N", title=GRUPPEN[by]), alt.Tooltip("w:Q", title=wert_p, format=".1%"),
                         alt.Tooltip("n:Q", title=t("poems"))]).properties(height=alt.Step(22))), width="stretch")
        else:
            dd = korpus()
            # a name links only if it names one volume or author: the profile pools volumes of the same title
            namen = ([(w.get("title"), k) for k, w in dd["works"].items()] if by == "work" else
                     [(a.get("name"), k) for k, a in dd["authors"].items()] if by == "author" else [])
            zahl_namen = Counter(n for n, _ in namen)
            ids = {n: k for n, k in namen if zahl_namen[n] == 1}
            verweise.tabelle(pd.DataFrame(rows).style.format({t("free_share"): prozent, t("status_detection_failed"): prozent, t("radif"): prozent,
                                                          t("nimai_share"): prozent, t("free_narrow_share"): prozent, t("syllabic_share"): prozent,
                                                          t("free_share_single"): lambda x: "" if x is None or pd.isna(x) else prozent(x),
                                                          t("free_share_lines"): lambda x: "" if x is None or pd.isna(x) else prozent(x),
                                                          }),
                             {None: lambda i: ({"work": "band", "author": "autor"}.get(by), ids.get(rows[i][GRUPPEN[by]]))},
                             key="p_tab", hide_index=True, width="stretch")

with a_vgl:
    if a_vgl.open:
        by = st.selectbox(t("group_by"), list(GRUPPEN), format_func=GRUPPEN.get, key="v_by")
        gr = gruppen(ZEIT, by, alle)
        if len(gr) >= 2:
            c1, c2 = st.columns(2)
            a = c1.selectbox(t("group_a"), gr, index=0, key="v_a", format_func=lambda x: gruppe(by, x))
            b = c2.selectbox(t("group_b"), gr, index=1, key="v_b", format_func=lambda x: gruppe(by, x))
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
                             column_config={"groesse": t("feature"), "a": f"A \\ {gruppe(by, a)}", "b": f"B \\ {gruppe(by, b)}"},
                             hide_index=True, width="stretch")
                st.caption(t("mean_values") + (" " + t("cohen") if mit_d else ""))
