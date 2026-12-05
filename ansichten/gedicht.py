import html
import logging
import sys
from dataclasses import asdict
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W))
logging.disable(logging.WARNING)

import json

import streamlit as st

from ansichten.daten import korpus
from i18n import t

ZEICHEN = {"—": "—", "∪": "∪", "×": "×", "?": "·"}


@st.cache_resource(show_spinner=False)
def analysator():
    from analyzer import EnhancedTajikPoemAnalyzer
    return EnhancedTajikPoemAnalyzer(enable_corpus=False)


def skansion(zeile: str):
    """Weights of one line (— long, ∪ short) and the metre candidates for it."""
    a = analysator().structural_analyzer.aruz_analyzer
    r = a.analyze_meter(zeile)
    z = []
    for s in r.line_scansion or []:
        w = s.get("weight") if isinstance(s, dict) else getattr(s, "weight", None)
        v = getattr(w, "value", w)
        z.append(ZEICHEN.get(v, "·"))
    m = r.identified_meter if r.identified_meter not in (None, "unknown") else ""
    return " ".join(z), m, r.pattern_accuracy


st.title(t("nav_poem"))
d = korpus()
P = {p["id"]: p for p in d.get("poems", [])}
W_ = d.get("works", {})

vorwahl = st.session_state.get("gedicht_id")
optionen = [""] + list(P)
c1, c2 = st.columns([2, 1])
with c2:
    pid = st.selectbox(t("poem_pick"), optionen,
                       index=optionen.index(vorwahl) if vorwahl in P else 0,
                       format_func=lambda i: "" if not i else
                       f"{P[i]['title'][:40]} \\ {W_.get(P[i]['work_id'], {}).get('title', '')}")
with c1:
    text = st.text_area(t("poem_input"), value=P[pid]["text"] if pid else "", height=220)

if not text.strip():
    st.stop()

ana = analysator().analyze_poem(text)
from corpus_core import extract_features
f = extract_features(json.loads(json.dumps(asdict(ana), default=str)))
quelle = "automatic"
if pid:
    gespeichert = P[pid].get("features", {})
    if gespeichert.get("meter_status_source") in ("human", "llm"):
        f["meter_status"], quelle = gespeichert["meter_status"], gespeichert["meter_status_source"]

st.subheader(t("result"))
k = st.columns(5)
k[0].metric(t("status"), t("status_" + f["meter_status"]))
k[1].metric(t("source"), t("src_" + quelle))
k[2].metric(t("metre"), (f.get("meter") or "—").replace("unknown", "—"))
k[3].metric(t("lines_in_metre"), f"{(f.get('meter_share') or 0):.0%}")
k[4].metric(t("radif"), f.get("radif_text") or "—")

st.subheader(t("scansion"))
st.caption(t("scansion_note"))
from analyzer import PoemPreprocessor
koerper = PoemPreprocessor().extract_poem_body(text).get("body_lines")
for zeile in koerper or [z for z in text.splitlines() if z.strip()]:
    if not zeile.strip():
        continue
    muster, metrum, genau = skansion(zeile)
    rechts = f"  {metrum} {genau:.0%}" if metrum else ""
    st.markdown(
        f"<div class='vers'><div class='tg'>{html.escape(zeile.strip())}</div>"
        f"<div class='skansion'>{muster}<span class='klein'>{html.escape(rechts)}</span></div></div>",
        unsafe_allow_html=True)

if pid and P[pid].get("fassungen"):
    st.subheader(t("versions"))
    for v in P[pid]["fassungen"]:
        st.markdown(f"{v['werk']} \\ {t('rel_' + v['beziehung'])} \\ {v['wortuebereinstimmung']:.0%} {t('matching')} "
                    f"\\ {t('decided') if v.get('entschieden') else t('provisional')}")
st.caption(t("local_note"))
