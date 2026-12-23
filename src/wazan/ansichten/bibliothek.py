"""The library: an overview of volumes, authors and poems, and a page for each of them.

Which page is shown follows the address: ?band=<work id>, ?autor=<author id>, ?gedicht=<poem id>;
every other view links here (see verweise.py).
"""
import html
import json
import re

import altair as alt
import pandas as pd
import streamlit as st

from wazan import WURZEL, synopse
from wazan import unsicherheiten as us
from wazan.abgleich import dichternamen
from wazan.ansichten import fassungsbaum as fb
from wazan.ansichten import verweise as v
from wazan.ansichten.analyse import zeige
from wazan.ansichten.daten import baende, diagramm, frei_ohne_einzelverse, korpus, tabelle
from wazan.i18n import fehlt, prozent, sprache, t, zahl
from wazan.kindergedichte import im_werk, teil_von

df = tabelle()
if df.empty:
    from wazan.ansichten.daten import keine_texte
    if st.query_params.get("gedicht"):   # a hit from the word index, whose poem is not on this computer
        st.title(t("nav_library"))
        st.write(t("poem_not_here").format(pid=st.query_params["gedicht"]))
        if st.button(t("to_access")):
            st.switch_page("src/wazan/ansichten/forschungszugang.py", query_params={"gedicht": st.query_params["gedicht"]})
        st.stop()
    keine_texte(t("nav_library"))
d = korpus()
WK, AU = d.get("works", {}), d.get("authors", {})
B = baende()


@st.cache_data(show_spinner=False)
def vorstellungen() -> dict:
    """Life dates and introductions of the authors with their sources (data/autorinnen.json)."""
    datei = WURZEL / "data" / "autorinnen.json"
    return json.loads(datei.read_text(encoding="utf-8")) if datei.exists() else {}


MONATE = {"de": "Januar Februar März April Mai Juni Juli August September Oktober November Dezember",
          "en": "January February March April May June July August September October November December",
          "tg": "январи феврали марти апрели майи июни июли августи сентябри октябри ноябри декабри"}


def datum(s) -> str:
    """'1941' or '1941-05-20' in the words of the interface language."""
    if not s:
        return ""
    teile = str(s).split("-")
    if len(teile) < 3:
        return teile[0]
    monat = MONATE.get(sprache(), MONATE["en"]).split()[int(teile[1]) - 1]
    tag = int(teile[2])
    return {"de": f"{tag}. {monat} {teile[0]}", "en": f"{tag} {monat} {teile[0]}"}.get(sprache(), f"{tag} {monat} {teile[0]}")


def person(aid) -> dict:
    """What is known of an author: the corpus record, completed by data/autorinnen.json."""
    a = dict(AU.get(aid, {}))
    v_ = (vorstellungen().get("autorinnen") or {}).get(aid, {})
    a["geboren"] = v_.get("geboren") or a.get("birth_year")
    a["gestorben"] = v_.get("gestorben") or a.get("death_year")
    for k in ("geburtsort", "sterbeort", "auch", "quellen"):
        a[k] = v_.get(k)
    a["text"] = v_.get(sprache()) or v_.get("en") or ""
    return a


def lebensdaten(a) -> str:
    """'1941–2000', '* 1980', '† 2020' or ''."""
    g, s_ = datum(a.get("geboren"))[-4:], datum(a.get("gestorben"))[-4:]
    if g and s_:
        return f"{g}–{s_}"
    return f"* {g}" if g else (f"† {s_}" if s_ else "")


def jahreszahl(s):
    """A year column that sorts as numbers and shows without a thousands separator."""
    return pd.to_numeric(s, errors="coerce").astype("Int64")


JAHR_SPALTE = st.column_config.NumberColumn(t("year"), format="%d")


def jahr(x) -> str:
    return "" if fehlt(x) or pd.isna(x) else str(int(x))


def pfad(*teile):
    """The way back: Library \\ author \\ volume, each a link."""
    kopf = [v.link(t("nav_library"))]
    wort = st.query_params.get("wort")
    if wort:  # reached from a search: the way back to its list of poems comes first
        kopf.insert(0, f"<a href='{html.escape(v.adresse_woerter(wort, st.query_params.get('modus', '')))}' target='_self'>"
                       f"{html.escape(t('back_to_search'))}: {html.escape(wort)}</a>")
    st.markdown("<p class='pfad'>" + " \\ ".join(kopf + list(teile)) + "</p>", unsafe_allow_html=True)


def werte(paare):
    """A row of labelled values in the house style (table.werte); empty values are left out."""
    paare = [(k, w) for k, w in paare if w not in ("", None)]
    st.markdown("<table class='werte'><tr>" + "".join(f"<th>{html.escape(k)}</th>" for k, _ in paare) +
                "</tr><tr>" + "".join(f"<td>{w}</td>" for _, w in paare) + "</tr></table>",
                unsafe_allow_html=True)


def status_text(x):
    return t("status_" + x) if x else ""


def anteil(x):
    return "" if fehlt(x) else prozent(x)


def band_liste(b, key, mit_autor=True):
    """Volumes as a table; a click on the title opens the volume, on the author the author."""
    spalten = (["author"] if mit_autor else []) + ["work", "year", "publisher", "city", "n", "frei", "frei_ohne", "metrisch", "hand"]
    zeige_b = b[spalten].assign(year=jahreszahl(b["year"]), frei=b["frei"].map(anteil), frei_ohne=b["frei_ohne"].map(anteil),
                                metrisch=b["metrisch"].map(anteil), hand=b["hand"].map(anteil))
    v.tabelle(zeige_b, {"author": lambda i: ("autor", b.iloc[i]["aid"]), None: lambda i: ("band", b.iloc[i]["wid"])},
              key=key, hide_index=True, width="stretch",
              height=min(38 + 35 * len(zeige_b), 600),
              column_config={"author": t("author"), "work": t("work"), "year": JAHR_SPALTE,
                             "publisher": t("publisher"), "city": t("city"), "n": t("poems_cap"),
                             "frei": t("status_free_verse"), "frei_ohne": t("free_share_single"), "metrisch": t("status_identified"),
                             "hand": t("hand_share")})


def gedicht_liste(f, key, spalten, umbenennen):
    """Poems as a table; a click on a title opens the poem, on an author or a volume that one."""
    zeige_f = f.assign(status=f["status"].map(status_text),
                       source=f["source"].map(lambda x: t("src_" + x)),
                       year=jahreszahl(f["year"]),
                       certainty=f["certainty"].map(lambda x: "" if fehlt(x) else zahl(x)))[spalten]
    v.tabelle(zeige_f, {"author": lambda i: ("autor", f.iloc[i]["aid"]),
                        "work": lambda i: ("band", f.iloc[i]["wid"]),
                        None: lambda i: ("gedicht", f.iloc[i]["id"])},
              key=key, hide_index=True, width="stretch",
              height=min(38 + 35 * len(zeige_f), 600), column_config={**umbenennen, **({"year": JAHR_SPALTE} if "year" in spalten else {})})


GEDICHT_SPALTEN = {"id": t("nr"), "title": t("title"), "author": t("author"), "work": t("first_print"),
                   "year": t("year"), "printings": t("printings"), "status": t("status"),
                   "source": t("source"), "meter": t("metre"), "certainty": t("certainty")}


def uebersicht():
    st.title(t("nav_library"))
    st.markdown(f"{len(AU)} {t('authors')} \\ {len(WK)} {t('volumes')} \\ {len(df)} {t('poems')}")
    # only the open tab runs
    a_b, a_a, a_g, a_f = st.tabs([t("volumes"), t("authors_cap"), t("poems_cap"), t("versions_tab")],
                                 key="b_reiter", on_change="rerun")

    with a_b:
        if a_b.open:
            kinder = B["kinder"].any()
            c = st.columns([2, 3, 2] if kinder else [2, 3], vertical_alignment="bottom")
            au = c[0].multiselect(t("author"), sorted(B["author"].unique()), placeholder=t("all"), key="k_b_au")
            such = c[1].text_input(t("search_volume"), key="k_b_q")
            b = B[B["author"].isin(au)] if au else B
            if such.strip():
                b = b[b["work"].str.contains(such.strip(), case=False, regex=False)]
            if kinder and c[2].checkbox(t("children_volumes"), key="k_b_kinder"):
                b = b[b["kinder"] > 0]
            st.caption(f"{len(b)} {t('volumes')} \\ {t('click_opens')}")
            band_liste(b.reset_index(drop=True), "k_baende")

    with a_a:  # each author introduced in a few lines, the name leads to the page
        if a_a.open:
            bloecke = []
            for aid in sorted(AU, key=lambda k: AU[k].get("name", k)):
                a = person(aid)
                b, g = B[B["aid"] == aid], df[df["aid"] == aid]
                zahlen = [lebensdaten(a), f"{len(b)} {t('volume_one') if len(b) == 1 else t('volumes')}", f"{len(g)} {t('poems')}",
                          f"{t('free_share')} {anteil((g['status'] == 'free_verse').mean() if len(g) else None)}"]
                satz = re.split(r"(?<=[a-zäöüʼ“”)])\. ", a["text"], maxsplit=1)[0].rstrip(".") + "." if a["text"] else ""
                zeile = " \\ ".join(html.escape(z) for z in zahlen if z)
                bloecke.append(f"<div class='person'><h3>{v.link(a.get('name', aid), 'autor', aid)}</h3>"
                               f"<p class='klein'>{zeile}</p>"
                               + (f"<p>{html.escape(satz)}</p>" if satz else "") + "</div>")
            st.markdown("<div class='personen'>" + "".join(bloecke) + "</div>", unsafe_allow_html=True)

    with a_g:
        if a_g.open:
            kinder = df["children"].any()
            c = st.columns([2, 2, 2, 3, 2] if kinder else [2, 2, 2, 3])
            au = c[0].multiselect(t("author"), sorted(df["author"].unique()), placeholder=t("all"), key="k_au")
            werke = df[df["author"].isin(au)]["works"] if au else df["works"]
            wk = c[1].multiselect(t("work"), sorted({w for ws in werke for w in ws}), placeholder=t("all"), key="k_wk")
            stt = c[2].multiselect(t("status"), ["identified", "free_verse", "detection_failed"],
                                   format_func=lambda s: t("status_" + s), placeholder=t("all"), key="k_st")
            such = c[3].text_input(t("search_title"), key="k_q")
            f = df
            if kinder:
                wahl = c[4].selectbox(t("children"), ["mit", "ohne", "nur"], format_func=lambda k: t("children_" + k),
                                      key="k_kinder")
                if wahl != "mit":
                    f = f[f["children"] == (wahl == "nur")]
            if au:
                f = f[f["author"].isin(au)]
            if wk:  # a volume shows every poem it prints, reprints included
                f = f[f["works"].map(lambda ws: any(w in wk for w in ws))]
            if stt:
                f = f[f["status"].isin(stt)]
            if such.strip():
                f = f[f["title"].str.contains(such.strip(), case=False, regex=False)
                      | f["incipit"].str.contains(such.strip(), case=False, regex=False)]
            st.caption(f"{len(f)} {t('poems')} \\ {t('click_poem')}")
            gedicht_liste(f.reset_index(drop=True), "k_tab", list(GEDICHT_SPALTEN), GEDICHT_SPALTEN)

    with a_f:
        if a_f.open:
            from wazan.ansichten import fassungen
            fassungen.zeige()


def baum(pid):
    """The printings of a poem as a tree. Gives what the comparison verse by verse needs, or None if the
    wording of fewer than two printings is at hand."""
    familie = fb.familien().get(pid, (pid,))
    knoten, kanten = fb.graph(familie)
    if len(knoten) < 2:
        return None
    texte = fb.textzeugen(familie)
    folge = sorted(texte, key=lambda n: (knoten[n]["jahr"] or 9999, not knoten[n]["basis"], n))
    zwei = basis = None
    if len(folge) > 1:
        # the printing the address names, else the first one of this poem whose wording changed
        gewaehlt = [(k["von"], k["nach"]) for k in kanten if k["von"] in texte and k["nach"] in texte
                    and pid in (k["von"][0], k["nach"][0])]
        gewaehlt.sort(key=lambda x: (x[1] != (pid, q.get("fassung")), knoten[x[1]]["jahr"] or 9999))
        veraendert = [(k["von"], k["nach"]) for k in kanten if any(k["verse"].values())]
        zwei = next((x for x in gewaehlt if x[1] == (pid, q.get("fassung")) or x in veraendert),
                    gewaehlt[0] if gewaehlt else (folge[0], folge[1]))
        basis = f"{pid}_{q.get('von')}_{q.get('fassung')}"
        zwei = tuple(st.session_state.get(f"k_{s_}_{basis}", v_) for s_, v_ in zip(("frueher", "spaeter"), zwei))
        zwei = tuple(n if n in texte else folge[0] for n in zwei)
    st.markdown(f"### {t('versions_tab')}")
    aktuell = zwei or [n for n in knoten if n[0] == pid]
    st.markdown("<div class='baum-rahmen'>" + fb.svg(familie, aktuell=aktuell, adresse=v.adresse) + "</div>" + fb.legende(),
                unsafe_allow_html=True)
    st.caption(t("tree_note"))
    ohne = len(knoten) - len(texte)
    if ohne:
        st.caption(t("text_missing").format(n=ohne))
    return (knoten, texte, folge, zwei, basis) if zwei else None


def vers_fuer_vers(pid, knoten, texte, folge, zwei, basis):
    """Two printings of a poem side by side, verse by verse."""
    def name(n):
        k = knoten[n]
        return " \\ ".join(str(x) for x in (k["jahr"], k["band"], f"{t('page')} {k['seite']}" if k["seite"] else "") if x)
    c = st.columns(2)
    a = c[0].selectbox(t("earlier_text"), folge, index=folge.index(zwei[0]), format_func=name, key=f"k_frueher_{basis}")
    b = c[1].selectbox(t("later_text"), folge, index=folge.index(zwei[1]), format_func=name, key=f"k_spaeter_{basis}")
    if a == b:
        return
    reihen = synopse.gegenueberstellen(texte[a], texte[b], namen=dichternamen(d, fb.gedicht(pid)))
    st.caption(fb.verse_text(synopse.zaehlen(reihen)) or t("rel_wiederabdruck"))
    st.markdown(leiste_html(reihen) + synopse_html(reihen), unsafe_allow_html=True)
    st.caption(t("synopsis_note"))


def leiste_html(reihen) -> str:
    """The whole comparison at a glance: one field per row, in reading order, dark where the wording
    differs. A field leads to its row."""
    if len(reihen) < 12 or not any(r["art"] != "gleich" for r in reihen):
        return ""
    felder = "".join(f"<a href='#vers-{i}' class='{r['art']}' title='{html.escape(t('art_' + r['art']))}'></a>"
                     if r["art"] != "gleich" else "<span></span>" for i, r in enumerate(reihen))
    arten = [k for k in ("geaendert", "umgestellt", "entfallen", "neu") if any(r["art"] == k for r in reihen)]
    legende = "".join(f"<span class='eintrag'><span class='feld {k}'></span>{html.escape(t('art_' + k))}</span>" for k in arten)
    return f"<div class='leiste'>{felder}</div><div class='leiste-legende'>{legende}</div>"


def synopse_html(reihen) -> str:
    """The rows of wazan.synopse as a table: earlier verse, what happened, later verse."""
    def seite(verse, klasse):
        return "<br>".join(f"<span class='nr'>{nr}</span>" + "".join(
            html.escape(x) if art == "gleich" else f"<span class='{'lesung' if art == 'lesung' else klasse}'>{html.escape(x)}</span>"
            for x, art in teile) for nr, teile in verse)
    zeilen = []
    for i, r in enumerate(reihen):
        was = "" if r["art"] == "gleich" else t("art_" + r["art"])
        if r["ziel"]:
            was = f"{was} ({'→' if r['a'] else '←'} {r['ziel']})"
        zeilen.append(f"<tr class='{r['art']}' id='vers-{i}'><td>{seite(r['a'], 'weg')}</td><td class='was'>{html.escape(was)}</td>"
                      f"<td>{seite(r['b'], 'dazu')}</td></tr>")
    return "<table class='synopse'>" + "".join(zeilen) + "</table>"


def band_vermerk(band):
    """What the imprint calls the volume, which parts were left out, and how the poems were checked."""
    if not band:
        return
    beleg = band.get("beleg")
    zeilen = [f"{t('genre_imprint')}: " + (f"„{beleg}“" if beleg else t("genre_none"))]
    for f in band.get("fremdteile") or []:
        zeilen.append(f"{t('left_out')}: {f['art']}, {t('pages_short')} {f['seiten']}")
    g = band.get("verzeichnis") or {}
    if g:
        zeilen.append(f"{t('contents_check')}: " + (t("contents_none") if not g.get("eintraege") else
                      f"{g['eintraege']} {t('contents_entries')}, {g['fehlt']} {t('contents_missing')}"))
    st.caption("  \n".join(zeilen))


def kinder_vermerk(teil):
    """Why poems count as poems for children: the wording of the volume, or where the assignment comes from."""
    if not teil:
        return
    umfang = t("children_whole") if teil["seiten"] is None else f"{t('pages_short')} {teil['seiten'][0]}–{teil['seiten'][1]}"
    beleg = (f"„{teil['beleg']}“, {t('pages_short')} {teil['beleg_seite']}" if teil["beleg"]
             else f"{t('children_no_wording')} {teil['grundlage']}")
    st.caption(f"{t('children')} ({umfang}): {beleg}")


def band_seite(wid):
    w = WK.get(wid)
    if not w:
        st.title(t("nav_library"))
        st.info(t("not_found"))
        return
    b = B[B["wid"] == wid].iloc[0]
    aid = w.get("author_id")
    pfad(v.link(b["author"], "autor", aid))
    st.title(w.get("title", wid) + (f" ({t('draft')})" if w.get("is_draft") and t("draft") not in w.get("title", "") else ""))
    werte([(t("author"), v.link(b["author"], "autor", aid)), (t("year"), jahr(b["year"])),
           (t("publisher"), html.escape(b["publisher"])), (t("city"), html.escape(b["city"])),
           (t("source_type"), t("st_" + b["source_type"]))])
    werte([(t("poems_cap"), b["n"]), (t("first_prints"), b["erst"]), (t("changed_versions"), b["fassung"]),
           (t("reprints"), b["wieder"]), (t("children"), b["kinder"] or ""), (t("status_free_verse"), anteil(b["frei"])),
           (t("single_verses"), b["einzel"] or ""), (t("free_share_single"), anteil(b["frei_ohne"]) if b["einzel"] else ""),
           (t("status_identified"), anteil(b["metrisch"])), (t("hand_share"), anteil(b["hand"]))])
    if b["note"]:
        st.caption(f"{t('note')}: {b['note']}")
    band_vermerk(w.get("band"))
    if b["kinder"]:
        kinder_vermerk(im_werk(wid))
    o = [len(us.offen(p)) for p in d.get("poems", []) if p.get("work_id") == wid and us.offen(p)]
    if o:
        st.caption(f"{t('uncertain')}: {sum(o)} {t('uncertain_vol')} {len(o)} {t('poems_cap')}")

    from wazan.ansichten.daten import abdruck_tabelle
    abd = abdruck_tabelle()
    hier = abd[abd["wid"] == wid].reset_index(drop=True)
    m = hier[hier["meter"] != ""]["meter"].str.split().str[:2].str.join(" ").value_counts()
    if len(m):
        st.markdown(f"### {t('metres')}")
        st.markdown(" \\ ".join(f"{html.escape(k)} {n}" for k, n in m.head(8).items()))

    st.markdown(f"### {t('in_volume')}")
    st.caption(t("click_poem"))
    g = hier.merge(df[["id", "incipit", "certainty"]], on="id", how="left").assign(
        kind=hier["kind"].map(lambda k: t("kind_" + k)))
    gedicht_liste(g.assign(year=None), f"k_band_{wid}", ["id", "title", "incipit", "kind", "status", "meter", "source"],
                  {"id": t("nr"), "title": t("title"), "incipit": t("incipit"), "kind": t("printing_kind"),
                   "status": t("status"), "meter": t("metre"), "source": t("source")})

    andere = B[(B["aid"] == aid) & (B["wid"] != wid)].reset_index(drop=True)
    if len(andere):
        st.markdown(f"### {t('other_volumes')} {html.escape(b['author'])}")
        band_liste(andere, f"k_andere_{wid}", mit_autor=False)


def autor_seite(aid):
    a = AU.get(aid)
    if not a:
        st.title(t("nav_library"))
        st.info(t("not_found"))
        return
    pfad()
    st.title(a.get("name", aid))
    a = person(aid)
    b = B[B["aid"] == aid].reset_index(drop=True)
    g = df[df["aid"] == aid]
    jahre = b["year"].dropna()

    def mit_ort(d_, ort):
        return html.escape(datum(d_) + (f", {ort}" if ort and d_ else ort or ""))
    werte([(t("born"), mit_ort(a["geboren"], a["geburtsort"])), (t("died"), mit_ort(a["gestorben"], a["sterbeort"])),
           (t("also_called"), html.escape(a["auch"] or ""))])
    werte([(t("volumes"), len(b)), (t("poems_cap"), len(g)),
           (t("span"), f"{int(jahre.min())}–{int(jahre.max())}" if len(jahre) else ""),
           (t("free_share"), anteil((g["status"] == "free_verse").mean() if len(g) else None)),
           (t("free_share_single"), anteil(frei_ohne_einzelverse(g)) if len(g) and g["single"].any() else "")])
    if a["text"]:
        st.markdown(f"<p class='vorstellung'>{html.escape(a['text'])}</p>", unsafe_allow_html=True)
    if a["quellen"]:
        literatur = vorstellungen().get("literatur") or {}
        genannt = [k for k in literatur if any(q.startswith(k) for q in a["quellen"])]
        st.caption(f"{t('sources')}: " + "; ".join(a["quellen"]))
        with st.expander(t("literature")):
            for k in genannt:
                st.markdown(f"<p class='klein'>{html.escape(literatur[k])}</p>", unsafe_allow_html=True)
    varianten = [x for x in a.get("name_variants") or [] if x != a.get("name")]
    if varianten:
        st.caption(f"{t('name_variants')}: {', '.join(varianten)}")
    if a.get("notes"):
        st.caption(f"{t('note')}: {a['notes']}")

    z = b.dropna(subset=["year", "frei"])
    if len(z) > 1:
        st.markdown(f"### {t('free_by_volume')}")  # one point per volume: several can share a year
        z = z.assign(pct=(z["frei"] * 100).round(1), jahr=z["year"].astype(int), anteil_t=z["frei"].map(anteil))
        st.altair_chart(diagramm(alt.Chart(z).mark_circle(size=70, color="#000", opacity=1).encode(
            x=alt.X("jahr:Q", title=t("year"), axis=alt.Axis(format="d", tickMinStep=1, tickCount=8),
                    scale=alt.Scale(zero=False, nice=False, padding=24)),
            y=alt.Y("pct:Q", title=t("share_free_pct"), scale=alt.Scale(domain=[0, 100])),
            tooltip=[alt.Tooltip("work:N", title=t("work")), alt.Tooltip("jahr:Q", title=t("year"), format="d"),
                     alt.Tooltip("n:Q", title=t("poems_cap")), alt.Tooltip("anteil_t:N", title=t("free_share"))])
            .properties(height=260)), width="stretch")

    st.markdown(f"### {t('volumes')}")
    st.caption(t("click_opens"))
    band_liste(b, f"k_autor_{aid}", mit_autor=False)


def unsichere_stellen(p):
    """The places whose wording could not be settled, with the line they stand in."""
    o = us.offen(p)
    if o:
        st.markdown(f"**{t('uncertain')}**")
        st.caption("  \n".join((f"{t('uncertain_line')} {e['zeile']}: „{us.stelle(p, e)}“, " if e["zeile"] else "") + (e["notiz"] or e["art"])
                               for e in o))


def gedicht_seite(pid):
    p = next((x for x in d.get("poems", []) if x["id"] == pid), None)
    if not p or not (df["id"] == pid).any():
        st.title(t("nav_library"))
        st.write(t("poem_not_here").format(pid=pid))
        if st.button(t("to_access")):
            st.switch_page("src/wazan/ansichten/forschungszugang.py", query_params={"gedicht": pid})
        return
    r = df[df["id"] == pid].iloc[0]
    pfad(v.link(r["author"], "autor", r["aid"]), v.link(r["work"], "band", r["wid"]))
    st.title(p.get("title", "") or pid)
    drucke = baum(pid)
    if drucke:
        # a click in the tree or in the list of changes names a printing: then the comparison is in front
        a_gedicht, a_verse = st.tabs([t("poem"), t("line_by_line")],
                                     default=t("line_by_line") if q.get("fassung") else None)
        with a_verse:
            vers_fuer_vers(pid, *drucke)
    else:
        a_gedicht = st.container()
    with a_gedicht:
        zeige(p["text"], p)
        unsichere_stellen(p)
        kinder_vermerk(teil_von(p))
        st.caption(t("local_note"))


q = st.query_params
if q.get("gedicht"):
    gedicht_seite(q["gedicht"])
elif q.get("band"):
    band_seite(q["band"])
elif q.get("autor"):
    autor_seite(q["autor"])
else:
    uebersicht()
