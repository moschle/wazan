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
from wazan.logo import als_daten_uri, rosette  # noqa: E402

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
.skansion, .zeichen { font-family: Menlo, 'DejaVu Sans Mono', 'Cascadia Mono', Consolas, monospace; }
.skansion { font-size: .85rem; letter-spacing: .15em; }
[data-testid="stForm"] [data-testid="stTextInput"] input { font-family: Menlo, 'DejaVu Sans Mono', 'Cascadia Mono', Consolas, monospace !important; font-size: 1.05rem; letter-spacing: .12em; }
.zeichen { font-size: .85em; }
.vers { display: grid; grid-template-columns: 2.25rem minmax(0, 3fr) minmax(9rem, 2fr); column-gap: .5rem;
  align-items: baseline; margin: 0 0 .9rem 0; }
.vers .nr { font-size: .875rem; color: #666; font-variant-numeric: tabular-nums; }
.mass { font-size: .9375rem; }
.vers .mass { padding-left: 2rem; }
@media (max-width: 60rem) {
  .vers { grid-template-columns: 2.25rem minmax(0, 1fr); }
  .vers .mass { grid-column: 2; padding-left: 0; }
}
.klein { font-size: .9375rem; }
code { color: #000 !important; background: #f1f1f1 !important; border-radius: 0 !important; }
[data-testid="stFileUploaderDropzoneInstructions"] { display: none; }
[data-testid="stFileUploaderDropzone"] button [data-testid="stMarkdownContainer"] p { font-size: 0; }
[data-testid="stFileUploaderDropzone"] button [data-testid="stMarkdownContainer"] p::after {
  content: var(--wazan-datei); font-size: 1rem; }
table.synopse { border-collapse: collapse; width: 100%; margin: .5rem 0; }
table.synopse td { border: 0 !important; padding: .15rem .75rem .15rem 0 !important; vertical-align: top; width: 43%; font-size: 1.0625rem; }
table.synopse td.was { width: 14%; font-size: .8125rem; color: #666; padding-top: .3rem !important; }
table.synopse .nr { display: inline-block; min-width: 1.9rem; color: #666; font-size: .8125rem; font-variant-numeric: tabular-nums; }
table.synopse .weg { color: #666; text-decoration: line-through; }
table.synopse .gesperrt { color: #666; font-style: italic; }
table.synopse .dazu { background: #e4e4e4; }
table.synopse .lesung { text-decoration: underline dotted #888; text-underline-offset: .2em; }
.leiste { display: flex; height: 1.1rem; border: 1px solid #000; margin: .5rem 0 .25rem; }
.leiste > * { flex: 1 1 0; min-width: 0; }
.leiste a.geaendert, .leiste-legende .geaendert { background: #999; }
.leiste a.entfallen, .leiste-legende .entfallen { background: linear-gradient(#fff 50%, #000 50%); }
.leiste a.neu, .leiste-legende .neu { background: linear-gradient(#000 50%, #fff 50%); }
.leiste a.umgestellt, .leiste-legende .umgestellt { background: repeating-linear-gradient(135deg, #000 0 2px, #fff 2px 5px); }
.leiste-legende { font-size: .8125rem; color: #666; margin-bottom: .5rem; }
.leiste-legende .eintrag { margin-right: 1.25rem; white-space: nowrap; }
.leiste-legende .feld { display: inline-block; width: .9rem; height: .7rem; border: 1px solid #000; margin-right: .35rem; vertical-align: -1px; }
tr[id^='vers-'] { scroll-margin-top: 5rem; }
table.werte { border-collapse: collapse; margin: .5rem 0 1.5rem; }
table.werte th, table.werte td { border: 0 !important; background: none !important; text-align: left; vertical-align: top; padding: 0 2rem .15rem 0 !important; }
table.werte th { white-space: nowrap; }
table.werte th { font-weight: 400 !important; font-size: .875rem !important; }
table.werte td { font-size: 1.125rem !important; }
.stButton button p, .stDownloadButton button p, .stFormSubmitButton button p { color: #fff !important; }
hr { border-color: #000; }
[data-testid="stAlertContainer"] { background: #fff !important; border: 1px solid #000; border-radius: 0; color: #000 !important; }
:root { --wazan-datei: 'WAZAN_DATEI'; }
[data-testid^="stStatusWidgetRunning"], [data-testid="stStatusWidgetNewYearsIcon"] {
  width: 2.75rem !important; height: 2.75rem !important; background: url("WAZAN_ARBEIT") center / contain no-repeat !important;
  animation: none !important; border: 0 !important; border-radius: 0 !important; }
[data-testid^="stStatusWidgetRunning"] > *, [data-testid="stStatusWidgetNewYearsIcon"] > * { display: none !important; }
.wortmarke { display: flex; align-items: center; gap: .9rem; font-size: 2.1rem; margin: 0 0 3rem; line-height: 1.2; }
.personen { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(24rem, 100%), 1fr)); column-gap: 3rem; row-gap: 1.5rem; margin-top: 1rem; }
.person h3 { margin: 0 0 .2rem; padding: 0; }
.person p { margin: 0 0 .35rem; }
.person .klein { color: #666; }
.vorstellung { max-width: 46rem; margin: .5rem 0 .75rem; }
.baum-rahmen { overflow-x: auto; margin: .5rem 0 .5rem; }
.baum text { font-family: 'PT Serif', Georgia, serif; }
.baum .jahr { font-size: 13px; fill: #666; }
.baum .titel { font-size: 13px; font-weight: 700; fill: #000; }
.baum a .titel { text-decoration: underline; }
.baum .band { font-size: 12px; fill: #444; }
.baum .kante { font-size: 11px; fill: #666; }
.baum-legende { display: flex; flex-wrap: wrap; gap: 1.5rem; font-size: .875rem; margin: .25rem 0 .5rem; }
.baum-legende svg { vertical-align: middle; }
.pfad { font-size: .9375rem; color: #666; margin: 0 0 .6rem; }
.wortmarke img { width: 2.6rem; height: 2.6rem; margin-right: .9rem; vertical-align: -.55rem; }
</style>
""".replace("WAZAN_DATEI", t("choose_file")).replace("WAZAN_ARBEIT", als_daten_uri(rosette(animiert=True))),
    unsafe_allow_html=True)  # streamlit's upload button is English only

with st.sidebar:
    # a link into the library reloads the page and names the language in the address
    gewaehlt = st.query_params.get("lang")
    st.radio(t("lang"), list(SPRACHEN), format_func=SPRACHEN.get, key="lang", horizontal=True,
             index=list(SPRACHEN).index(gewaehlt) if gewaehlt in SPRACHEN else 1, label_visibility="collapsed")
    neu = os.environ.get("WAZAN_NEUES_RELEASE", "") if os.environ.get("WAZAN_NEUES_COMMIT") else ""
    if neu and not os.environ.get("WAZAN_NEUSTART"):
        if st.button(t("update_now").format(tag=neu)):
            import wazan_app
            if wazan_app.aktualisieren(nur_tag=neu, nur_commit=os.environ.get("WAZAN_NEUES_COMMIT", "")) == neu:
                # the code on disk is now newer than the code loaded here: stop until restart
                os.environ["WAZAN_NEUSTART"] = neu
            else:
                st.error(t("update_failed"))
    if os.environ.get("WAZAN_GESPERRT"):
        st.caption(t("update_blocked").format(dateien=os.environ["WAZAN_GESPERRT"]))
    st.caption(f"wazan {software_version()}")

if os.environ.get("WAZAN_NEUSTART"):
    st.success(t("update_done").format(tag=os.environ["WAZAN_NEUSTART"]))
    st.stop()

seiten = [
    st.Page("src/wazan/ansichten/start.py", title=t("nav_start"), default=True),
    st.Page("src/wazan/ansichten/bibliothek.py", title=t("nav_library"), url_path="bibliothek"),
    st.Page("src/wazan/ansichten/fassungen.py", title=t("versions_tab"), url_path="fassungen"),
    st.Page("src/wazan/ansichten/pruefen.py", title=t("nav_review"), url_path="pruefen"),
    st.Page("src/wazan/ansichten/vergleich.py", title=t("nav_compare"), url_path="vergleich"),
    st.Page("src/wazan/ansichten/woerter.py", title=t("nav_words"), url_path="woerter"),
    st.Page("src/wazan/ansichten/erklaerung.py", title=t("nav_help"), url_path="erklaerung"),
    st.Page("src/wazan/ansichten/daten_seite.py", title=t("nav_data"), url_path="daten"),
    st.Page("src/wazan/ansichten/forschungszugang.py", title=t("nav_access"), url_path="forschungszugang"),
]
from wazan import zugangsverwaltung  # noqa: E402
if zugangsverwaltung.admin_vorhanden():  # only on the project lead's computer
    seiten.append(st.Page("src/wazan/ansichten/verwaltung.py", title="Verwaltung", url_path="verwaltung"))
st.navigation(seiten).run()
