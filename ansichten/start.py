import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W))

import streamlit as st

from ansichten.daten import korpus, tabelle
from i18n import t

st.title(f"wazan \\ {t('untertitel')}")
for absatz in t("intro").split("\n\n"):
    st.markdown(f"<p style='max-width:42rem'>{absatz}</p>", unsafe_allow_html=True)

d = korpus()
df = tabelle()
if df.empty:
    st.info(t("empty"))
    st.stop()

c = st.columns(4)
c[0].metric(t("poems"), f"{len(df):,}".replace(",", " "))
c[1].metric(t("authors"), df["author"].nunique())
c[2].metric(t("works"), df["work"].nunique())
c[3].metric(t("read"), f"{(df['source'] == 'human').sum()}")

st.divider()
for name, g in df.groupby("author"):
    frei = (g["status"] == "free_verse").mean()
    st.markdown(f"{name} \\ {len(g)} {t('poems')} \\ {g['work'].nunique()} {t('works')} \\ "
                f"{t('free_share')} {frei:.0%}")
