"""The versions as data: the poems with several printings, or every single change of wording.

Both tables can be filtered; a click leads to the poem with its tree and the two texts side by side.
"""
import pandas as pd
import streamlit as st

from wazan import synopse
from wazan.abgleich import dichternamen, woerter
from wazan.ansichten import fassungsbaum as fb
from wazan.ansichten import verweise as v
from wazan.ansichten.daten import KORPUS, fassungskorpus, stand
from wazan.i18n import t

ARTEN = (*synopse.ARTEN, "beitext")
RELATIONEN = ("ueberarbeitung", "starke_ueberarbeitung", "neufassung", "wiederabdruck", "offen")


@st.cache_resource(show_spinner=False, max_entries=1)
def aenderungen(zeitpunkt: float) -> pd.DataFrame:
    """One row per changed verse of every printing whose wording is at hand, against the text it derives from."""
    d = fassungskorpus()
    if not KORPUS.exists():
        return pd.DataFrame([z for p in d["poems"] for z in fb.abweichungen(p["id"])])
    P, A = {p["id"]: p for p in d["poems"]}, d["authors"]
    zeilen = []
    for familie in sorted(set(fb.familien().values())):
        if len(fb.textzeugen(familie)) < 2:
            continue
        knoten, kanten = fb.graph(familie)
        texte = fb.textzeugen(familie)
        for k in kanten:
            a, b = k["von"], k["nach"]
            if not any(k["verse"].values()):
                continue
            p = P[b[0]]
            for r in synopse.gegenueberstellen(texte[a], texte[b], namen=dichternamen(d, p)):
                if r["art"] not in ARTEN or (r["art"] == "umgestellt" and r["a"]):
                    continue
                frueher = synopse.wortlaut(r["a"])
                if r["art"] == "umgestellt":   # the earlier place of the verse, for its wording there
                    frueher = [z.strip() for z in texte[a].splitlines() if z.strip()][r["ziel"] - 1]
                zeilen.append({
                    "id": b[0], "aid": p["author_id"], "von": a[1], "fassung": b[1], "title": knoten[b]["titel"],
                    "author": A.get(p["author_id"], {}).get("name", "?"),
                    "band_a": knoten[a]["band"], "jahr_a": knoten[a]["jahr"],
                    "band_b": knoten[b]["band"], "jahr_b": knoten[b]["jahr"], "beziehung": k["beziehung"],
                    "art": r["art"], "vers_a": r["a"][0][0] if r["a"] else r["ziel"],
                    "vers_b": r["b"][0][0] if r["b"] else None, "frueher": frueher,
                    "spaeter": synopse.wortlaut(r["b"]), "hash_a": knoten[a]["hash"], "hash_b": knoten[b]["hash"]})
    return pd.DataFrame(zeilen)


def gedichte(f):
    nur = st.checkbox(t("only_changed"), value=True, key="f_nur")
    if nur:
        f = f[f["ueberarbeitung"] + f["starke_ueberarbeitung"] + f["neufassung"] > 0]
    f = f.reset_index(drop=True)
    st.caption(f"{len(f)} {t('families')}")
    zeige = f.rename(columns={"wieder": "wiederabdruck"})[["title", "author", "drucke", *RELATIONEN, "von", "bis"]]
    zeige = zeige.astype({"von": "Int64", "bis": "Int64"})
    v.tabelle(zeige, {"author": lambda i: ("autor", f.iloc[i]["aid"]), None: lambda i: ("gedicht", f.iloc[i]["id"])},
              key="f_familien", hide_index=True, width="stretch", height=min(38 + 35 * len(zeige), 700),
              column_config={"title": st.column_config.TextColumn(t("poem"), width="large"), "author": t("author"),
                             "drucke": t("printings"), **{k: t("kurz_" + k) for k in RELATIONEN},
                             "von": st.column_config.NumberColumn(t("first_print"), format="%d"),
                             "bis": st.column_config.NumberColumn(t("last_print"), format="%d")})


def einzeln(f):
    c = st.columns([2, 2, 2, 3])
    fr = c[0].multiselect(t("earlier_volume"), sorted(f["band_a"].unique()), placeholder=t("all"), key="f_a")
    sp = c[1].multiselect(t("later_volume"), sorted(f["band_b"].unique()), placeholder=t("all"), key="f_b")
    ar = c[2].multiselect(t("kind_change"), ARTEN, format_func=lambda k: t("art_" + k), placeholder=t("all"), key="f_art")
    such = woerter(c[3].text_input(t("search_wording"), key="f_such"))
    for spalte, wahl in (("band_a", fr), ("band_b", sp), ("art", ar)):
        if wahl:
            f = f[f[spalte].isin(wahl)]
    if such:  # spelling variants levelled as in the comparison; the beginning of a word is enough
        def trifft(zeile):
            w = woerter(zeile["frueher"] + " " + zeile["spaeter"])
            return all(any(x.startswith(s) for x in w) for s in such)
        f = f[[trifft(z) for z in f.to_dict("records")]]
    f = f.reset_index(drop=True)
    st.caption(f"{len(f)} {t('changes_n')} \\ {f['fassung'].nunique() if len(f) else 0} {t('volumes')}")
    zeige = f[["title", "frueher", "art", "spaeter", "band_a", "jahr_a", "band_b", "jahr_b", "author"]].assign(
        art=f["art"].map(lambda k: t("art_" + k))).astype({"jahr_a": "Int64", "jahr_b": "Int64"})
    gedicht = lambda i: ("gedicht", f.iloc[i]["id"], {"von": f.iloc[i]["von"], "fassung": f.iloc[i]["fassung"]})  # noqa: E731
    v.tabelle(zeige, {"author": lambda i: ("autor", f.iloc[i]["aid"]), "band_a": lambda i: ("band", f.iloc[i]["von"]),
                      "band_b": lambda i: ("band", f.iloc[i]["fassung"]), None: gedicht},
              key="f_einzeln", hide_index=True, width="stretch", height=min(38 + 35 * len(zeige), 700),
              column_config={"title": t("poem"), "frueher": st.column_config.TextColumn(t("earlier_text"), width="large"),
                             "art": t("kind_change"), "spaeter": st.column_config.TextColumn(t("later_text"), width="large"),
                             "band_a": t("earlier_volume"), "jahr_a": st.column_config.NumberColumn(t("year"), format="%d"),
                             "band_b": t("later_volume"), "jahr_b": st.column_config.NumberColumn(t("year"), format="%d"),
                             "author": t("author")})
    ohne_text = f.drop(columns=["frueher", "spaeter", "aid", "title"])
    st.download_button(t("as_csv"), ohne_text.to_csv(index=False).encode("utf-8"), file_name="wazan_fassungen.csv", mime="text/csv")


st.title(t("versions_tab"))
if not fassungskorpus().get("poems"):
    from wazan.ansichten.daten import keine_texte
    keine_texte()
with st.spinner(t("versions_tab")):   # compared once per state of the corpus, then read from a file
    f = pd.DataFrame(fb.uebersicht())
if f.empty:
    st.write(t("no_versions"))
    st.stop()
c = st.columns([2, 3])
ansicht = c[0].radio(t("tl_view"), ["gedichte", "aenderungen"], horizontal=True, key="f_ansicht",
                     format_func=lambda k: t("poems_cap") if k == "gedichte" else t("view_changes"))
wer = c[1].multiselect(t("author"), sorted(f["author"].unique()), placeholder=t("all"), key="f_au")
if ansicht == "aenderungen":
    with st.spinner(t("view_changes")):   # about 20 s for the full corpus, once per state of it
        f = aenderungen(stand())
if f.empty:
    st.write(t("no_versions"))
    st.stop()
if wer:
    f = f[f["author"].isin(wer)]
(gedichte if ansicht == "gedichte" else einzeln)(f)
