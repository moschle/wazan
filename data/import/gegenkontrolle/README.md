# Gegenkontrolle

`warteschlange.tsv` nennt Stellen, die noch am Seitenbild nachzusehen sind. Kein Eintrag enthält Verstext. Spalten: Werk (Quellordner), PDF-Seite, Zeile im Gedicht (ab 1, mit Leerzeilen), Gedicht, Grund, Status (`offen`, `erledigt`, `kein Befund`).

Die Einträge sind Verdachtsfälle, keine gefundenen Fehler. Die Reihenfolge ist die der Dringlichkeit: zuerst von Hand notierte Fälle, dann Zeilen der Texterkennung ohne Gegenstück, zuletzt Seiten, auf denen das Seitenbild mehr Schriftreihen zeigt als die Texterkennung Zeilen hat. Im letzten Teil ist viel Fehlalarm zu erwarten (Zierleisten, Stempel, durchscheinende Rückseiten).

Schon vermerkte unsichere Stellen stehen nicht hier, sondern in `../unsicherheiten.tsv`.
