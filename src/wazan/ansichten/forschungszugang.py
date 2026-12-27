"""Research access: key, application, poems and pages on request, own scans, reports."""
import datetime as dt
from pathlib import Path

import streamlit as st

from wazan import forschungszugang as fz
from wazan import synopse
from wazan.ansichten import synopse_html as sh
from wazan.i18n import sprache, t

st.title(t("nav_access"))
fehlt = fz.fehlende_pakete()
if fehlt:
    st.warning(t("fz_pakete_fehlen").format(pakete=", ".join(fehlt)))
    st.code("python -m pip install -r requirements.txt", language="bash")
    st.stop()
st.write(t("fz_intro"))
e = fz.einstellungen()
if e.get("meldeadresse"):
    st.caption(t("fz_rechte").format(adresse=e["meldeadresse"]))

gesucht = st.query_params.get("gedicht", "")
if gesucht and st.session_state.get("fz_adresse") != gesucht:   # once per address, so that typing stays free
    st.session_state["fz_adresse"] = st.session_state["fz_pid"] = gesucht
reiter = st.tabs([t("fz_t_zugang"), t("fz_t_antrag"), t("fz_t_abruf"), t("fz_t_scans"), t("fz_t_meldungen")],
                 default=t("fz_t_abruf") if gesucht else None)

# ------------------------------------------------------------ access
with reiter[0]:
    pub = fz.kennung(anlegen=False)
    if not pub:
        st.write(t("fz_keine_kennung"))
        if st.button(t("fz_kennung_anlegen")):
            fz.kennung()
            st.rerun()
    else:
        st.markdown(f"{t('fz_kennung')}: `{pub}`")
        st.markdown(f"{t('fz_fingerabdruck')}: `{fz.fingerabdruck(pub)}`")
        st.caption(t("fz_kennung_txt"))
        if st.button(t("fz_pruefen")):
            try:
                index = fz.verzeichnis()
                z = fz.zulassung(index)
            except Exception as err:
                st.error(f"{t('fz_server_fehlt')} ({err})")
            else:
                st.session_state["fz_zulassung"] = z or {}
                n = fz.aufraeumen(z, index)
                if z:
                    st.success(t("fz_zugelassen").format(umfang=t(f"fz_umfang_{z['umfang']}"), bis=z["bis"]))
                else:
                    st.info(t("fz_nicht_zugelassen"))
                if n:
                    st.caption(t("fz_aufgeraeumt").format(n=n))

# ------------------------------------------------------- application
with reiter[1]:
    st.write(t("fz_antrag_txt"))
    with st.form("fz_antrag"):
        c = st.columns(2)
        felder = {
            "name": c[0].text_input(t("fz_f_name")),
            "institution": c[1].text_input(t("fz_f_institution")),
            "stellung": c[0].text_input(t("fz_f_stellung")),
            "email": c[1].text_input(t("fz_f_email")),
            "nachweis": c[0].text_input(t("fz_f_nachweis")),
            "orcid": c[1].text_input("ORCID"),
            "land": c[0].text_input(t("fz_f_land")),
            "geraet": c[1].text_input(t("fz_f_geraet")),
            "vorhaben": st.text_input(t("fz_f_vorhaben")),
            "bezug": st.text_area(t("fz_f_bezug")),
            "bis": st.date_input(t("fz_f_bis"), value=dt.date(dt.date.today().year, 12, 31) + dt.timedelta(days=365)),
        }
        with st.expander(t("fz_vereinbarung")):
            st.markdown(fz.vereinbarung("de" if sprache() == "de" else "en"))
        felder["nicht_kommerziell"] = st.checkbox(t("fz_f_nicht_kommerziell"))
        felder["vereinbarung"] = st.checkbox(t("fz_f_vereinbarung"))
        felder["unterschrift"] = st.text_input(t("fz_f_unterschrift"), help=t("fz_f_unterschrift_hilfe"))
        los = st.form_submit_button(t("fz_antrag_senden"))
    sp = "de" if sprache() == "de" else "en"
    if los:
        try:
            a = fz.antrag(felder, sprache=sp)
            n = fz.antrag_senden(a)
        except ValueError as err:
            st.error(f"{t('fz_fehlt')}: {err}")
        except RuntimeError as err:
            st.error(str(err))
        else:
            st.session_state["fz_antrag"] = a
            st.success(t("fz_antrag_gesendet") if n else t("fz_antrag_wartet"))
    status = fz.antrag_status()
    if status and not los:
        st.info(t("fz_antrag_gesendet_am").format(datum=status["gesendet"]) if status.get("gesendet")
                else t("fz_antrag_wartet"))
        if not status.get("gesendet") and st.button(t("fz_erneut_senden")):
            st.success(t("fz_antrag_gesendet") if fz.senden() else t("fz_antrag_wartet"))
    a = st.session_state.get("fz_antrag") or (status or {}).get("antrag")
    if a:
        st.download_button(t("fz_pdf_kopie"), fz.antrag_pdf(a, sp),
                           file_name=f"wazan-antrag-{a['fingerabdruck']}.pdf", mime="application/pdf")

# ----------------------------------------------------- poems on request
with reiter[2]:
    st.write(t("fz_abruf_txt"))
    pid = st.text_input(t("fz_gedicht_id"), key="fz_pid", placeholder="P0001").strip()
    if pid and st.button(t("fz_abrufen")):
        try:
            st.session_state["fz_gedicht"] = fz.gedicht(pid) or {"fehlt": pid}
        except Exception as err:
            st.error(f"{t('fz_server_fehlt')} ({err})")
    g = st.session_state.get("fz_gedicht")
    if g and g.get("fehlt"):
        st.info(t("fz_kein_gedicht"))
    elif g:
        st.markdown(f"## {g.get('title') or ''}")
        st.markdown(f"<p class='pfad'>{g.get('author') or ''} \\ {g.get('work') or ''} \\ {g.get('year') or ''}</p>",
                    unsafe_allow_html=True)
        st.markdown("\n".join(f"> {z}" if z.strip() else ">" for z in (g.get("text") or "").split("\n")))
        st.caption(t("fz_zitat"))
        andere = [x for x in g.get("attestations", []) if x.get("text")]
        if andere:   # the other wordings of the poem, each beside the text above, the earlier one on the left
            st.markdown(f"### {t('versions_tab')}")
            x = st.selectbox(t("work"), andere, key=f"fz_fassung_{g['id']}", label_visibility="collapsed",
                             format_func=lambda x: " \\ ".join(str(y) for y in (x.get("year"), x.get("work")) if y))
            paar = [g, x] if (g.get("year") or 9999) <= (x.get("year") or 9999) else [x, g]
            reihen = synopse.gegenueberstellen(paar[0]["text"], paar[1]["text"], namen=[g["author"]] if g.get("author") else [])
            st.caption(" → ".join(f"{y.get('work')} ({y.get('year') or 'o. J.'})" for y in paar))
            st.markdown(sh.tafel(reihen), unsafe_allow_html=True)
            st.caption(t("synopsis_note"))
        for w, n in g.get("seiten", []):
            if st.button(t("fz_seite").format(n=n), key=f"fz_s_{w}_{n}"):
                bild = fz.seitenbild(w, n)
                if bild:
                    st.image(str(bild), width="stretch")
                else:
                    link = fz.scan_link(w, n)
                    st.markdown(f"[{t('fz_online_scan')}]({link})" if link else t("fz_keine_seite"))
        with st.form("fz_melden"):
            st.markdown(f"### {t('fz_melden')}")
            c = st.columns([2, 1, 1])
            art = c[0].selectbox(t("fz_art"), [a for a in fz.ARTEN if a != "besserer_scan"],
                                 format_func=lambda a: t(f"fz_art_{a}"))
            zeile = c[1].number_input(t("fz_zeile"), min_value=0, step=1)
            wort = c[2].number_input(t("fz_wort"), min_value=0, step=1)
            notiz = st.text_area(t("fz_notiz"))
            if st.form_submit_button(t("fz_melden_los")):
                try:
                    fz.vormerken(fz.meldung(art, notiz, poem_id=g["id"], zeile=zeile or None, wort=wort or None))
                except ValueError as err:
                    st.error(f"{t('fz_fehlt')}: {err}")
                else:
                    st.success(t("fz_gemeldet").format(n=fz.senden()))

# ------------------------------------------------------------ own scans
with reiter[3]:
    st.write(t("fz_scans_txt"))
    werke = {}
    try:
        from wazan.ansichten.daten import korpus
        werke = {w: f"{x.get('title')} ({x.get('publication_year') or '—'})" for w, x in korpus()["works"].items()}
    except Exception:  # no local corpus: the work id is typed in instead
        werke = {}
    with st.form("fz_scan"):
        werk = (st.selectbox(t("work"), sorted(werke, key=werke.get), format_func=werke.get) if werke
                else st.text_input(t("fz_werk_id")))
        ziel = st.text_input(t("fz_scan_ziel"))
        versatz = st.number_input(t("fz_versatz"), value=0, step=1, help=t("fz_versatz_txt"))
        notiz = st.text_input(t("fz_notiz"))
        c = st.columns(2)
        verlinken = c[0].form_submit_button(t("fz_verlinken"))
        einreichen = c[1].form_submit_button(t("fz_einreichen"))
    if verlinken and werk and ziel:
        try:
            fz.scan_verlinken(werk, ziel, int(versatz), notiz)
            fz.vormerken(fz.meldung_scan(werk, notiz))
            st.success(t("fz_verlinkt").format(n=fz.senden()))
        except (OSError, ValueError) as err:
            st.error(str(err))
    if einreichen and ziel:
        balken = st.progress(0.0)
        try:
            fz.scan_einreichen(Path(ziel), notiz, werk_id=werk or None, titel=werke.get(werk, ""),
                               fortschritt=lambda i, n: balken.progress(i / n))
            st.success(t("fz_eingereicht"))
        except (OSError, ValueError, RuntimeError) as err:
            st.error(str(err))
    for w, s in fz.eigene_scans().items():
        c = st.columns([4, 1])
        c[0].markdown(f"{werke.get(w, w)} \\ {s['ziel']} \\ {t('fz_versatz')} {s['versatz']}")
        if c[1].button(t("fz_entfernen"), key=f"fz_weg_{w}"):
            fz.scan_entfernen(w)
            st.rerun()

# -------------------------------------------------------------- reports
with reiter[4]:
    v = fz.vorgemerkt()
    offen = [m for m in v if not m.get("gesendet")]
    st.write(t("fz_meldungen_txt").format(n=len(v), offen=len(offen)))
    if offen and st.button(t("fz_senden")):
        st.success(t("fz_gemeldet").format(n=fz.senden()))
    for m in reversed(v[-50:]):
        st.markdown(f"{m['datum']} \\ {t('fz_art_' + m['art'])} \\ {m.get('poem_id') or m.get('werk_id')} \\ "
                    f"{m.get('notiz', '')[:80]} \\ {t('fz_gesendet') if m.get('gesendet') else t('fz_wartet')}")
