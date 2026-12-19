# Forschungszugang

Forschende im gemeinsamen Vorhaben wazan rufen Texte einzelner Gedichte und einzelne Seitenbilder in der App ab (Seite „Forschungszugang“). Grundlage ist § 60d UrhG (Text und Data Mining für die wissenschaftliche Forschung, abgegrenzter Kreis für gemeinsame Forschung) und eine unterschriebene Nutzungsvereinbarung (`data/forschungszugang/vereinbarung_de.md`). Die Texte erscheinen in der App als Zitate; Lesungen und Meldungen dienen der Prüfung der automatischen Analyse.

## Wie es funktioniert

- **Kennung je Installation.** Die App erzeugt ein Schlüsselpaar (age, X25519). Der geheime Teil liegt im Schlüsselbund des Betriebssystems (sonst in `~/.wazan/forschung/`, Rechte 600) und wird nie angezeigt oder gesendet. Eine kopierte App ohne diesen Schlüssel öffnet nichts.
- **Ablage.** Auf dem Server liegt jedes Gedicht (`texte/<id>.json.age`) und jede Seite (`seiten/<werk>/<seite>.jpg.age`) als eigene Datei, verschlüsselt genau für die Mitglieder, die sie sehen dürfen. Dazu `forschungsdaten.json`: Fingerabdrücke der Mitglieder mit Umfang und Enddatum (keine Namen) und gesperrte Pfade.
- **Abruf auf Klick.** Die App holt ein Gedicht oder eine Seite erst, wenn man darauf klickt. Abgerufene Seiten liegen im Zwischenspeicher und werden gelöscht, sobald der Zugang endet oder die Seite gesperrt wird.
- **Umfang je Mitglied:** `voll` (alles), `gemeinfrei` (Dichter, die vor mehr als 50 Jahren starben), `auszug` (nur die genannten Gedichte und ihre Seiten, z. B. für Prüfaufgaben).
- **Eigene Scans.** Wer einen besseren Scan hat, verlinkt ihn je Band (PDF, Ordner mit Seitenbildern oder Webadresse, mit Seitenversatz). Die App zeigt dann zuerst dessen Seiten. Komplette Scans lassen sich einreichen; sie kommen verschlüsselt im Eingang an. Wer die App nicht nutzt, schreibt an scans@moritzschlenstedt.de.
- **Meldungen.** Gedicht anzweifeln, falsches Wort (Zeile, Wort), andere Lesung, falsche Zuschreibung, besserer Scan. Die App sammelt sie und schickt sie verschlüsselt für die Projektleitung an `eingang.php`. Jede wird geprüft; bestätigte und verworfene landen im Feld `unsicherheiten` des Gedichts (Herkunft „gemeldet“ mit Fingerabdruck).

## Ablauf für die Projektleitung

```sh
python scripts/forschungszugang/verwaltung.py kennung            # einmalig: eigener Schlüssel; Ausgabe in einstellungen.json als verwaltung_kennung
# Antrag kommt per E-Mail: unterschriebenes PDF + JSON
python scripts/forschungszugang/verwaltung.py aufnehmen antrag.json antrag.pdf --umfang voll --vermerk "Personalseite Univ. Chudschand"
python scripts/forschungszugang/verwaltung.py ablage tajik_corpus/corpus/corpus.json PAKET/scans ablage/
rsync -a --delete --exclude eingang --exclude eingang.php --exclude .htaccess ablage/ netcup:/moritzschlenstedt.de/httpdocs/forschungsdaten/
# Meldungen und eingereichte Scans
scp -r netcup:/moritzschlenstedt.de/httpdocs/forschungsdaten/eingang ~/wazan-eingang && ssh netcup 'rm -rf /moritzschlenstedt.de/httpdocs/forschungsdaten/eingang/*'
python scripts/forschungszugang/verwaltung.py eingang ~/wazan-eingang
python scripts/forschungszugang/verwaltung.py meldungen
python scripts/forschungszugang/verwaltung.py entscheiden 3 geprüft --korpus tajik_corpus/corpus/corpus.json
# Rechteinhaber: sofort sperren, dann Ablage neu bauen und hochladen
python scripts/forschungszugang/verwaltung.py sperren seiten/W_… --grund "Hinweis der Erben, 20.12.2026"
python scripts/forschungszugang/verwaltung.py fristen --loeschen   # monatlich
```

Die Meldungen lassen sich auch in der App prüfen (Reiter „Projektleitung“, erscheint nur, wo der Schlüssel der Projektleitung liegt).

Einmalig auf dem Server: `server/eingang.php` nach `forschungsdaten/eingang.php`, `server/htaccess` nach `forschungsdaten/.htaccess`. Der Eingang nimmt nur age-verschlüsselte Daten an und listet nichts.

## Belege und Fristen

Alle Unterlagen liegen verschlüsselt mit dem Schlüssel der Projektleitung in `~/wazan-zugang/` (nie im Repository): Mitgliederliste, Antrag und unterschriebenes Formular je Mitglied, abgelehnte Anträge, Meldungen, Sperrliste, Protokoll. Der Nachweis der Zugehörigkeit wird nicht gespeichert, nur ein Prüfvermerk. Fristen: Antrag und Vereinbarung bis drei Jahre nach Ende des Jahres, in dem der Zugang endet; abgelehnte Anträge sechs Monate. `fristen --loeschen` löscht Fälliges und schreibt ein Protokoll ohne Inhalt.

Die Rechtslage (deutsches und tadschikisches Recht, Grenzen von § 60d) ist im Entwurf „wazan: Forschungszugang zu den Gesamtdaten“ zusammengefasst; sie ist recherchiert, nicht anwaltlich geprüft.

## Adressen

- Anträge: forschung@moritzschlenstedt.de
- Sperranfragen von Rechteinhabern: rechte@moritzschlenstedt.de
- Scans: scans@moritzschlenstedt.de
- Allgemein: wazan@moritzschlenstedt.de

Alle Adressen landen im selben Postfach. Antrag und Unterschrift werden nach Eingang verschlüsselt abgelegt (`verwaltung.py aufnehmen`), die Mail danach gelöscht.
