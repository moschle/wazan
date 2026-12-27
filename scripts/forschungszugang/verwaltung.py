#!/usr/bin/env python3
"""Research access, the lead's side. Run from the repository folder.

  verwaltung.py kennung                          the lead's own key (for the encrypted records)
  verwaltung.py antraege                         applications sent from the app (after "eingang")
  verwaltung.py aufnehmen NR|ANTRAG.json --umfang voll|gemeinfrei|auszug \
                --vermerk "how the affiliation was checked" [--bis 2027-12-31] [--gedichte P0001,P0002] \
                [--unterschrift FORMULAR.pdf]   (only for an application from a file without e-signature)
  verwaltung.py ablehnen NR|ANTRAG.json --grund "…"
  verwaltung.py widerrufen FINGERABDRUCK
  verwaltung.py liste                            members, scope, until when
  verwaltung.py fristen [--loeschen]             what is due for deletion; deletes with a log entry
  verwaltung.py protokoll
  verwaltung.py ablage KORPUS.json SCANS AUSGABE  encrypted store: texte/, seiten/, forschungsdaten.json
  verwaltung.py sperren seiten/WERK[/0012]|texte/P0001 --grund "…"   rights holder's request: at once
  verwaltung.py eingang ORDNER                   read reports and submitted scans fetched from the inbox
  verwaltung.py meldungen [--alle]               open reports
  verwaltung.py entscheiden NR geprüft|verworfen [--notiz "…"] [--korpus tajik_corpus/corpus/corpus.json]

Records lie encrypted in ~/wazan-zugang (WAZAN_ZUGANG_BELEGE). Upload AUSGABE to the server named in
data/forschungszugang/einstellungen.json: verwaltung.py hochladen AUSGABE
(ssh and tar; the inbox, eingang.php and .htaccess on the server stay; server/ holds both files).
After a block, rebuild the store and upload at once, or remove the file on the server by hand.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from wazan import zugangsverwaltung as zv  # noqa: E402


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = a.add_subparsers(dest="befehl", required=True)
    s.add_parser("kennung")
    s.add_parser("antraege")
    x = s.add_parser("aufnehmen")
    x.add_argument("antrag")
    x.add_argument("--unterschrift", type=Path)
    x.add_argument("--umfang", required=True, choices=["voll", "gemeinfrei", "auszug"])
    x.add_argument("--vermerk", required=True)
    x.add_argument("--bis")
    x.add_argument("--gedichte", default="")
    x = s.add_parser("ablehnen")
    x.add_argument("antrag")
    x.add_argument("--grund", required=True)
    x = s.add_parser("widerrufen")
    x.add_argument("fingerabdruck")
    s.add_parser("liste")
    x = s.add_parser("fristen")
    x.add_argument("--loeschen", action="store_true")
    s.add_parser("protokoll")
    x = s.add_parser("ablage")
    x.add_argument("korpus", type=Path)
    x.add_argument("scans", type=Path)
    x.add_argument("ausgabe", type=Path)
    x = s.add_parser("hochladen")
    x.add_argument("ausgabe", type=Path)
    x = s.add_parser("sperren")
    x.add_argument("pfad")
    x.add_argument("--grund", required=True)
    x = s.add_parser("eingang")
    x.add_argument("ordner", type=Path)
    x = s.add_parser("meldungen")
    x.add_argument("--alle", action="store_true")
    x = s.add_parser("entscheiden")
    x.add_argument("nr", type=int)
    x.add_argument("status", choices=["geprüft", "verworfen"])
    x.add_argument("--notiz", default="")
    x.add_argument("--korpus", type=Path)
    o = a.parse_args(argv)

    if o.befehl == "kennung":
        print(zv.admin_kennung())
    elif o.befehl == "antraege":
        for e in zv.antraege():
            a = e["antrag"]
            u = a.get("unterschrift") or {}
            print(f"#{e['nr']} {e['eingang']} {a['name']}, {a['institution']} ({a.get('land') or '—'}), "
                  f"bis {a['bis']}, Nachweis: {a['nachweis']}, unterschrieben: {u.get('name', '—')} {u.get('zeitpunkt', '')}")
            print(f"    Vorhaben: {a['vorhaben']}  Bezug: {a['bezug']}")
    elif o.befehl == "aufnehmen":
        m = zv.aufnehmen(o.antrag, o.umfang, o.vermerk, o.unterschrift, bis=o.bis,
                         gedichte=[g for g in o.gedichte.split(",") if g])
        print(f"aufgenommen: {m['name']} ({m['fingerabdruck']}), {m['umfang']}, bis {m['bis']}")
        print("Den Nachweis der Zugehörigkeit jetzt löschen; gespeichert ist nur der Prüfvermerk.")
    elif o.befehl == "ablehnen":
        zv.ablehnen(o.antrag, o.grund)
    elif o.befehl == "widerrufen":
        zv.widerrufen(o.fingerabdruck)
        print("widerrufen; beim nächsten Paketbau fällt die Kennung heraus.")
    elif o.befehl == "liste":
        for m in zv.mitglieder():
            print(f"{m['fingerabdruck']}  {m['name']}  {m['institution']}  {m['land']}  {m['umfang']}  "
                  f"seit {m['seit']}  bis {zv.ende(m)}" + ("  WIDERRUFEN" if m.get("widerrufen") else ""))
    elif o.befehl == "fristen":
        f = zv.faellige_loeschen() if o.loeschen else zv.fristen()
        for e in f:
            print(f"{e['art']}  {e['fingerabdruck']}  fällig seit {e['frist']}" + ("  gelöscht" if o.loeschen else ""))
        if not f:
            print("nichts fällig")
    elif o.befehl == "protokoll":
        print(json.dumps(zv.protokoll(), ensure_ascii=False, indent=1))
    elif o.befehl == "ablage":
        i = zv.ablage_bauen(o.korpus, o.scans, o.ausgabe)
        print(f"{i['texte']} Texte, {i['seiten']} Seiten für {len(i['mitglieder'])} Mitglieder, gesperrt: {len(i['gesperrt'])}")
    elif o.befehl == "hochladen":
        zv.ablage_hochladen(o.ausgabe)
        print("hochgeladen")
    elif o.befehl == "sperren":
        try:
            zv.sperren(o.pfad, o.grund)
        except ValueError as err:
            sys.exit(str(err))
        print("gesperrt; jetzt Ablage neu bauen und hochladen (oder die Datei auf dem Server löschen).")
    elif o.befehl == "eingang":
        for m in zv.eingang_einlesen(o.ordner):
            print(f"#{m['nr']}  {m['art']}  {m.get('poem_id') or m.get('werk_id')}  {m.get('notiz', '')[:60]}")
    elif o.befehl == "meldungen":
        for m in zv.meldungen(None if o.alle else "offen"):
            ort = f"Z. {m['zeile']}" + (f", W. {m['wort']}" if m.get("wort") else "") if m.get("zeile") else ""
            print(f"#{m['nr']}  {m['datum']}  {m['art']}  {m.get('poem_id') or m.get('werk_id')}  {ort}  "
                  f"{m['status']}  {m.get('notiz', '')[:70]}")
    elif o.befehl == "entscheiden":
        m = zv.entscheiden(o.nr, o.status, o.notiz, o.korpus)
        print(f"#{m['nr']} {m['status']}")


if __name__ == "__main__":
    main()
