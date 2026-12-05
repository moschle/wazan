import difflib
import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W))

import altair as alt
import pandas as pd
import streamlit as st

import wortfelder as wf
from ansichten.daten import korpus, tabelle
from corpus_analysis import MIN_GROUP_N, compare_groups, group_poems, profile_groups
from corpus_core import Corpus
from i18n import t

st.title(t("nav_compare"))
corpus = Corpus(W / "tajik_corpus")
if not corpus.data["poems"]:
    st.info(t("empty"))
    st.stop()

GRUPPEN = {"work": t("work"), "author": t("author"), "decade": t("year")}
a_ueb, a_prof, a_vgl, a_wf, a_fas = st.tabs([t("overview"), t("profiles"), t("two_groups"), t("word_fields"), t("versions")])

with a_ueb:
    df = tabelle()
    st.markdown(f"### {t('timeline')}")
    z = (df.dropna(subset=["year"]).assign(frei=lambda x: x["status"] == "free_verse")
         .groupby(["author", "year"]).agg(n=("id", "size"), frei=("frei", "mean")).reset_index())
    z["pct"] = (z["frei"] * 100).round(1)
    st.altair_chart(
        alt.Chart(z).mark_line(point=True).encode(
            x=alt.X("year:O", title=t("year")),
            y=alt.Y("pct:Q", title=t("share_free_pct"), scale=alt.Scale(domain=[0, 100])),
            color=alt.Color("author:N", title=t("author"), scale=alt.Scale(range=["#000", "#888", "#bbb"])),
            strokeDash=alt.StrokeDash("author:N", legend=None),
            tooltip=["author", "year", "n", "pct"]),
        use_container_width=True)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"### {t('metres')}")
        m = df[df["meter"] != ""]["meter"].str.split().str[:2].str.join(" ").value_counts().head(12).reset_index()
        m.columns = ["meter", "n"]
        st.altair_chart(alt.Chart(m).mark_bar(color="#000").encode(x="n:Q", y=alt.Y("meter:N", sort="-x", title=None)),
                        use_container_width=True)
    with c2:
        st.markdown(f"### {t('forms')}")
        s = df["status"].map(lambda x: t("status_" + x) if x else "?").value_counts().reset_index()
        s.columns = ["status", "n"]
        st.altair_chart(alt.Chart(s).mark_bar(color="#000").encode(x="n:Q", y=alt.Y("status:N", sort="-x", title=None)),
                        use_container_width=True)


with a_prof:
    by = st.selectbox(t("group_by"), list(GRUPPEN), format_func=GRUPPEN.get, key="p_by")
    rows = []
    for name, d in profile_groups(corpus, by).items():
        n = d["n_poems"]
        rows.append({by: name, t("poems"): n,
                     t("free_share"): f"{d['meter_status'].get('free_verse', 0) / n:.0%}" if n else "",
                     t("radif"): f"{d['radif_share']:.0%}",
                     "mtld": round(d["numeric"]["mtld"]["median"] or 0, 1)})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)

with a_vgl:
    by = st.selectbox(t("group_by"), list(GRUPPEN), format_func=GRUPPEN.get, key="v_by")
    gr = sorted(group_poems(corpus, by))
    if len(gr) >= 2:
        c1, c2 = st.columns(2)
        a = c1.selectbox("a", gr, index=0, key="v_a")
        b = c2.selectbox("b", gr, index=1, key="v_b")
        if a != b:
            res = compare_groups(corpus, by, a, b)
            if res["underpowered"]:
                st.caption(t("few"))
            st.dataframe(pd.DataFrame([{
                "": k, a: round(v["a"]["mean"], 2) if v["a"]["mean"] is not None else None,
                b: round(v["b"]["mean"], 2) if v["b"]["mean"] is not None else None,
                "d": (v.get("test") or {}).get("cohens_d")} for k, v in res["features"].items()]),
                hide_index=True, use_container_width=True)
            st.caption(t("cohen"))

with a_wf:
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

    def gruppe(p):
        w = WK.get(p["work_id"], {})
        return {"work": w.get("title", "?"), "author": AU.get(p["author_id"], {}).get("name", "?"),
                "year": w.get("composition_year") or w.get("publication_year") or "?"}[by]
    if aktiv:
        z = wf.korpus_zaehlung(d["poems"], aktiv, gruppe)
        st.dataframe(pd.DataFrame([{by: g, **{f"{f}": z[g][f]["gesamt"] for f in aktiv}} for g in sorted(z, key=str)]),
                     hide_index=True, use_container_width=True)
        with st.expander(t("every_hit")):
            for p in d["poems"]:
                for f, r in wf.treffer(p["text"], aktiv).items():
                    for nr, vers, formen in r["verse"]:
                        st.markdown(f"{p['title']} \\ {WK.get(p['work_id'], {}).get('title', '')} \\ {nr} \\ *{f}*  \n"
                                    f"{vers} \\ `{', '.join(formen)}`")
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
    st.write(t("versions_txt"))
    d = korpus()
    P, WK = {p["id"]: p for p in d["poems"]}, d["works"]
    paare, gesehen = [], set()
    for p in d["poems"]:
        for v in p.get("fassungen") or []:
            k = tuple(sorted((p["id"], v["poem_id"])))
            if k not in gesehen and v["poem_id"] in P:
                gesehen.add(k)
                paare.append((p, P[v["poem_id"]], v))
    if paare:
        st.dataframe(pd.DataFrame([{
            t("poems"): a["title"], "a": WK[a["work_id"]]["title"], "b": WK[b["work_id"]]["title"],
            t("relation"): t("rel_" + v["beziehung"]),
            "": t("decided") if v.get("entschieden") else t("provisional"),
            t("matching"): f"{v['wortuebereinstimmung']:.0%}"} for a, b, v in paare]),
            hide_index=True, use_container_width=True)
        i = st.selectbox(t("line_by_line"), range(len(paare)),
                         format_func=lambda k: f"{paare[k][0]['title']} \\ {WK[paare[k][0]['work_id']]['title']} \\ "
                                               f"{WK[paare[k][1]['work_id']]['title']}")
        a, b, _ = paare[i]
        st.markdown(difflib.HtmlDiff(wrapcolumn=60).make_table(
            [z for z in a["text"].splitlines() if z.strip()], [z for z in b["text"].splitlines() if z.strip()],
            WK[a["work_id"]]["title"], WK[b["work_id"]]["title"]), unsafe_allow_html=True)
        st.caption(t("local_note"))
