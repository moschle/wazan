import tempfile
from pathlib import Path


import streamlit as st

from wazan import WURZEL
from wazan import wortindex as wi
from wazan.i18n import t
from wazan.knowledge_export import export_public_features, export_snapshot, restore_snapshot



def zahl_t(n: int) -> str:
    return f"{int(n):,}".replace(",", ".")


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

# ---------------------------------------------------------------- the word index as files

INDEX_STAND = wi.ORDNER / wi.STAND
if INDEX_STAND.exists():
    import json
    stand_index = json.loads(INDEX_STAND.read_text(encoding="utf-8"))
    st.markdown(f"## {t('wi_index')}")
    st.markdown(t("wi_file_txt").format(g=zahl_t(stand_index.get("gedichte", 0)), f=zahl_t(stand_index.get("wortformen", 0)),
                                        d=stand_index.get("erstellt", "?")))
    st.code(wi.__doc__.split("\n\n")[2].strip(), language=None)
    st.code("import pandas as pd\n"
            "w = pd.read_csv('data/wortindex/woerter.tsv.gz', sep='\\t')\n"
            "g = pd.read_csv('data/wortindex/gedichte.tsv', sep='\\t')\n"
            "shab = w[w.wort == 'шаб'].merge(g, on='gedicht')\n"
            "shab.groupby(shab.jahr // 10 * 10).n.sum()", language=None)
    st.download_button(t("wi_download_zip"), wi.als_zip(), file_name="wazan_wortindex.zip",
                       mime="application/zip", key="w_dl_zip")
    # the index is a file of the repository: who keeps the full corpus rebuilds it here after a change
    KORPUS = WURZEL / "tajik_corpus" / "corpus" / "corpus.json"
    if KORPUS.exists() and KORPUS.stat().st_mtime > INDEX_STAND.stat().st_mtime:
        st.markdown(f"### {t('wi_rebuild')}")
        st.write(t("wi_stale"))
        from wazan.ansichten.daten import tabelle
        sicher = st.checkbox(t("wi_rebuild_sure").format(alt=zahl_t(int(stand_index.get("gedichte", 0))),
                                                         neu=zahl_t(len(tabelle()))), key="w_neu_sicher")
        if st.button(t("wi_rebuild"), disabled=not sicher):
            from wazan.corpus_core import Corpus
            with st.spinner(t("wi_building")):
                wi.schreiben(Corpus(WURZEL / "tajik_corpus").data)
            st.cache_data.clear()
            st.rerun()

st.markdown(f"## {t('others')}")
st.write(t("others_txt"))
