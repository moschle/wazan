import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W))

import streamlit as st

from ansichten.analyse import zeige
from ansichten.daten import korpus, tabelle
from i18n import t

st.title(t("nav_library"))
df = tabelle()
if df.empty:
    st.info(t("empty"))
    st.page_link("ansichten/start.py", label=t("nav_start"))
    st.stop()

c = st.columns([2, 2, 2, 3])
au = c[0].multiselect(t("author"), sorted(df["author"].unique()), placeholder=t("all"), key="k_au")
wk = c[1].multiselect(t("work"), sorted(df[df["author"].isin(au)]["work"].unique() if au else df["work"].unique()), placeholder=t("all"), key="k_wk")
stt = c[2].multiselect(t("status"), ["identified", "free_verse", "detection_failed"],
                       format_func=lambda s: t("status_" + s), placeholder=t("all"), key="k_st")
such = c[3].text_input(t("search_title"), key="k_q")
f = df
if au:
    f = f[f["author"].isin(au)]
if wk:
    f = f[f["work"].isin(wk)]
if stt:
    f = f[f["status"].isin(stt)]
if such.strip():
    f = f[f["title"].str.contains(such.strip(), case=False, regex=False)
          | f["incipit"].str.contains(such.strip(), case=False, regex=False)]

st.caption(f"{len(f)} {t('poems')} \\ {t('pick_row')}")
zeige_df = f.assign(
    status=f["status"].map(lambda x: t("status_" + x) if x else ""),
    source=f["source"].map(lambda x: t("src_" + x)))[
    ["id", "title", "author", "work", "year", "status", "source", "meter", "certainty"]].rename(columns={
        "title": t("title"), "author": t("author"), "work": t("work"), "year": t("year"), "status": t("status"),
        "source": t("source"), "meter": t("metre"), "certainty": t("certainty")})
auswahl = st.dataframe(zeige_df, hide_index=True, use_container_width=True, height=360,
                       on_select="rerun", selection_mode="single-row", key="k_tab")
rows = auswahl.selection.rows if auswahl else []
if rows:
    pid = zeige_df.iloc[rows[0]]["id"]
    p = next(x for x in korpus()["poems"] if x["id"] == pid)
    st.divider()
    st.markdown(f"## {p.get('title', '')}")
    zeige(p["text"], p)
    st.caption(t("local_note"))
