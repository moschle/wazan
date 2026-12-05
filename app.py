"""wazan. start: streamlit run app.py, or the wazan app."""
import streamlit as st

from i18n import SPRACHEN, t

st.set_page_config(page_title="wazan", page_icon="assets/favicon.png", layout="wide")

st.markdown("""
<style>
html, body, .stApp, [class*="st-"], button, input, textarea, select {
  font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif !important; color: #000; }
.stApp { background: #fff; }
.block-container { max-width: 100rem; padding: 3rem 3rem 5rem; }
h1 { font-weight: 500 !important; font-size: 2rem !important; letter-spacing: -.02em; margin-bottom: 3rem !important; }
h2, h3 { font-weight: 500 !important; font-size: 1.25rem !important; letter-spacing: -.01em; }
p, li { font-size: 1.0625rem; line-height: 1.45; }
a { color: inherit !important; text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: .18em; }
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
  background: #000; color: #fff; border: 0; border-radius: 0; font-weight: 500; padding: .75rem 1.1rem; }
.stButton > button:hover, .stDownloadButton > button:hover { background: #333; color: #fff; }
[data-baseweb="select"] > div, textarea, input, [data-testid="stFileUploaderDropzone"] { border-radius: 0 !important; }
[data-testid="stSidebar"] { background: #fff; border-right: 1px solid #000; }
[data-testid="stMetricLabel"] p { font-size: .9375rem; }
[data-testid="stMetricValue"] { font-weight: 500; font-size: 1.5rem; }
.tg { font-size: 1.15rem; line-height: 1.4; }
.skansion { font-family: Menlo, monospace; font-size: .85rem; letter-spacing: .15em; }
.vers { margin: 0 0 .9rem 0; }
.klein { font-size: .9375rem; }
hr { border-color: #000; }
</style>
""", unsafe_allow_html=True)

with st.sidebar:
    st.image("assets/wazan_1024.png", width=72)
    st.markdown(t("untertitel"))
    st.radio(t("lang"), list(SPRACHEN), format_func=SPRACHEN.get, key="lang", horizontal=True,
             index=1, label_visibility="collapsed")

seiten = [
    st.Page("ansichten/start.py", title=t("nav_start"), default=True),
    st.Page("ansichten/gedicht.py", title=t("nav_poem"), url_path="gedicht"),
    st.Page("ansichten/korpus.py", title=t("nav_corpus"), url_path="korpus"),
    st.Page("ansichten/vergleich.py", title=t("nav_compare"), url_path="vergleich"),
    st.Page("ansichten/methode.py", title=t("nav_method"), url_path="methode"),
    st.Page("ansichten/daten_seite.py", title=t("nav_data"), url_path="daten"),
    st.Page("ansichten/hinzufuegen.py", title=t("nav_import"), url_path="hinzufuegen"),
]
st.navigation(seiten).run()
