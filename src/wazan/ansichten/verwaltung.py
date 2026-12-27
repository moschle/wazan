"""The project lead's desk for the research access: inbox, applications, reports, members, store.

Shown only on the computer that holds the lead's key (keychain). Everything it shows lies encrypted
in ~/wazan-zugang, outside the app and the repository, so an update of the app changes none of it.
The page is in German; it has one reader.
"""
import datetime as dt
from pathlib import Path

import streamlit as st

from wazan import WURZEL
from wazan import forschungszugang as fz
from wazan import zugangsverwaltung as zv

st.title("Verwaltung")
if fz.fehlende_pakete():
    st.warning("Es fehlen Pakete: " + ", ".join(fz.fehlende_pakete())
               + ". Bitte wazan über wazan_app.py starten oder im Ordner der App ausführen:")
    st.code("python -m pip install -r requirements.txt", language="bash")
    st.stop()
if not zv.admin_vorhanden():
    st.info("Diese Seite gibt es nur auf dem Rechner der Projektleitung: Hier liegt kein Schlüssel der Projektleitung.")
    st.stop()

KORPUS = WURZEL / "tajik_corpus" / "corpus" / "corpus.json"


def gemeldet(text: str) -> None:
    st.session_state["vw_meldung"] = text
    st.rerun()


if st.session_state.get("vw_meldung"):
    st.success(st.session_state.pop("vw_meldung"))

u = zv.uebersicht()
c = st.columns(5)
c[0].metric("Offene Anträge", u["antraege"])
c[1].metric("Offene Meldungen", u["meldungen"])
c[2].metric("Mitglieder", u["mitglieder"])
c[3].metric("Eingereichte Scans", u["scans"])
c[4].metric("Löschung fällig", u["faellig"])

if st.button("Eingang vom Server abholen", type="primary"):
    vorher = len(zv.unlesbare())
    try:
        neu = zv.eingang_abholen()
    except RuntimeError as err:
        st.error(f"Abholen ging nicht: {err}")
    else:
        n = {a: sum(1 for x in neu if x.get("art") == a) for a in ("antrag", "scan")}
        unlesbar = len(zv.unlesbare()) - vorher
        gemeldet(f"Abgeholt: {n['antrag']} Anträge, {len(neu) - n['antrag'] - n['scan']} Meldungen, {n['scan']} Scans. "
                 "Auf dem Server ist das Abgeholte gelöscht."
                 + (f" {unlesbar} unlesbare Einträge liegen in {zv.ordner() / 'unlesbar'}." if unlesbar else ""))

reiter = st.tabs(["Anträge", "Meldungen", "Mitglieder", "Ablage und Sperren", "Scans", "Fristen und Protokoll", "Einstellungen"])

# ------------------------------------------------------------ applications
with reiter[0]:
    offen = zv.antraege()
    if not offen:
        st.write("Keine offenen Anträge.")
    for e in offen:
        a, nr = e["antrag"], e["nr"]
        sig = a.get("unterschrift") or {}
        with st.container(border=True):
            st.markdown(f"### Nr. {nr}: {a['name']}")
            st.markdown(f"{a['institution']} \\ {a['stellung']} \\ {a.get('land') or 'Land nicht genannt'} \\ {a['email']}")
            st.markdown(f"**Vorhaben:** {a['vorhaben']}  \n**Bezug zu wazan:** {a['bezug']}  \n"
                        f"**Nachweis der Zugehörigkeit:** {a['nachweis']}  \n"
                        f"**Zugang gewünscht bis:** {a['bis']} \\ **eingegangen:** {e.get('eingang') or '—'}")
            passt = fz.fingerabdruck(a["kennung"]) == a.get("fingerabdruck")
            st.caption(f"Unterschrieben von {sig.get('name', '—')} am {sig.get('zeitpunkt', '—')} \\ "
                       f"Kennung {a.get('fingerabdruck')} {'passt' if passt else 'PASST NICHT ZUM SCHLÜSSEL'}")
            s = st.columns([1, 1, 2])
            umfang = s[0].selectbox("Umfang", fz.UMFAENGE, key=f"vw_u_{nr}",
                                    format_func={"voll": "alles", "gemeinfrei": "nur Gemeinfreies",
                                                 "auszug": "nur genannte Gedichte"}.get)
            bis = s[1].date_input("Zugang bis", value=dt.date.fromisoformat(a["bis"]), key=f"vw_b_{nr}")
            gedichte = s[2].text_input("Gedichte (nur bei Auszug, mit Komma)", key=f"vw_g_{nr}", placeholder="P0001, P0002")
            vermerk = st.text_input("Prüfvermerk: wie hast du die Zugehörigkeit geprüft?", key=f"vw_v_{nr}",
                                    placeholder="Personalseite Univ. Chudschand gesehen")
            k = st.columns([1, 1, 2])
            if k[0].button("Aufnehmen", key=f"vw_auf_{nr}", type="primary"):
                try:
                    m = zv.aufnehmen(nr, umfang, vermerk, bis=bis.isoformat(),
                                     gedichte=[g.strip() for g in gedichte.split(",") if g.strip()])
                except ValueError as err:
                    st.error(str(err))
                else:
                    gemeldet(f"{m['name']} ist aufgenommen. Jetzt unter „Ablage und Sperren“ die Ablage neu bauen und "
                             "hochladen, erst dann kann die Person abrufen.")
            grund = k[2].text_input("Grund der Ablehnung", key=f"vw_gr_{nr}", label_visibility="collapsed",
                                    placeholder="Grund der Ablehnung")
            if k[1].button("Ablehnen", key=f"vw_ab_{nr}"):
                if not grund.strip():
                    st.error("Bitte einen Grund angeben.")
                else:
                    zv.ablehnen(nr, grund)
                    gemeldet(f"Antrag Nr. {nr} abgelehnt. Er wird nach sechs Monaten gelöscht.")

# ------------------------------------------------------------ reports
with reiter[1]:
    offen = zv.meldungen()
    if not offen:
        st.write("Keine offenen Meldungen.")
    for m in offen:
        with st.container(border=True):
            ort = (f"Zeile {m['zeile']}" + (f", Wort {m['wort']}" if m.get("wort") else "")) if m.get("zeile") else ""
            st.markdown(f"**Nr. {m['nr']}** \\ {m['datum']} \\ {m['art']} \\ {m.get('poem_id') or m.get('werk_id')} \\ {ort}")
            st.write(m.get("notiz", ""))
            if m.get("link"):
                st.markdown(f"[{m['link']}]({m['link']})")
            s = st.columns([3, 1, 1])
            notiz = s[0].text_input("Notiz", key=f"vw_mn_{m['nr']}", label_visibility="collapsed", placeholder="Notiz zur Entscheidung")
            for spalte, status, wort in ((s[1], "geprüft", "Trifft zu"), (s[2], "verworfen", "Verwerfen")):
                if spalte.button(wort, key=f"vw_m_{status}_{m['nr']}"):
                    zv.entscheiden(m["nr"], status, notiz, KORPUS if KORPUS.exists() else None)
                    gemeldet(f"Meldung Nr. {m['nr']}: {status}." + (" Sie steht jetzt als Unsicherheit am Gedicht." if KORPUS.exists() else ""))

# ------------------------------------------------------------ members
with reiter[2]:
    alle = zv.mitglieder()
    if not alle:
        st.write("Noch keine Mitglieder.")
    heute = dt.date.today().isoformat()
    for m in alle:
        with st.container(border=True):
            stand = "widerrufen" if m.get("widerrufen") else ("abgelaufen" if zv.ende(m) < heute else "aktiv")
            st.markdown(f"**{m['name']}** \\ {m['institution']} \\ {m.get('land') or '—'} \\ {stand}")
            st.caption(f"Umfang: {m['umfang']}" + (f" ({', '.join(m['gedichte'])})" if m.get("gedichte") else "")
                       + f" \\ seit {m['seit']} \\ bis {zv.ende(m)} \\ Kennung {m['fingerabdruck']} \\ {m['pruefvermerk']}")
            if stand == "aktiv" and st.button("Zugang widerrufen", key=f"vw_w_{m['fingerabdruck']}"):
                zv.widerrufen(m["fingerabdruck"])
                gemeldet(f"Zugang von {m['name']} widerrufen. Jetzt die Ablage neu bauen und hochladen, damit er endet.")

# ------------------------------------------------------------ store, blocks
with reiter[3]:
    srv = zv.server()
    index = zv.ablage_ordner() / "forschungsdaten.json"
    st.write("Die Ablage enthält jedes Gedicht und jede Scanseite einzeln, verschlüsselt für genau die Mitglieder, "
             "die sie sehen dürfen. Nach jeder Aufnahme, jedem Widerruf und jeder Sperre: neu bauen und hochladen.")
    if index.exists():
        import json
        i = json.loads(index.read_text(encoding="utf-8"))
        st.caption(f"Zuletzt gebaut: Stand {i.get('stand')}, {i.get('texte')} Texte, {i.get('seiten')} Seiten, "
                   f"{len(i.get('mitglieder', {}))} Mitglieder, {len(i.get('gesperrt', []))} Sperren.")
    scans = Path(srv["scans"]).expanduser() if srv.get("scans") else None
    if not KORPUS.exists():
        st.warning(f"Kein Korpus unter {KORPUS}.")
    if scans is None or not scans.is_dir():
        st.caption("Kein Ordner mit Seitenbildern eingestellt (Reiter „Einstellungen“): Die Ablage enthält dann nur Texte.")
    s = st.columns(2)
    if s[0].button("Ablage neu bauen", disabled=not KORPUS.exists()):
        with st.spinner("Verschlüssele …"):
            i = zv.ablage_bauen(KORPUS, scans if scans and scans.is_dir() else None, zv.ablage_ordner())
        gemeldet(f"Gebaut: {i['texte']} Texte und {i['seiten']} Seiten für {len(i['mitglieder'])} Mitglieder. Jetzt hochladen.")
    if s[1].button("Ablage hochladen", disabled=not index.exists()):
        try:
            with st.spinner("Lade hoch …"):
                zv.ablage_hochladen()
        except RuntimeError as err:
            st.error(f"Hochladen ging nicht: {err}")
        else:
            gemeldet("Hochgeladen. Der Server hat jetzt den gebauten Stand.")
    st.markdown("### Sperren")
    st.write("Wenn ein Rechteinhaber es verlangt: sofort sperren, dann neu bauen und hochladen.")
    with st.form("vw_sperre"):
        s = st.columns([1, 2, 2])
        was = s[0].selectbox("Was", ["Gedicht", "Seite", "Band"])
        ziel = s[1].text_input("Kennung", placeholder="P0001  oder  WERK/0012  oder  WERK")
        grund = s[2].text_input("Grund")
        if st.form_submit_button("Sperren"):
            import re
            ziel = ziel.strip().strip("/")
            muster = {"Gedicht": r"[A-Za-z0-9_-]+", "Seite": r"[A-Za-z0-9_-]+/\d{1,4}", "Band": r"[A-Za-z0-9_-]+"}[was]
            if not re.fullmatch(muster, ziel) or not grund.strip():
                st.error("Kennung oder Grund fehlt oder passt nicht.")
            else:
                if was == "Seite":
                    werk, n = ziel.split("/")
                    ziel = f"{werk}/{int(n):04d}"
                zv.sperren(("texte/" if was == "Gedicht" else "seiten/") + ziel, grund)
                gemeldet("Gesperrt. Jetzt die Ablage neu bauen und hochladen.")
    for p in zv.sperrliste():
        st.markdown(f"- `{p}`")

# ------------------------------------------------------------ submitted scans
with reiter[4]:
    es = zv.eingereichte_scans()
    st.write("Eingereichte Komplettscans liegen entschlüsselt hier auf dem Rechner. Du pflegst sie über die übliche Importkette ein.")
    if not es:
        st.write("Keine eingereichten Scans.")
    for f in es:
        st.markdown(f"- `{f}` ({f.stat().st_size / 1e6:.1f} MB)")

# ------------------------------------------------------------ retention, log
with reiter[5]:
    f = zv.fristen()
    if f:
        for x in f:
            st.markdown(f"- {x['art']} \\ Kennung {x['fingerabdruck']} \\ fällig seit {x['frist']}")
        if st.button("Fälliges löschen"):
            n = len(zv.faellige_loeschen())
            gemeldet(f"{n} Einträge mit ihren Unterlagen gelöscht.")
    else:
        st.write("Nichts zur Löschung fällig. Mitglieder: drei Jahre nach Ende des Jahres, in dem der Zugang endete. "
                 "Abgelehnte Anträge: sechs Monate.")
    st.markdown("### Protokoll")
    for p in reversed(zv.protokoll()[-100:]):
        st.caption(" \\ ".join(f"{k}: {v}" for k, v in p.items()))

# ------------------------------------------------------------ settings
with reiter[6]:
    st.write("Diese Angaben liegen nur auf diesem Rechner, bei den Unterlagen.")
    st.code(zv.admin_kennung(), language=None)
    st.caption(f"Öffentlicher Schlüssel der Projektleitung. Der geheime Teil liegt im Schlüsselbund. Unterlagen: {zv.ordner()}")
    if fz.einstellungen().get("verwaltung_kennung") != zv.admin_kennung():
        st.error("Der Schlüssel in den Einstellungen der App ist nicht deiner. Meldungen und Anträge wären für dich nicht lesbar: "
                 "nichts aufnehmen, erst klären.")
    with st.form("vw_server"):
        ssh = st.text_input("SSH-Name des Servers (aus ~/.ssh/config)", value=srv["ssh"])
        pfad = st.text_input("Ordner forschungsdaten auf dem Server", value=srv["pfad"])
        sc = st.text_input("Lokaler Ordner mit den Seitenbildern (scans/WERK/0001.jpg)", value=srv.get("scans", ""))
        if st.form_submit_button("Speichern"):
            try:
                zv.server_setzen(ssh.strip(), pfad.strip(), sc.strip())
            except ValueError as err:
                st.error(str(err))
            else:
                gemeldet("Gespeichert.")
