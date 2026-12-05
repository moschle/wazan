"""wazan — entry point. Run: streamlit run app.py  (or double-click the wazan app)."""
import streamlit as st

from i18n import SPRACHEN, t

st.set_page_config(page_title="wazan", page_icon="◡", layout="wide")

st.markdown("""
<style>
html, body, [class*="css"] { font-feature-settings: "kern"; }
h1, h2, h3 { font-family: "Iowan Old Style", "Palatino", Georgia, serif; font-weight: 500; letter-spacing: .01em; }
.tg { font-family: "Iowan Old Style", Georgia, serif; font-size: 1.15rem; line-height: 1.35; }
.skansion { font-family: "SF Mono", Menlo, monospace; color: #6b5b3e; letter-spacing: .12em; font-size: .9rem; }
.vers { margin: .15rem 0 .7rem 0; }
.klein { color: #7a7468; font-size: .85rem; }
[data-testid="stMetricValue"] { font-family: "Iowan Old Style", Georgia, serif; }
</style>
""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown("### wazan")
    st.caption(t("app_sub"))
    st.selectbox(t("lang"), list(SPRACHEN), format_func=SPRACHEN.get, key="lang")

seiten = [
    st.Page("ansichten/start.py", title=t("nav_start"), default=True),
    st.Page("ansichten/gedicht.py", title=t("nav_poem"), url_path="gedicht"),
    st.Page("ansichten/korpus.py", title=t("nav_corpus"), url_path="korpus"),
    st.Page("pages/7_Analysis.py", title=t("nav_compare"), url_path="vergleich"),
    st.Page("pages/8_Method.py", title=t("nav_method"), url_path="methode"),
    st.Page("pages/5_Export.py", title=t("nav_data"), url_path="daten"),
    st.Page("pages/1_Analyze.py", title=t("nav_import"), url_path="import"),
]
st.navigation(seiten).run()
