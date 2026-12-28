# Import-Kette: gedruckte Bände ins Korpus

Mit diesen Skripten sind die Bände aus PDF-Scans ins Korpus gekommen: Farzona (data/ocr_farzona) sowie
Muʾmin Qanoat und Gulnoz aus der Nationalbibliothek Duschanbe (data/dushanbe_neu_2026-12-17).
Die PDFs, die erkannten Seiten und die Gedichttexte liegen nicht im Repository. Versioniert sind die Skripte
und die von Hand erarbeiteten Eingaben in `data/import/<basis>/`, damit jede Trennung nachvollziehbar ist.

## Umgebung

- `WAZAN_OCR_BASIS`: Arbeitsordner einer Sammlung, relativ zum Repository oder absolut.
  Ohne Angabe gilt `data/ocr_farzona`.
- `WAZAN_PDF_QUELLE`: Ordner mit den PDFs. Nur die Texterkennung braucht ihn.
- Werkzeuge: `tesseract` mit dem Sprachmodell `tgk`, dazu `pdftoppm`, `pdfinfo` und `pdftotext` (poppler) sowie Pillow.

## Ablauf

| Schritt | Skript | Ergebnis in der Basis |
|---|---|---|
| 1. Texterkennung | `ocr_baende.py`. Für Bände mit Zierrahmen `ocr_rahmen.py PDF ORDNER` oder `ocr_zuschnitt.py`, für Doppelseiten `ocr_doppelseite.py`, für Scans mit grauem Hintergrund `ocr_schwelle.py ORDNER [VON BIS]`. Bei digital gesetzten PDFs ersetzt `textschicht.py ORDNER` die Erkennung; `--tj8` für Bände in alter 8-Bit-Schrift (њ ќ љ ї ѓ ў stehen für ҳ қ ҷ ӣ ғ ӯ, vorher am Bild prüfen), `--doppelseite` für zwei Buchseiten je PDF-Seite. | `<ordner>/ocr/pNNNN.txt` und `.tsv` |
| 2. Inhaltsverzeichnis | `inhaltsverzeichnis.py`. Einen Rohentwurf für die Handabschrift liefert `inhaltsverzeichnis_ocr.py`. | `toc/<ordner>.json` |
| 3. Trennen in Gedichte | `trennen.py [ORDNER ...]` | `gedichte/<ordner>.jsonl` |
| 4. Prüftabelle | `pruefliste.py ORDNER`: Abgleich mit dem Seitenbild; Korrekturen gehen in `korrekturen.json` | `pruefung/<ordner>.md` |
| 5. Nachdrucke | `nachdrucke.py`: dasselbe Gedicht in mehreren Bänden desselben Autors (Vergleich der ersten Verse). Überarbeitete Fassungen, die dieser Vergleich nicht findet, stehen von Hand am Bild bestätigt in `fassungen.json` (Nachdruck → Erstdruck). | `dubletten.json` |
| 6. Datierung (nur Farzona-Sammelausgabe) | `datierung.py` | `datierung.json` |
| 7. Import | `band_importieren.py ORDNER`. Den Farzona-Altbestand importiert `importieren.py`. | `tajik_corpus/corpus/corpus.json` (nicht im Repo) |
| 8. Nachdrucke nachziehen | `nachdrucke_nachziehen.py [--ausfuehren]`: wurde ein früherer Band nach einem späteren importiert, stehen dessen Nachdrucke im späteren Band doppelt im Korpus; das Skript macht sie zu Belegen beim Erstdruck. Nach jedem Import laufen lassen, es muss „0 Nachdrucke“ melden. | `corpus.json` |
| 8a. Neue Trennung nachziehen | `trennung_nachziehen.py ORDNER... --alt DIR [--ausfuehren]`: waren beim Import Gedichte zusammengelaufen und sind sie nach neuen Korrekturen getrennt (trennen.py, nachdrucke.py neu), behält der erste Teil die Gedicht-ID, weitere Erstdrucke werden neue Gedichte, Nachdrucke Belege. `--alt`: gedichte/<ordner>.jsonl und dubletten.json von vorher. | `tajik_corpus/corpus/corpus.json` |
| 9. Fehlende Scanseiten | Fehlt eine Seite schon im Scan, kann der Text aus einer anderen Ausgabe nachgetragen werden: `hand/<ordner>.json` → `"ergaenzt"` (Lücke, Quelle, Art `gedicht` oder `fortsetzung`), der Verstext lokal in `hand_text/<ordner>.json` → `"ergaenzt_text"`. `trennen.py` fügt ihn ein; `luecken_nachtragen.py ORDNER [--ausfuehren]` trägt ihn in ein schon importiertes Korpus nach (Nachdruck eines vorhandenen Gedichts → Beleg). Das Korpusfeld `ergaenzt` hält Lücke und Quelle fest. | `corpus.json` |
| 10. Typografie | `Corpus.add_poem` berichtigt beim Import nachweisliche Erkennungsfehler (ь nach Vokal → ъ, `--` → —, lateinische Doppelgänger) und vermerkt sie im Feld `typografie`; die Prüfsumme bleibt die des erfassten Textes. Für ein schon importiertes Korpus: `typografie_berichtigen.py [--ausfuehren]` (sichert vorher). Zeichen alter Kodierungen (њ ќ љ ї ѓ) nur nach Durchsicht am Seitenbild: `altkodierung_berichtigen.py [--ausfuehren]` übernimmt die lokalen Entscheidungen. Regeln: `data/typografie_regeln.md`. | `corpus.json` |

| 11. Anthologie Намуна (nicht mehr im Korpus, siehe `data/import/ausgeschlossen.md`) | `namuna.py`: trennt Ajnis Anthologie über den Satzspiegel in Prosa und Verse, ordnet jedem Gedicht seinen Verfasser zu (`namuna_verfasser.tsv`) und nimmt nur Dichter auf, deren Tod vor 1976 belegt ist. Ersetzt für diesen Band `trennen.py`. | `gedichte/<ordner>.jsonl` |
| 12. Gemeinfreie Volltexte | `gemeinfrei_export.py`: schreibt die gemeinfreien Gedichte des geprüften Korpus (Feld `rechte`) nach `data/gemeinfrei/`. `band_importieren.py` übernimmt Verfasser je Gedicht und das Feld `rechte` ins Korpus. | `data/gemeinfrei/<ordner>.jsonl` |
| 13. Sammelbände | Ein Band mit Gedichten mehrerer Dichter ist EIN Werk: `werke.json` nennt den Herausgeber einer Anthologie (`anthologie`) oder das Werk, zu dem ein Anhang gehört (`gleiches_werk_wie`); `werke.py` wendet das in `band_importieren.py` an, jedes Gedicht behält seinen Verfasser (an vorhandene Dichter über Namensvarianten angeschlossen). `sammelbaende_ordnen.py ORDNER… [--ausfuehren]` ordnet ein schon importiertes Korpus nachträglich so. | `corpus.json` |
| 14. Nachkorrektur niedrig aufgelöster Scans | `nachkorrektur.py ORDNER… --lexikon ORDNER… [--ausfuehren]`: stellt in der Texterkennung verlorene Sonderzeichen (қ ӯ ҳ ғ ҷ) wieder her, wenn nur die Form mit Sonderzeichen in digital gesetzten Vergleichsbänden belegt ist; jede Änderung steht beim Gedicht (`nachkorrektur`). `texte_erneuern.py ORDNER… [--ausfuehren]` übernimmt berichtigte Texte in ein schon importiertes Korpus (gleiche Nummern, Analyse neu). | `gedichte/<ordner>.jsonl`, `corpus.json` |
| 15. Band zurückstellen | `zurueckgestellt.json` nennt Bände, die vorerst nicht ins Korpus und nicht nach `data/gemeinfrei/` gehen (etwa bei zu schlechter Scanqualität); `band_entfernen.py ORDNER… [--ausfuehren]` nimmt einen schon importierten Band wieder heraus. | `corpus.json` |

Optional vor Schritt 2 und 3: `ki_vorarbeit.py ORDNER` lässt ein lokales Bildmodell jede Seite ordnen (Seitenart, Gedichtanfänge, Inhaltsverzeichnis) und schreibt nach Skriptprüfung `pruefung/<ordner>_ki.md`. Das Modell nennt nur Zeilennummern, nie Wortlaut; siehe [`scripts/ki/README.md`](../ki/README.md).

Schritt 3 bis 5 lassen sich beliebig oft wiederholen. Nach jeder Korrektur erneut trennen und prüfen.

## Sicherungen des Korpus

Vor jedem Schritt, der `corpus.json` ändert, das Korpus sichern. Nicht mit `cp`, eine Kopie kostet mehrere hundert MB:

```
PYTHONPATH=src python -m wazan.sicherung anlegen ANLASS      # corpus_vor_ANLASS_<datum>.json.zst, geprüft
PYTHONPATH=src python -m wazan.sicherung liste
PYTHONPATH=src python -m wazan.sicherung zurueck NAME        # nur prüfen; mit --ausfuehren zurückspielen
```

In Skripten: `from wazan.sicherung import sichern, lesen`, dann `sichern(c.path, "anlass")` und `lesen(pfad)`.
Beim Zurückspielen wird der jetzige Stand zuerst selbst gesichert. Ein Name mit `.json` findet auch die
komprimierte Datei. Gepackt wird mit Zstandard (Python ab 3.14), sonst mit gzip.

## Von Hand erarbeitete Eingaben (`data/import/<basis>/`)

Diese Dateien gehen vor gleichnamigen Dateien in der Basis.

- `baende.csv`: eine Zeile je Band mit folgenden Spalten:
  - `ordner`, `seiten`, `autor`, `autor_varianten` (mit `|` getrennt), `titel`, `jahr`, `ort`, `verlag`, `auflage`
  - `sammelband`, `ghasel`, `zentrierte_titel`: jeweils 1/0
  - `uebersetzung_ab`: PDF-Seite, ab der Übersetzungen stehen; leer, wenn es keine gibt
  - `titel_aus_toc`, `datum_nach_gedicht`, `trennung_nach_toc_seiten`: jeweils 1/0
  - `trennung_nach_toc_seiten` = `anker`: jedes Gedicht steht im Verzeichnis; ein Stück ohne Anker setzt das vorige Gedicht fort (außer in `block`-Reihen und Übersetzungen).
  - Für Farzona genügen `datei`, `ordner` und `seiten`; Impressum und Bandliste stehen dort in `importieren.py`.
- `korrekturen.json`: `{ordner: [{"s": PDF-Seite, "a": Aktion, "zeile": n, "zeichen": m, ...}]}`.
  - Versioniert wird nur die Stelle, kein Verstext: `zeile` zählt die Zeilen der OCR-Seite `pNNNN.txt` ab 1, `zeichen` ist die Länge des Zeilenanfangs. `basis.korrekturen()` setzt daraus den Zeilenanfang `z` ein. Einträge mit `text` haben ihren Wortlaut nur lokal in `<basis>/korrekturen_text.json`. Neue Einträge dürfen beim Arbeiten `z` tragen; vor dem Einchecken stellt `korrekturen_stellen.py` sie auf Stellen um.
  - Aktionen: `seite_weg`, `neu` (mit `titel`), `weiter`, `weg`, `ab_weg`, `vers`, `block`, `je`, `gedicht_weg`, `stueck_weg` (nach `je`: ein Stück einer Reihe entfällt, z. B. Bildrauschen), `seitenweise`, `neu_seite`.
  - Eine Korrektur trifft die Zeile, deren erste 18 Buchstaben (normalisiert) mit `z` beginnen.
  - `je` mit `"strophen": true` teilt eine Reihe (Rubāʿiyāt) nach Leerzeilen statt nach Verszahl; eine über die Seitengrenze getrennte Strophe wird wieder zusammengefügt.
- `toc_hand/<ordner>.txt`: am Bild abgeschriebenes Inhaltsverzeichnis, eine Zeile `seite|titel`. Es ersetzt das erkannte Verzeichnis.
- `hand/<ordner>.json`: Prüfung am Seitenbild, nämlich Titel und Jahr je Anfangsseite, systematische Zeichenverwechslungen (`zeichen`) und gestrichene Zeilen.
  - Zeilenkorrekturen mit neuem Verstext liegen nur lokal in `<basis>/hand_text/<ordner>.json`.
  - Das Feld `i` stellt die ursprüngliche Reihenfolge beider Teile wieder her.
  - Ein `neu` mit Zeilenumbrüchen ersetzt eine Zeile durch mehrere (Abschrift einer unlesbaren Seite); eine leere Zeile darin ist eine Strophengrenze.
  - `"zeilen_vor_bloecken": true` wendet die Zeilenkorrekturen vor `block`/`je` an, damit eine Strophenteilung schon die berichtigten Zeilen sieht.

Die Zeilenanfänge in den Korrekturen (höchstens 33 Zeichen) und die Titel im Inhaltsverzeichnis entsprechen den
Anfangszeilen, die ohnehin in `tajik_corpus/exports/features_public.json` stehen. Ganze Gedichttexte enthält das
Repository nicht.
| 12. Zufallsvergleich | `zufall_ziehen.py [KORPUSDATEI [ZIEL]]`: zieht aus dem Katalog der Rubrik Назм auf kitobkhon.net mit festem Seed (20261219) je Jahrzehnt bis zu fünf Gedichtbände, höchstens einen je Dichter:in, nur Dichter:innen, die noch nicht im Korpus stehen; ausgeschlossen sind Klassiker, Kinderbücher, Übersetzungen, Sammelbände, Lehr- und Fachbücher und Dichter:innen außerhalb der tadschikischen Literatur. Ersatzkandidaten rücken nach, wenn ein gezogener Band erst am Text als ungeeignet erkannt wird (Grund in der Ziehliste). `seiten_weg.py` markiert Inhaltsverzeichnisse sowie Vor- und Nachspann in Prosa als `seite_weg` (Prosa mitten im Band bleibt, sie kann Prosagedicht sein). `werke.json` → `"gruppe": "zufallsvergleich"` kennzeichnet die Werke, damit Statistiken sie getrennt ausweisen. Erweiterung auf zehn Bände je Jahrzehnt (`ZIEL` 10): dieselbe Reihenfolge wird hinter der gesichteten Ziehung fortgesetzt, die bisherigen Bände bleiben (`ziehung_10.tsv`). `textschicht.py --cp1252` setzt eine Textschicht zurück, deren kyrillische Bytes westeuropäisch gelesen wurden. | `data/vergleichsgruppe_zufall_2026-12-18/ziehung.tsv`, `ziehung_10.tsv` |
| 13. Nachprüfung | Alle Importe vom 17. und 18.12.2026 wurden nach dem Einlesen auf Titelblätter, Druckvermerke, Vorworte, Register, Anmerkungen und Fußnoten durchgesehen, die als Gedicht ins Korpus gekommen waren. `stuecke_bereinigen.py LISTE [--ausfuehren]` nimmt die am Text bestätigten Stücke heraus und trennt Fußnoten vom Gedichtende ab. `bereinigen.py` erkennt Fußnoten und Titelblattreste jetzt schon vor dem Einlesen. Ein gezogener Band („Сипоҳи сухан“) enthielt statt der Gedichte eine Monographie: Nach dem Laden immer das Impressum der PDF mit dem Katalogtitel vergleichen. | `data/import/nachpruefung_2026-12-18.json` |
| 14. Gattung und Verzeichnis (Pflicht vor jedem Import) | `data/import/gattung.json` nennt je Band die Gattung mit dem Wortlaut des Impressums und die Teile, die keine Gedichte sind; fehlt der Eintrag oder der Abgleich mit dem Inhaltsverzeichnis, bricht `band_importieren.py` ab. `verzeichnis_abgleich.py --vor-import ORDNER…` vergleicht die getrennten Stücke mit dem gedruckten Verzeichnis, ohne Ordner läuft er über das ganze Korpus. Bände ohne Verzeichnis tragen `"kein_verzeichnis": true` und werden vollständig gelesen. | `data/import/verzeichnis/<ordner>.tsv`, `uebersicht.tsv` |
| 15. Grenzen neu setzen | `stuecke_neu_ordnen.py LISTE [--ausfuehren]` führt Stücke zusammen oder teilt sie nach einer Liste mit Zeilennummern. | `vollpruefung_grenzen*.json` |
| 16. Feinschnitt (nach jedem Import) | `stuecke_bereinigen.py LISTE` nimmt Datums-, Orts- und Widmungszeilen sowie wiederholte Titel aus dem Verstext (Feld `beitext`) und setzt einen ersten Vers zurück, der nur im Titel stand. Ohne diesen Schritt zählen solche Zeilen als Verse, und gebundene Gedichte erscheinen als frei. | `feinschnitt_*.json` |
| 17. Halbe Nachdrucke (nach jedem Import) | `teilbelege.py --liste DATEI`, dann `teilbelege.py DATEI --ausfuehren`: findet Nachdrucke, die der Vergleich der ersten Verse nicht erkennt, auch am Seitenwechsel abgetrennte Hälften, und macht sie zu Belegen. | `teilbelege*.json` |
| 18. Vermerke je Band | `band_vermerke.py [--ausfuehren]` schreibt Gattung, Fremdteile, Verzeichnisabgleich und Prüfart je Band in die Dokumentation und ins Werk (Feld `band`, sichtbar in der App). | `data/import/BAENDE.md` |
| 19. Wortlaut berichtigen und ergänzen | `korrekturen_eintragen.py PLAN.json [--ausfuehren]` trägt geprüfte Korrekturen, fehlende Zeilen und fehlende Gedichte aus einer lokalen Plandatei in `tajik_corpus/corpus/` ein; unsichere Stellen kommen in das Feld `unsicherheiten` des Gedichts. `unsicherheiten_liste.py` schreibt daraus die Listen je Band. Was noch am Seitenbild nachzusehen ist, steht in der Warteschlange. | `textkorrekturen_*.tsv`, `unsicherheiten.tsv`, `besserer_scan_gesucht.tsv`, `gegenkontrolle/warteschlange.tsv` |
| 20. Gegenkontrolle mit der lokalen KI (optional) | `gegenkontrolle.py messen` misst das Modell an 200 am Bild gelesenen Zeilen (lokaler Prüfsatz); `gegenkontrolle.py lauf` legt ihm danach verdächtige Wörter als Zeilenbild mit zwei Lesarten vor. Das Korpus ändert es nie, es sammelt Vorschläge zur Gegenlese. Prompt und Aufruf stehen in `wazan.ki`. | `gegenkontrolle/messung.tsv`, `gegenkontrolle/ergebnisse.tsv`, lokal `gegenkontrolle_vorschlaege.tsv` |
