import sys
import tempfile
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W))

import streamlit as st

from i18n import t
from knowledge_export import export_public_features, export_snapshot, restore_snapshot

st.title(t("nav_data"))
c1, c2 = st.columns(2, gap="large")

with c1:
    st.markdown(f"## {t('exp_public')}")
    st.write(t("exp_public_txt"))
    if st.button(t("make"), key="pub"):
        p = export_public_features()
        st.download_button(t("download"), p.read_bytes(), file_name=p.name, mime="application/json")

with c2:
    st.markdown(f"## {t('exp_private')}")
    st.write(t("exp_private_txt"))
    if st.button(t("make"), key="snap"):
        p = export_snapshot()
        st.download_button(t("download"), p.read_bytes(), file_name=p.name, mime="application/gzip")
    up = st.file_uploader(t("restore"), type=["gz"])
    if up is not None:
        with tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False) as f:
            f.write(up.getbuffer())
        restore_snapshot(Path(f.name))
        st.cache_data.clear()
        st.write(t("done"))
