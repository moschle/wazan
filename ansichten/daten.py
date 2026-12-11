"""Shared, cached access to the local corpus for the views."""
import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W))

import pandas as pd
import streamlit as st

from corpus_core import form_label


@st.cache_data(show_spinner=False)
def korpus() -> dict:
    from corpus_core import Corpus, apply_reading_check
    d = Corpus(W / "tajik_corpus").data
    apply_reading_check(d)  # readings that arrived by git pull count at once
    return d


def _sicherheit(f):
    from corpus_core import certainty
    return certainty(f)


@st.cache_data(show_spinner=False)
def tabelle() -> pd.DataFrame:
    d = korpus()
    W_, A = d.get("works", {}), d.get("authors", {})
    rows = []
    for p in d.get("poems", []):
        w, f = W_.get(p["work_id"], {}), p.get("features", {})
        rows.append({
            "id": p["id"], "title": p.get("title", ""), "incipit": p.get("incipit", ""),
            "author": A.get(p["author_id"], {}).get("name", "?"), "work": w.get("title", "?"),
            "year": w.get("composition_year") or w.get("publication_year"),
            "status": f.get("meter_status"), "source": f.get("meter_status_source", "automatic"),
            "meter": f.get("meter") if f.get("meter") not in (None, "unknown") else "",
            "form": form_label(f.get("stanza_form")) or "", "lines": f.get("lines"),
            "meter_share": f.get("meter_share"), "radif": f.get("radif_text") or "",
            "mtld": f.get("mtld"),
            "certainty": None if f.get("meter_status_source", "automatic") == "human" else _sicherheit(f),
        })
    return pd.DataFrame(rows)
