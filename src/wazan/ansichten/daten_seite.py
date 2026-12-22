import tempfile
from pathlib import Path


import streamlit as st

from wazan.i18n import t
from wazan.knowledge_export import export_public_features, export_snapshot, restore_snapshot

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
    from wazan.ansichten.daten import korpus_gesperrt
    if up is not None and korpus_gesperrt():
        st.warning(t("corpus_locked"))
    elif up is not None and st.checkbox(t("restore_sure"), key="restore_sure") and st.button(
            t("restore_now"), key="restore_btn"):
        import os
        import time
        from wazan.ansichten.daten import W
        ablage = W / "snapshots" / ("vor_wiederherstellung_" + time.strftime("%Y-%m-%d_%H%M%S"))
        fd, name = tempfile.mkstemp(suffix=".tar.gz")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(up.getbuffer())
            kopien = restore_snapshot(Path(name), sicherung=ablage)
        except Exception as e:
            st.error(str(e))
        else:
            st.cache_data.clear()
            from wazan.ansichten.daten import neu_lesen
            neu_lesen()
            st.write(t("done"))
            if kopien:
                st.caption(t("restore_kept").format(n=kopien, ordner=ablage.relative_to(W)))
        finally:
            os.unlink(name)

st.markdown(f"## {t('others')}")
st.write(t("others_txt"))
