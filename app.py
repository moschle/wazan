"""wazan. start: streamlit run app.py, or the wazan app (python3 wazan_app.py)."""
import os
import sys
from pathlib import Path

# The package lives in src/wazan/; this makes it importable without installing it.
SRC = str(Path(__file__).resolve().parent / "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import streamlit as st  # noqa: E402

from wazan.corpus_core import software_version  # noqa: E402
from wazan.i18n import SPRACHEN, t  # noqa: E402

st.set_page_config(page_title="wazan", page_icon="assets/favicon.png", layout="wide")

st.markdown("""
<style>
@font-face { font-family: 'PT Serif'; src: url('app/static/fonts/PT_Serif-Web-Regular.ttf') format('truetype'); font-display: swap; font-weight: 400; }
@font-face { font-family: 'PT Serif'; src: url('app/static/fonts/PT_Serif-Web-Bold.ttf') format('truetype'); font-display: swap; font-weight: 700; }
@font-face { font-family: 'PT Serif'; src: url('app/static/fonts/PT_Serif-Web-Italic.ttf') format('truetype'); font-display: swap; font-style: italic; }
html, body, .stApp, p, li, td, th, label, h1, h2, h3, button, input, textarea, select,
[data-testid="stMarkdownContainer"], [data-testid="stWidgetLabel"], [data-baseweb] {
  font-family: 'PT Serif', 'Noto Serif', Georgia, serif; color: #000; }
[data-testid="stIconMaterial"], .material-symbols-rounded, span[class*="Icon"] {
  font-family: 'Material Symbols Rounded' !important; }
.stApp { background: #fff; }
.block-container { max-width: 100rem; padding: 3rem 3rem 5rem; }
h1, h2, h3, [data-testid="stHeading"] * { font-family: 'PT Serif', 'Noto Serif', Georgia, serif !important; }
h1 { font-weight: 400 !important; font-size: 2.1rem !important; letter-spacing: 0; margin-bottom: 3rem !important; }
h2, h3 { font-weight: 700 !important; font-size: 1.2rem !important; letter-spacing: 0; }
p, li { font-size: 1.0625rem; line-height: 1.45; }
a { color: inherit !important; text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: .18em; }
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
  background: #000; color: #fff; border: 0; border-radius: 0; font-weight: 400; padding: .75rem 1.1rem; }
.stButton > button:hover, .stDownloadButton > button:hover { background: #333; color: #fff; }
[data-baseweb="select"] > div, textarea, input, [data-testid="stFileUploaderDropzone"] { border-radius: 0 !important; }
[data-testid="stSidebar"] { background: #fff; border-right: 1px solid #000; }
[data-testid="stMetricLabel"] p { font-size: .9375rem; }
[data-testid="stMetricValue"] { font-weight: 500; font-size: 1.5rem; }
.tg { font-size: 1.15rem; line-height: 1.4; }
.skansion { font-family: Menlo, monospace; font-size: .85rem; letter-spacing: .15em; }
.vers { margin: 0 0 .9rem 0; }
.klein { font-size: .9375rem; }
table.werte { border-collapse: collapse; margin: .5rem 0 1.5rem; }
table.werte th, table.werte td { border: 0 !important; background: none !important; text-align: left; white-space: nowrap; padding: 0 2.5rem .15rem 0 !important; }
table.werte th { font-weight: 400 !important; font-size: .875rem !important; }
table.werte td { font-size: 1.125rem !important; }
.stButton button p, .stDownloadButton button p, .stFormSubmitButton button p { color: #fff !important; }
hr { border-color: #000; }
</style>
""", unsafe_allow_html=True)

with st.sidebar:
    st.radio(t("lang"), list(SPRACHEN), format_func=SPRACHEN.get, key="lang", horizontal=True,
             index=1, label_visibility="collapsed")
    neu = os.environ.get("WAZAN_NEUES_RELEASE", "") if os.environ.get("WAZAN_NEUES_COMMIT") else ""
    if neu and not os.environ.get("WAZAN_NEUSTART"):
        st.info(t("update_available").format(tag=neu))
        if st.button(t("update_now").format(tag=neu)):
            import wazan_app
            if wazan_app.aktualisieren(nur_tag=neu, nur_commit=os.environ.get("WAZAN_NEUES_COMMIT", "")) == neu:
                # the code on disk is now newer than the code loaded here: stop until restart
                os.environ["WAZAN_NEUSTART"] = neu
            else:
                st.error(t("update_failed"))
    st.caption(f"wazan {software_version()}")

if os.environ.get("WAZAN_NEUSTART"):
    st.success(t("update_done").format(tag=os.environ["WAZAN_NEUSTART"]))
    st.stop()

seiten = [
    st.Page("src/wazan/ansichten/start.py", title=t("nav_start"), default=True),
    st.Page("src/wazan/ansichten/bibliothek.py", title=t("nav_library"), url_path="bibliothek"),
    st.Page("src/wazan/ansichten/pruefen.py", title=t("nav_review"), url_path="pruefen"),
    st.Page("src/wazan/ansichten/vergleich.py", title=t("nav_compare"), url_path="vergleich"),
    st.Page("src/wazan/ansichten/erklaerung.py", title=t("nav_help"), url_path="erklaerung"),
    st.Page("src/wazan/ansichten/daten_seite.py", title=t("nav_data"), url_path="daten"),
]
st.navigation(seiten).run()
