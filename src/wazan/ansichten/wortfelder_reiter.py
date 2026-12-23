"""Word fields: lists of words of one's own, counted in the texts on this computer, every hit with its verse.

Shown as a tab of the page "Wörter", for the poems of its selection. The word index knows every word but no verse; the word fields read
the texts and so need the local corpus.
"""
import pandas as pd
import streamlit as st

from wazan import wortfelder as wf
from wazan.ansichten import verweise
from wazan.ansichten.daten import korpus, stand
from wazan.corpus_core import abdruck_arten
from wazan.i18n import t

GRUPPEN = {"work": "work", "author": "author"}


@st.cache_resource(show_spinner=False, max_entries=2)
def drucke(zeitpunkt, alle):
    """Every poem once per printing that counts, with the text of that printing (read only)."""
    d = korpus()
    index = {p["id"]: p for p in d["poems"]}
    gedichte = []
    for p in d["poems"]:
        belege = {a.get("work_id"): a for a in reversed(p.get("attestations") or [])}
        arten = abdruck_arten(p, d, index)
        if not alle:
            arten = [x for x in arten[:1] if x[1] != "wieder"]
        for i, (w, art) in enumerate(arten):
            text = belege.get(w, {}).get("text") if i and art == "fassung" else None
            gedichte.append({"id": p["id"], "title": p["title"], "author_id": p["author_id"], "work_id": w,
                             "text": text or p["text"]})
    return gedichte


@st.cache_data(show_spinner=False, max_entries=20)
def wortfeld_zaehlung(zeitpunkt, aktiv, by, alle, nur=None):
    """Hits per group, the list of every hit and the words per group, for the chosen fields; nur: ids of
    the poems that count (the selection of the page), None for all."""
    from wazan.wortindex import woerter
    aktiv = {n: list(w) for n, w in aktiv}
    WK = korpus()["works"]
    gedichte = drucke(zeitpunkt, alle)
    if nur is not None:
        nur = set(nur)
        gedichte = [g for g in gedichte if g["id"] in nur]

    def gruppe(p):
        """Volumes and authors by their id, so that two volumes of the same title stay apart."""
        w = WK.get(p["work_id"], {})
        return {"work": p["work_id"], "author": p["author_id"],
                "year": w.get("composition_year") or w.get("publication_year") or "?"}[by]
    z = wf.korpus_zaehlung(gedichte, aktiv, gruppe)
    umfang = {}
    for p in gedichte:
        umfang[gruppe(p)] = umfang.get(gruppe(p), 0) + len(woerter(p["text"]))
    treffer = [{"id": p["id"], "wid": p["work_id"], "title": p["title"],
                "work": WK.get(p["work_id"], {}).get("title", ""), "nr": nr, "feld": f, "vers": vers,
                "formen": ", ".join(formen)}
               for p in gedichte for f, r in wf.treffer(p["text"], aktiv).items()
               for nr, vers, formen in r["verse"]]
    return z, treffer, umfang


def zeige(alle: bool, nur=None):
    """The tab: alle counts every printing, else each poem once at its first printing; nur: ids of the
    poems of the selection."""
    felder = wf.laden()
    namen = list(felder)
    c1, c2, c3 = st.columns([3, 1, 2], vertical_alignment="bottom")
    wahl = c1.multiselect(t("fields"), namen, default=namen[-4:], key="wf_wahl")
    by = c2.selectbox(t("group_by"), ["work", "author", "year"],
                      format_func=lambda k: {"work": t("work"), "author": t("author"), "year": t("year")}[k], key="wf_by")
    je = c3.radio(t("tl_value"), [True, False], format_func=lambda k: t("wi_per10k") if k else t("wi_hits"), horizontal=True,
                  key="wf_je")
    suche = st.text_input(t("search"), key="wf_suche")
    aktiv = {n: felder[n] for n in wahl}
    if suche.strip():
        aktiv[suche.strip()] = [w.strip() for w in suche.split(",") if w.strip()]
    d = korpus()
    WK, AU = d["works"], d["authors"]

    def gruppen_name(g):
        return {"work": lambda: WK.get(g, {}).get("title", "?"),
                "author": lambda: AU.get(g, {}).get("name", "?")}.get(by, lambda: str(g))()
    if aktiv:
        # counted by printing, a poem counts once in every work that carries it
        # (a version kept as an attestation with its own wording); else each poem once, at its first printing
        with st.spinner(t("word_fields")):   # reads every text of the selection once, then kept
            z, treffer, umfang = wortfeld_zaehlung(stand(), tuple((n, tuple(w)) for n, w in aktiv.items()), by, alle,
                                                   None if nur is None else tuple(sorted(nur)))

        def wert(g, f):
            """Hits, or hits per 10,000 words of the group: volumes differ much in size."""
            n = z[g][f]["gesamt"]
            return round(10_000 * n / umfang[g], 1) if je and umfang.get(g) else n
        spalten = {f"f{i}": f for i, f in enumerate(aktiv)}  # internal keys: a search may be called like a header
        reihen = sorted(z, key=lambda g: (gruppen_name(g), str(g)))
        verweise.tabelle(pd.DataFrame([{"gruppe": gruppen_name(g), t("wi_tokens"): umfang.get(g, 0), **{k: wert(g, f) for k, f in spalten.items()}}
                                       for g in reihen]),
                         {None: lambda i: ({"work": "band", "author": "autor"}.get(by), reihen[i])},
                         key="wf_tab", column_config={"gruppe": t(GRUPPEN.get(by, "year")), **spalten},
                         hide_index=True, width="stretch")
        with st.expander(t("every_hit")):
            if treffer:
                th = pd.DataFrame(treffer)
                st.caption(f"{len(th)} {t('hits')}")
                verweise.tabelle(th.drop(columns=["id", "wid"]),
                                 {"work": lambda i: ("band", th.iloc[i]["wid"]), None: lambda i: ("gedicht", th.iloc[i]["id"])},
                                 key="wf_treffer", hide_index=True, width="stretch",
                                 column_config={"title": t("poem"), "work": t("work"), "nr": t("nr"),
                                                "feld": t("field"), "vers": t("line"), "formen": t("forms_found")})
    with st.expander(t("edit_field")):
        bisher = st.selectbox(t("fields"), [""] + namen, format_func=lambda x: x or t("new_field"), key="wf_alt")
        name = st.text_input(t("name"), bisher, key="wf_name")
        woerter = st.text_area(t("words"), "\n".join(felder.get(bisher, [])), key="wf_woerter")
        if st.button(t("save")) and name.strip():
            neu = dict(felder)
            if bisher and bisher != name:
                neu.pop(bisher, None)
            neu[name.strip()] = [w for w in woerter.replace(",", "\n").splitlines() if w.strip()]
            wf.speichern(neu)
            st.rerun()
