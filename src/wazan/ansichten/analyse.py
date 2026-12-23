"""Analysis of one poem: result, scansion, versions, and a form for a reading by hand."""
import html
import json
import logging
from dataclasses import asdict

logging.disable(logging.WARNING)

import streamlit as st

from wazan.i18n import prozent, t, zahl

ZEICHEN = {"—": "—", "∪": "∪", "×": "×", "?": "·"}
# labels of a reading by hand: status or metre family (as in data/validierung/review.jsonl)
FAMILIEN = {"hazaj": "hazaj", "ramal": "ramal", "rajaz": "rajaz", "mudari": "muḍāriʿ", "khafif": "khafīf",
            "mujt": "mujtathth", "munsarih": "munsariḥ", "mutaqarib": "mutaqārib", "sari": "sarīʿ",
            "kamil": "kāmil", "muqtadab": "muqtaḍab", "ruba": "rubāʿī"}


@st.cache_resource(show_spinner=False)
def analysator():
    from wazan.analyzer import EnhancedTajikPoemAnalyzer
    return EnhancedTajikPoemAnalyzer(enable_corpus=False)


def skansion(zeile: str):
    """Weights of one line (— long, ∪ short) and the best metre for it."""
    from wazan.persian_meters import aufloesen, muster_von
    a = analysator().structural_analyzer.aruz_analyzer
    r = a.analyze_meter(zeile)
    m = r.identified_meter if r.identified_meter not in (None, "unknown") else ""
    sym = getattr(a, "_letzte_symbole", None)
    if sym:
        # read under the recognised metre (best path, as in Tiryaki 2026); otherwise the raw weights,
        # ⏓ = open i/u (short or long), (∪) = possible overlength
        p = muster_von(m, sym) if m and r.pattern_accuracy >= 0.85 else None
        gelesen = aufloesen(sym, p) if p else None
        if gelesen:
            z = [{"L": "—", "S": "∪", "X": "×"}[x] for x in gelesen if x]
        else:
            z = [{"L": "—", "S": "∪", "X": "×", "u": "⏓", "a": "⏓", "o": "(∪)"}.get(x, "·") for x in sym]
        return " ".join(z), m, r.pattern_accuracy
    z = []
    for s in r.line_scansion or []:
        w = s.get("weight") if isinstance(s, dict) else getattr(s, "weight", None)
        z.append(ZEICHEN.get(getattr(w, "value", w), "·"))
    return " ".join(z), m, r.pattern_accuracy


def sicherheit_text(s):
    if s is None:
        return "—"
    return f"{zahl(s)} (" + (t("cert_low") if s < 0.3 else t("cert_mid") if s < 0.7 else t("cert_high")) + ")"


ZU_LS = {"⏓": "?", "(": "", ")": "", "—": "L", "-": "L", "l": "L", "L": "L", "∪": "S", "u": "S", "U": "S", "s": "S", "S": "S", "˘": "S",
         "v": "S", "×": "X", "x": "X", "X": "X", "·": "?"}


def als_ls(muster: str) -> str:
    """'— ∪ — ×' or 'LSLX' -> 'LSLX'; spaces ignored, unknown signs as '?'."""
    return "".join(ZU_LS.get(z, "?") for z in muster if not z.isspace())


def korrektur_formular(p: dict, reihen: list, weiter=None):
    """The correction by hand of poem p, in one form: the scansion of every verse, to be confirmed or
    corrected in place, and below it the reading (binding and family). reihen = [(verse, computed pattern,
    measure, agreement)]. The scansion is saved as reference lines (data/validierung/skansion.jsonl), against
    which scripts/pruefung/skansion_pruefen.py measures the method; the reading as a line of review.jsonl,
    which every load of the corpus lays over the computed statuses."""
    from wazan.ansichten.daten import korpus_gesperrt, neu_lesen
    from wazan.corpus_core import BINDUNGEN, add_hand_reading, add_scansion_reading, label_of_binding
    with st.form(f"korrektur_{p['id']}", border=False):
        eingaben = []
        for i, (zeile, muster, metrum, genau) in enumerate(reihen):
            c = st.columns([5, 3], vertical_alignment="center")
            c[0].markdown(f"<div class='vers' style='grid-template-columns: 2.25rem 1fr; margin: 0'><span class='nr'>{i + 1}</span>"
                          f"<div class='tg'>{html.escape(zeile)}</div></div>", unsafe_allow_html=True)
            eingaben.append(c[0].text_input(zeile, value=muster, key=f"sk_{p['id']}_{i}", label_visibility="collapsed"))
            if metrum:
                c[1].markdown(f"<div class='mass'>{html.escape(metrum)} \\ {prozent(genau)}</div>", unsafe_allow_html=True)
        st.markdown(f"**{t('hand_reading')}**")
        c1, c2 = st.columns([3, 1])
        bindung = c1.radio(t("binding"), [*BINDUNGEN, "?"], horizontal=True, index=None, key=f"bindung_{p['id']}",
                           format_func=lambda k: t("lab_unclear") if k == "?" else t("bind_" + k))
        familie = c1.radio(t("family"), list(FAMILIEN), format_func=FAMILIEN.get, horizontal=True, index=None,
                           key=f"familie_{p['id']}")
        wer = c2.text_input(t("initials"), key=f"kuerzel_{p['id']}", value=st.session_state.get("kuerzel", ""))
        k = st.columns([2, 2, 3])
        lesung = k[0].form_submit_button(t("save_reading"))
        skansion = k[1].form_submit_button(t("save_scansion"))
        if (lesung or skansion) and korpus_gesperrt():
            st.warning(t("corpus_locked"))
            return
        if skansion:
            st.session_state["kuerzel"] = wer
            n = add_scansion_reading(p["text_sha256"], [(z, als_ls(e), als_ls(s)) for (z, e, _, _), s in zip(reihen, eingaben)],
                                     p["id"], wer.strip())
            st.write(f"{n} {t('lines_saved')}")
        if lesung and (bindung or familie):
            bindung = bindung or "klassisch"  # a family alone names classical verse
            lab = "?" if bindung == "?" else label_of_binding(bindung, familie)
            st.session_state["kuerzel"] = wer
            add_hand_reading(p["text_sha256"], lab, p["id"], wer.strip(), bindung=bindung, familie=familie)
            st.cache_data.clear()
            neu_lesen()
            if weiter:
                weiter()
            st.rerun()


def zeige(text: str, p: dict = None, weiter=None, formulare: bool = True):
    """Show the analysis of a text; with a corpus poem p also its stored status and, with formulare, the forms
    for a reading and a scansion by hand (page "Prüfen"); without them a link to that page."""
    from wazan.analyzer import PoemPreprocessor
    from wazan.corpus_core import certainty, extract_features
    try:
        ana = analysator().analyze_poem(text)
    except ValueError:  # too short: show the text instead of breaking the whole view
        st.warning(t("too_short"))
        st.text(text)
        return
    f = extract_features(json.loads(json.dumps(asdict(ana), default=str)))
    f["meter_status_auto"] = f["meter_status"]
    quelle = "automatic"
    if p:
        g = p.get("features", {})
        if g.get("meter_status_source") in ("human", "llm"):
            f["meter_status"], quelle = g["meter_status"], g["meter_status_source"]

    gelesen = (p or {}).get("features", {}).get("binding_read") if quelle == "human" else None
    mass = (f.get("meter") or "—").replace("unknown", "—")
    familie = (p or {}).get("features", {}).get("meter_family_read") if quelle != "automatic" else None
    # what was read by hand and what was computed stand apart: the reading names a family, the measure,
    # its share of verses and the scansion come from the rules
    werte = [(t("status"), t("status_" + f["meter_status"])), *([(t("binding"), t("bind_" + gelesen))] if gelesen else []),
             (t("source"), t("src_" + quelle)),
             *([(t("hand_reading"), FAMILIEN.get(familie, familie))] if familie else []),
             (t("metre_computed") if quelle != "automatic" else t("metre"), mass),
             (t("lines_in_metre"), prozent(f.get('meter_share') or 0)),
             (t("certainty"), "—" if quelle == "human" else sicherheit_text(certainty(f)))]
    st.markdown("<table class='werte'><tr>" + "".join(f"<th>{html.escape(k)}</th>" for k, _ in werte) +
                "</tr><tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for _, v in werte) + "</tr></table>",
                unsafe_allow_html=True)
    if quelle != "automatic" and f["meter_status_auto"] != f["meter_status"]:
        st.caption(f"{t('computed_was')}: {t('status_' + f['meter_status_auto'])}")
    if f.get("radif_text"):
        st.caption(f"{t('radif')}: {f['radif_text']}")

    if p and not formulare:
        from urllib.parse import urlencode
        ziel = urlencode({"gedicht": p["id"], "lang": st.session_state.get("lang", "de")})
        st.markdown(f"<a href='pruefen?{ziel}' target='_self'>{html.escape(t('to_review'))}</a>", unsafe_allow_html=True)

    st.markdown(f"### {t('scansion')}")
    legende = t("scansion_note")
    for z in "—∪×⏓":
        legende = legende.replace(z + " ", f"<span class='zeichen'>{z}</span> ", 1)
    st.caption(legende, unsafe_allow_html=True)
    koerper = PoemPreprocessor().extract_poem_body(text).get("body_lines")
    reihen = []
    for zeile in koerper or [z for z in text.splitlines() if z.strip()]:
        if zeile.strip():
            reihen.append((zeile.strip(), *skansion(zeile)))
    if p and formulare and reihen:
        korrektur_formular(p, reihen, weiter)
    else:
        for i, (zeile, muster, metrum, genau) in enumerate(reihen):
            rechts = f"{metrum} \\ {prozent(genau)}" if metrum else ""
            st.markdown(
                f"<div class='vers'><span class='nr'>{i + 1}</span>"
                f"<div><div class='tg'>{html.escape(zeile)}</div><div class='skansion'>{muster}</div></div>"
                f"<div class='mass'>{html.escape(rechts)}</div></div>",
                unsafe_allow_html=True)

    if p and len(p.get("attestations") or []) > 1:
        from wazan.ansichten.daten import korpus
        from wazan.ansichten.verweise import link
        from wazan.corpus_core import GEAENDERT, abdruck_arten, frueherer_druck
        d = korpus()
        belege = {a.get("work_id"): a for a in reversed(p["attestations"])}
        st.markdown(f"### {t('printings')}")
        for wid, art in abdruck_arten(p, d):
            w, a = d.get("works", {}).get(wid, {}), belege.get(wid, {})
            jahr = w.get("publication_year") or w.get("composition_year")
            teile = [w.get("title", wid)] + ([str(jahr)] if jahr else []) + \
                    ([f"{t('page')} {a['page']}"] if a.get("page") else [])
            if art == "fassung" and a.get("beziehung") in GEAENDERT:
                teile += [t("rel_" + a["beziehung"]), f"{prozent(a.get('geaendert'), 1)} {t('words_changed_of')}",
                          t("decided") if a.get("entschieden") else t("provisional")]
            elif art == "fassung":  # a version of a poem in an earlier work, listed below
                teile.append(t("rel_" + frueherer_druck(p, d)))
            else:
                teile.append(t("first_print") if art == "erst" else t("reprint"))
            st.markdown(" \\ ".join([link(teile[0], "band", wid)] + [html.escape(str(x)) for x in teile[1:]]),
                        unsafe_allow_html=True)

    if p and p.get("fassungen"):
        from wazan.ansichten.verweise import link
        st.markdown(f"### {t('versions')}")
        for v in p["fassungen"]:
            st.markdown(f"{link(v['werk'], 'gedicht', v['poem_id'])} \\ {t('rel_' + v['beziehung'])} \\ "
                        f"{prozent(v['wortuebereinstimmung'])} {t('matching')} "
                        f"\\ {t('decided') if v.get('entschieden') else t('provisional')}", unsafe_allow_html=True)
