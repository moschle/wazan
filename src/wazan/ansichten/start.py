import json
import logging
import random
import tempfile
from dataclasses import asdict
from pathlib import Path

logging.disable(logging.WARNING)

import altair as alt
import pandas as pd
import streamlit as st

from wazan import WURZEL as W
from wazan.ansichten.analyse import analysator, zeige
from wazan.ansichten.daten import diagramm
from wazan.i18n import prozent, sprache, t
from wazan.logo import als_daten_uri, rosette

DATEN = W / "docs" / "daten.json"
MIN_GEDICHTE = 100  # a metre with fewer poems gives no course over the decades
ARTEN = ["printed", "periodical", "samizdat", "manuscript", "online", "oral", "unknown"]

st.markdown(f"<h1 class='wortmarke'><img src='{als_daten_uri(rosette())}' alt=''>wazan</h1>", unsafe_allow_html=True)


def tausend(n: int) -> str:
    return f"{n:,}" if sprache() == "en" else f"{n:,}".replace(",", ".")


@st.cache_data(show_spinner=False, max_entries=1)
def zahlen(zeitpunkt: float) -> dict:
    """The figures of the published data (docs/daten.json): they need no poem texts and no corpus."""
    g = pd.DataFrame(json.loads(DATEN.read_text(encoding="utf-8"))["gedichte"])
    g["frei"] = g["s"] == "free_verse"
    g["jahrzehnt"] = g["j"] // 10 * 10
    # the measure by its first word (hazaj, ramal …); free verse is one of the curves, whatever metre it carries
    g["mass"] = g["m"].fillna("").str.split().str[0].where(g["s"] == "identified")
    g.loc[g["frei"], "mass"] = "free_verse"
    haeufig = [m for m, n in g["mass"].value_counts().items() if n >= MIN_GEDICHTE]
    mit_jahr = g.dropna(subset=["jahrzehnt"])
    je = {m: (mit_jahr["mass"] == m).groupby(mit_jahr["jahrzehnt"].astype(int).astype(str)).agg(["mean", "size"])
          .reset_index() for m in haeufig}
    return {"gedichte": len(g), "baende": len(g[["w", "j"]].drop_duplicates()), "dichter": g["a"].nunique(),
            "frei": g["frei"].mean(), "je": je}


try:
    z = zahlen(DATEN.stat().st_mtime)
except (OSError, ValueError, KeyError):
    z = None  # no published data on this computer: the page starts with the search
if z:
    for spalte, name, wert in zip(st.columns(4), ("poems", "volumes", "authors", "free_share"),
                                  (tausend(z["gedichte"]), tausend(z["baende"]), tausend(z["dichter"]),
                                   prozent(z["frei"]))):
        spalte.metric(t(name), wert)
    # another metre at every visit: the value of a widget of this page is gone once the page was left
    if "start_wort" not in st.session_state or st.session_state.get("start_mass") not in z["je"]:
        andere = [m for m in z["je"] if m != st.session_state.get("start_mass")]
        st.session_state["start_mass"] = random.choice(andere)
    mass = st.session_state["start_mass"]
    name = t("status_free_verse") if mass == "free_verse" else mass
    st.markdown(f"### {t('by_decade').format(was=name)}")
    st.altair_chart(diagramm(alt.Chart(z["je"][mass]).mark_bar(color="#000", size=28).encode(
        x=alt.X("jahrzehnt:O", title=None, axis=alt.Axis(labelAngle=0, ticks=False)),
        y=alt.Y("mean:Q", title=None, axis=alt.Axis(labelExpr="format(datum.value * 100, 'd') + '\u00a0%'", tickCount=4, domain=False, ticks=False)),
        tooltip=[alt.Tooltip("jahrzehnt:O", title=t("year")), alt.Tooltip("mean:Q", title=name, format=".0%"),
                 alt.Tooltip("size:Q", title=t("poems"))]).properties(height=200)), width="stretch")

with st.form("start_suche", border=False):
    c = st.columns([5, 1], vertical_alignment="bottom")
    wort = c[0].text_input(t("wi_search"), key="start_wort", placeholder="озодӣ")
    if c[1].form_submit_button(t("wi_tab_search")) and wort.strip():
        st.switch_page("src/wazan/ansichten/woerter.py", query_params={"wort": wort.strip()})

a_datei, a_text = st.tabs([t("tab_file"), t("tab_paste")])

with a_datei:
    datei = st.file_uploader(t("file"), type=["txt", "pdf"], label_visibility="collapsed")
    if datei is not None:
        from wazan.poem_splitter import EnhancedPoemSplitter
        if datei.name.lower().endswith(".pdf"):
            from wazan.pdf_handler import read_file_with_pdf_support
            tmp = Path(tempfile.mkstemp(suffix=".pdf")[1])
            try:
                tmp.write_bytes(datei.getvalue())
                text = read_file_with_pdf_support(tmp)
            finally:
                tmp.unlink(missing_ok=True)
        else:
            text = datei.getvalue().decode("utf-8", errors="replace")
        gedichte = EnhancedPoemSplitter().split_text(text, datei.name)
        st.markdown(f"{len(gedichte)} {t('poems_found')}")
        with st.expander(t("show_titles")):
            st.write([g.title for g in gedichte])

        c1, c2, c3 = st.columns(3)
        autor = c1.text_input(t("author"))
        werk = c2.text_input(t("work"))
        verlag = c3.text_input(t("publisher"))
        c4, c5, c6, c7 = st.columns(4)
        jahr = c4.number_input(t("pub_year"), 0, 2100, 0)
        ejahr = c5.number_input(t("comp_year"), 0, 2100, 0)
        art = c6.selectbox(t("source_type"), ARTEN, format_func=lambda a: t("st_" + a))
        entwurf = c7.checkbox(t("draft"))

        from wazan.ansichten.daten import korpus_gesperrt
        gesperrt = korpus_gesperrt()
        if gesperrt:
            st.warning(t("corpus_locked"))
        if st.button(t("analyse_save"), disabled=gesperrt or not (autor.strip() and werk.strip() and gedichte)):
            from wazan.corpus_core import Corpus, apply_reading_check
            from wazan.ansichten.daten import KORPUS, korpus_unveraendert
            gelesen = KORPUS.stat().st_mtime if KORPUS.exists() else 0.0
            c = Corpus(W / "tajik_corpus")
            fort = st.progress(0.0)
            ok, fehler = 0, []
            for i, g in enumerate(gedichte, 1):
                voll = g.get_full_text()
                try:
                    ana = json.loads(json.dumps(asdict(analysator().analyze_poem(voll)), default=str))
                    c.add_poem(title=g.title[:60], text=voll, author=autor.strip(), work_title=werk.strip(),
                               analysis=ana,
                               work_kw={"source_type": art, "publisher": verlag.strip() or None,
                                        "publication_year": int(jahr) or None,
                                        "composition_year": int(ejahr) or None, "is_draft": entwurf},
                               contributor={"anonymous": True, "source_filename": datei.name})
                    ok += 1
                except Exception as e:  # one bad segment must not stop the batch
                    fehler.append(f"{g.title[:40]}: {e}")
                fort.progress(i / len(gedichte))
            if not korpus_unveraendert(gelesen):   # an import or a recompute came in between
                st.error(t("corpus_changed"))
            else:
                apply_reading_check(c.data)
                c.save()
                st.cache_data.clear()
                from wazan.ansichten.daten import neu_lesen
                neu_lesen()
                st.markdown(f"{ok} {t('poems')} {t('added')}.")
                if fehler:
                    st.warning(f"{len(fehler)} {t('not_added')}")
                    st.write(fehler)

with a_text:
    text = st.text_area(t("poem_input"), height=260, label_visibility="collapsed", placeholder=t("poem_input"))
    if text.strip():
        try:
            zeige(text)
        except ValueError as e:
            st.warning(str(e))
        st.caption(t("not_saved"))
