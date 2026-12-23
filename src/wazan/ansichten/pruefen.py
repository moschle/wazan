import pandas as pd
import streamlit as st

from wazan.ansichten.analyse import zeige
from wazan.ansichten.daten import korpus, tabelle
from wazan.ansichten.verweise import link
from wazan.i18n import t, zahl

st.title(t("nav_review"))
df = tabelle()
if df.empty:
    from wazan.ansichten.daten import keine_texte
    keine_texte()

c = st.columns([2, 2, 2, 3], vertical_alignment="bottom")
au = c[0].multiselect(t("author"), sorted(df["author"].unique()), placeholder=t("all"), key="r_au")
wk = c[1].multiselect(t("work"), sorted(df["work"].unique()), placeholder=t("all"), key="r_wk")
arten = c[2].multiselect(t("status"), sorted(x for x in df["status"].dropna().unique()), placeholder=t("all"),
                         format_func=lambda s: t("status_" + s), key="r_st")
mit_llm = c[3].checkbox(t("incl_llm"), value=True, key="r_llm")
q = df[df["source"] != "human"]
if arten:
    q = q[q["status"].isin(arten)]
if not mit_llm:
    q = q[q["source"] == "automatic"]
if au:
    q = q[q["author"].isin(au)]
if wk:
    q = q[q["work"].isin(wk)]
q = q.sort_values("certainty", na_position="first", kind="stable")
st.markdown(f"{len(q):,} {t('open_poems')} \\ {(df['source'] == 'human').sum():,} {t('with_hand')}".replace(",", "."))
gewaehlt = st.query_params.get("gedicht")  # the poem page of the library leads here
if gewaehlt and gewaehlt in set(df["id"]) and gewaehlt not in set(q["id"]):
    q = pd.concat([df[df["id"] == gewaehlt], q])  # also when it has a reading by hand or the filters leave it out
if q.empty:
    st.stop()

ids = list(q["id"])
if gewaehlt in ids and st.session_state.get("r_adresse") != gewaehlt:
    st.session_state["r_adresse"] = st.session_state["r_id"] = gewaehlt
if st.session_state.get("r_weiter") in ids:  # set by weiter() after a save, applied before the widget exists
    st.session_state["r_id"] = st.session_state.pop("r_weiter")
if st.session_state.get("r_id") not in ids:
    st.session_state["r_id"] = ids[0]
zeilen = {r.id: r for r in q.itertuples()}
c = st.columns([4, 1], vertical_alignment="bottom")
c[0].selectbox(t("poem"), ids, key="r_id",
               format_func=lambda i: f"{zahl(zeilen[i].certainty) if pd.notna(zeilen[i].certainty) else '—'} \\ "
                                     f"{zeilen[i].title[:50]} \\ {zeilen[i].work}")


def weiter():
    i = ids.index(st.session_state["r_id"])
    st.session_state["r_weiter"] = ids[i + 1] if i + 1 < len(ids) else ids[0]


p = next(x for x in korpus()["poems"] if x["id"] == st.session_state["r_id"])
if len(ids) > 1 and c[1].button(t("skip")):
    weiter()
    st.rerun()
st.divider()
st.markdown(f"## {p.get('title', '')}")
r = zeilen[p["id"]]
st.markdown("<p class='pfad'>" + " \\ ".join([link(r.author, "autor", r.aid), link(r.work, "band", r.wid)]) + "</p>",
            unsafe_allow_html=True)
zeige(p["text"], p, weiter)
