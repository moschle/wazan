import json
import logging
import sys
from dataclasses import asdict
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W))
logging.disable(logging.WARNING)

import streamlit as st

from i18n import t

st.title(t("nav_import"))
st.write(t("imp_txt"))

ARTEN = ["printed_volume", "samizdat", "manuscript", "periodical", "online"]

with st.form("neu"):
    datei = st.file_uploader(t("file"), type=["txt"])
    c1, c2 = st.columns(2)
    autor = c1.text_input(t("author"))
    werk = c2.text_input(t("work"))
    c3, c4, c5 = st.columns(3)
    jahr = c3.number_input(t("pub_year"), 0, 2100, 0)
    ejahr = c4.number_input(t("comp_year"), 0, 2100, 0)
    art = c5.selectbox(t("source_type"), ARTEN)
    entwurf = st.checkbox(t("draft"))
    los = st.form_submit_button(t("analyse_save"))

if los and datei and autor.strip() and werk.strip():
    from analyzer import EnhancedTajikPoemAnalyzer
    from corpus_core import Corpus, apply_reading_check
    text = datei.getvalue().decode("utf-8")
    gedichte = [g.strip() for g in text.split("*****") if g.strip()]
    an = EnhancedTajikPoemAnalyzer(enable_corpus=False)
    c = Corpus(W / "tajik_corpus")
    fort = st.progress(0.0)
    for i, g in enumerate(gedichte, 1):
        titel = g.splitlines()[0].strip()[:60]
        ana = json.loads(json.dumps(asdict(an.analyze_poem(g)), default=str))
        c.add_poem(title=titel, text=g, author=autor.strip(), work_title=werk.strip(), analysis=ana,
                   work_kw={"source_type": art, "publication_year": int(jahr) or None,
                            "composition_year": int(ejahr) or None, "is_draft": entwurf},
                   contributor={"anonymous": True, "source_filename": datei.name})
        fort.progress(i / len(gedichte))
    apply_reading_check(c.data)
    c.save()
    st.cache_data.clear()
    st.write(f"{len(gedichte)} {t('poems')} {t('added')}.")
