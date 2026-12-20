# Gegenkontrolle

`warteschlange.tsv` nennt Stellen, die noch am Seitenbild nachzusehen sind. Kein Eintrag enthält Verstext. Spalten: Werk (Quellordner), PDF-Seite, Zeile im Gedicht (ab 1, mit Leerzeilen), Gedicht, Grund, Status (`offen`, `geklärt`, `abweichend`, `Vers fehlt`), Ergebnis der zweiten Lesung.

Die Einträge sind Verdachtsfälle, keine gefundenen Fehler. Die Reihenfolge ist die der Dringlichkeit: zuerst von Hand notierte Fälle, dann Zeilen der Texterkennung ohne Gegenstück, zuletzt Seiten, auf denen das Seitenbild mehr Schriftreihen zeigt als die Texterkennung Zeilen hat. Im letzten Teil ist viel Fehlalarm zu erwarten (Zierleisten, Stempel, durchscheinende Rückseiten).

Schon vermerkte unsichere Stellen stehen nicht hier, sondern in `../unsicherheiten.tsv`.

## Zweite Texterkennung (19.12.2026)

`zweitlesung.py` hat die Seiten mit der Frage, ob eine Zeile fehlt, ein zweites Mal gelesen. Was danach offen war, wurde am Bild angesehen: 76 Seiten ganz (Claude Sonnet, stichprobenartig nachgeprüft), die übrigen als Bildstreifen. Seiten vor dem ersten und nach dem letzten Gedicht und Fremdteile wurden nach dem Seitenbereich als Beitext eingeordnet, nicht angesehen. Fehlende Verse sind ergänzt. Bei 31 Stellen blieb zunächst etwas zu klären; sie sind am Seitenbild geklärt (20.12.2026).

## Alle Seiten mit einer zweiten Texterkennung (20.12.2026)

`gegenkontrolle.py` hat 9.592 Seiten der Bände ohne brauchbare Textschicht ein zweites Mal mit Tesseract gelesen und jede Zeile im ganzen Korpus gesucht. Zu 558 Seiten blieben Zeilen ohne Gegenstück. `auffaellige_seiten.tsv` nennt sie mit Ergebnis und Prüfart:

- 224 Seiten hat Claude Sonnet am Seitenbild mit dem Korpus verglichen. Jede gemeldete Lücke und jeder Zweifel wurde vom Hauptmodell am Bild nachgesehen.
- 334 Seiten weichen nur im Wortlaut eines Nachdrucks ab. Das Gedicht steht nach einem anderen Band im Korpus. Diese Seiten hat ein Skript eingeordnet, niemand hat sie angesehen.

Neu im Korpus sind 62 Zeilen: 46 in bestehenden Gedichten, 16 in einem übersehenen Gedicht. 19 weitere Zeilen standen schon im Korpus, aber als Bruchstück oder im falschen Gedicht. Dazu kamen Lesefehler (`../textkorrekturen_2026-12-20.tsv`).

Was das Verfahren nicht sieht: 44 Werke mit Textschicht waren nicht Teil des Laufs. Fehlt eine Kehrzeile, die im selben Gedicht noch einmal vorkommt, fällt das nicht auf. Sehr kurze Zeilen (unter 12 % der Seitenbreite) wurden nicht angesehen. Die Seiten in persischer Schrift sind nur dem Sinn nach verglichen. Einzelne falsch gelesene Buchstaben findet dieser Vergleich nicht.

## Messung der lokalen KI (19.12.2026)

`messung.tsv`: Qwen3.5-9B wählt am Zeilenbild zwischen der richtigen Lesart und derselben Zeile mit einem getauschten Buchstaben. Nach 445 von 889 Vergleichen waren 27 falsch (6,1 %), die Grenze von 2 % war nicht mehr erreichbar, die Messung wurde abgebrochen. Größere Bilder und Ausschnitte nur des Wortes halfen nicht (je 150 Vergleiche: 8 und 21 falsch, die ganze Zeile 6). Für Buchstabenentscheidungen wird das Modell deshalb nicht eingesetzt.
