"""Links between the views: a volume, an author or a poem named anywhere leads to its page in the library."""
import html
from urllib.parse import urlencode

import streamlit as st

BIBLIOTHEK = "src/wazan/ansichten/bibliothek.py"


def oeffnen(art: str, schluessel: str, **weitere):
    """Go to the library page of a volume ('band'), an author ('autor') or a poem ('gedicht').

    weitere: further parameters of the address, e.g. the printings to compare (von, fassung).
    """
    st.switch_page(BIBLIOTHEK, query_params={art: schluessel, **weitere, "lang": st.session_state.get("lang", "de")})


def link(text, art: str = "", schluessel: str = "") -> str:
    """An inline link (HTML) to a page of the library, or to its overview without art.

    It reloads the page, so it carries the language of the interface along.
    """
    return f"<a href='{html.escape(adresse(art, schluessel))}' target='_self'>{html.escape(str(text))}</a>"


def adresse(art: str = "", schluessel: str = "", **weitere) -> str:
    """The address of a page of the library, with the language of the interface."""
    q = {art: schluessel, **weitere} if art else {}
    q["lang"] = st.session_state.get("lang", "de")
    return "bibliothek?" + urlencode(q)


def adresse_woerter(wort: str, modus: str = "") -> str:
    """The address of the search for a word on the page "Wörter"."""
    q = {"wort": wort, **({"modus": modus} if modus else {}), "lang": st.session_state.get("lang", "de")}
    return "woerter?" + urlencode(q)


def seite(pfad: str, text: str) -> str:
    """An inline link (HTML) to another page of the app by its address ('woerter', 'forschungszugang')."""
    q = urlencode({"lang": st.session_state.get("lang", "de")})
    return f"<a href='{html.escape(pfad)}?{q}' target='_self'>{html.escape(str(text))}</a>"


def tabelle(daten, ziele: dict, key: str, **kw):
    """st.dataframe whose cells lead into the library.

    ziele maps a column of daten to a function of the row position that gives (art, schluessel),
    (art, schluessel, further parameters) or None; the entry None stands for every other column.
    """
    ereignis = st.dataframe(daten, on_select="rerun", selection_mode="single-cell", key=key, **kw)
    zellen = ereignis.selection.cells if ereignis else []
    if not zellen:
        return
    zeile, spalte = zellen[0]
    f = ziele.get(spalte, ziele.get(None))
    ziel = f(zeile) if f else None
    if ziel and ziel[0] and ziel[1]:
        st.session_state.pop(key, None)  # back on this page the table starts without a selection
        oeffnen(*ziel[:2], **(ziel[2] if len(ziel) > 2 else {}))
