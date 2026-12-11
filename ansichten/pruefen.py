import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W))

import pandas as pd
import streamlit as st

from ansichten.analyse import zeige
from ansichten.daten import korpus, tabelle
from i18n import t

st.title(t("nav_review"))
st.caption(t("review_txt"))
df = tabelle()
if df.empty:
    st.info(t("empty"))
    st.stop()

c = st.columns([2, 2, 2])
au = c[0].multiselect(t("author"), sorted(df["author"].unique()), placeholder=t("all"), key="r_au")
wk = c[1].multiselect(t("work"), sorted(df["work"].unique()), placeholder=t("all"), key="r_wk")
mit_llm = c[2].checkbox(t("incl_llm"), value=True, key="r_llm")
q = df[df["source"] != "human"]
if not mit_llm:
    q = q[q["source"] == "automatic"]
if au:
    q = q[q["author"].isin(au)]
if wk:
    q = q[q["work"].isin(wk)]
q = q.sort_values("certainty", na_position="first", kind="stable")
st.markdown(f"{len(q)} {t('open_poems')} \\ {(df['source'] == 'human').sum()} {t('with_hand')}")
if q.empty:
    st.stop()

ids = list(q["id"])
if st.session_state.get("r_weiter") in ids:  # set by weiter() after a save, applied before the widget exists
    st.session_state["r_id"] = st.session_state.pop("r_weiter")
if st.session_state.get("r_id") not in ids:
    st.session_state["r_id"] = ids[0]
zeilen = {r.id: r for r in q.itertuples()}
st.selectbox(t("poem"), ids, key="r_id",
             format_func=lambda i: f"{zeilen[i].certainty if pd.notna(zeilen[i].certainty) else '—'} \\ "
                                   f"{zeilen[i].title[:50]} \\ {zeilen[i].work}")


def weiter():
    i = ids.index(st.session_state["r_id"])
    st.session_state["r_weiter"] = ids[i + 1] if i + 1 < len(ids) else ids[0]


p = next(x for x in korpus()["poems"] if x["id"] == st.session_state["r_id"])
st.markdown(f"## {p.get('title', '')}")
st.divider()
zeige(p["text"], p, weiter)
