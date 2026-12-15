import streamlit as st

from wazan.ansichten.analyse import zeige
from wazan.ansichten.daten import korpus, tabelle
from wazan.i18n import fehlt, t, zahl

st.title(t("nav_library"))
df = tabelle()
if df.empty:
    st.info(t("empty"))
    st.stop()

c = st.columns([2, 2, 2, 3])
au = c[0].multiselect(t("author"), sorted(df["author"].unique()), placeholder=t("all"), key="k_au")
werke = df[df["author"].isin(au)]["works"] if au else df["works"]
wk = c[1].multiselect(t("work"), sorted({w for ws in werke for w in ws}), placeholder=t("all"), key="k_wk")
stt = c[2].multiselect(t("status"), ["identified", "free_verse", "detection_failed"],
                       format_func=lambda s: t("status_" + s), placeholder=t("all"), key="k_st")
such = c[3].text_input(t("search_title"), key="k_q")
f = df
if au:
    f = f[f["author"].isin(au)]
if wk:  # a volume shows every poem it prints, reprints included
    f = f[f["works"].map(lambda ws: any(w in wk for w in ws))]
if stt:
    f = f[f["status"].isin(stt)]
if such.strip():
    f = f[f["title"].str.contains(such.strip(), case=False, regex=False)
          | f["incipit"].str.contains(such.strip(), case=False, regex=False)]

st.caption(f"{len(f)} {t('poems')} \\ {t('pick_row')}")
zeige_df = f.assign(
    status=f["status"].map(lambda x: t("status_" + x) if x else ""),
    source=f["source"].map(lambda x: t("src_" + x)),
    year=f["year"].astype(float))[
    ["id", "title", "author", "work", "year", "printings", "status", "source", "meter", "certainty"]].rename(columns={
        "id": t("nr"), "title": t("title"), "author": t("author"), "work": t("first_print"), "year": t("year"),
        "printings": t("printings"), "status": t("status"),
        "source": t("source"), "meter": t("metre"), "certainty": t("certainty")})
auswahl = st.dataframe(zeige_df.style.format({t("certainty"): lambda x: "" if fehlt(x) else zahl(x),
                                                t("year"): lambda x: "" if fehlt(x) else str(int(x))}), hide_index=True, use_container_width=True, height=min(38 + 35 * len(zeige_df), 430),
                       on_select="rerun", selection_mode="single-row", key="k_tab")
rows = auswahl.selection.rows if auswahl else []
if rows:
    pid = zeige_df.iloc[rows[0]][t("nr")]
    p = next(x for x in korpus()["poems"] if x["id"] == pid)
    st.divider()
    st.markdown(f"## {p.get('title', '')}")
    zeige(p["text"], p)
    st.caption(t("local_note"))
