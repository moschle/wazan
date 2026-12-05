import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W))

import altair as alt
import streamlit as st

from ansichten.daten import tabelle
from i18n import t

st.title(t("nav_corpus"))
df = tabelle()
if df.empty:
    st.info(t("empty"))
    st.stop()

with st.sidebar:
    au = st.multiselect(t("author"), sorted(df["author"].unique()), key="k_au")
    wk = st.multiselect(t("work"), sorted(df["work"].unique()), key="k_wk")
    stt = st.multiselect(t("status"), ["identified", "free_verse", "detection_failed"],
                         format_func=lambda s: t("status_" + s), key="k_st")
f = df
if au:
    f = f[f["author"].isin(au)]
if wk:
    f = f[f["work"].isin(wk)]
if stt:
    f = f[f["status"].isin(stt)]

st.subheader(t("timeline"))
z = (f.dropna(subset=["year"]).assign(frei=lambda x: x["status"] == "free_verse")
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
    st.subheader(t("metres"))
    m = f[f["meter"] != ""]["meter"].str.split().str[:2].str.join(" ").value_counts().head(12).reset_index()
    m.columns = ["meter", "n"]
    st.altair_chart(alt.Chart(m).mark_bar(color="#000").encode(x="n:Q", y=alt.Y("meter:N", sort="-x", title=None)),
                    use_container_width=True)
with c2:
    st.subheader(t("forms"))
    s = f["status"].map(lambda x: t("status_" + x) if x else "?").value_counts().reset_index()
    s.columns = ["status", "n"]
    st.altair_chart(alt.Chart(s).mark_bar(color="#000").encode(x="n:Q", y=alt.Y("status:N", sort="-x", title=None)),
                    use_container_width=True)

st.subheader(f"{t('list')} ({len(f)})")
zeige = f.assign(
    status=f["status"].map(lambda x: t("status_" + x) if x else ""),
    source=f["source"].map(lambda x: t("src_" + x)))[
    ["id", "title", "author", "work", "year", "status", "source", "meter", "lines", "meter_share"]]
auswahl = st.dataframe(zeige, hide_index=True, use_container_width=True,
                       on_select="rerun", selection_mode="single-row", key="k_tab")
rows = auswahl.selection.rows if auswahl else []
if rows:
    st.session_state["gedicht_id"] = zeige.iloc[rows[0]]["id"]
    st.page_link("ansichten/gedicht.py", label=f"→ {t('nav_poem')}: {zeige.iloc[rows[0]]['title']}")
