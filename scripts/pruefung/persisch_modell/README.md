# Persisches Maßmodell für die Gegenprüfung

Ein unabhängiges Urteil über das Maß eines Gedichts, gewonnen aus seiner **persischen** Fassung. wazan liest nur
die tadschikische. Gebraucht wird es von `scripts/pruefung/persisch_gegenpruefung.py`.

- **Modell:** `HooshvareLab/gpt2-fa` (Apache-2.0), feingetunt als Klassifikator für einen Halbvers mit 10 Klassen, nämlich den
  zehn häufigsten Maßen bei Ganjoor. Das Verfahren folgt Persian-Poetry-Rhythm-Detection (kasraSMD, Universität Isfahan, MIT).
  Dessen Gewichte waren nicht frei zu laden. Deshalb ist das Modell mit `feintunen.py` aus den veröffentlichten Daten
  (`VersesRhythm_DataFrame.csv`, 100.000 Verse von 13 Dichtern, Labels aus Ganjoor) neu trainiert.
- **Training:** `python feintunen.py 3`, dauert etwa 40 Minuten auf einem Mac mit MPS. Arbeitsordner ist `WAZAN_PERSISCH_ORDNER` (ohne Angabe `~/wazan_persisch`):
  die CSV gehört nach `dl/`, das Modell entsteht in `modell/`. Der Testteil ist nach Gedichten getrennt. Ergebnis: 83,3 % richtige Halbverse auf 21.952 ungesehenen
  klassischen Halbversen.
- **Urteil je Gedicht:** Das Modell liest jeden wortgleichen Vers der persischen Fassung. Das Gedicht bekommt die Klasse, in
  die die meisten Halbverse mit Sicherheit ≥ 0,5 fallen. `modell_anteil` gibt den Anteil der Verse in dieser Klasse an.
- **Wortgleich** heißt: Die kyrillische und die persische Fassung stimmen Wort für Wort überein; erkannt wird das durch einen
  Abgleich der Schreibung mit Toleranz für Lesefehler der Texterkennung. Nur solche Verse gehen ein.
- **Grenzen:** Das Modell kennt nur 10 Maße. Es hat keine Klasse für freien Vers und keine für andere Maße, und es skandiert
  nicht, sondern erkennt Muster im Text. Die Gegenprüfung taugt deshalb nur für die Benennung des Maßes gebundener Gedichte
  in diesen 10 Maßen, nicht für frei gegen gebunden.

Gewichte (475 MB), Trainingsdaten, persische Texte und Seitenbilder liegen nicht im Repository. Die Modellurteile stehen
ohne Text in `data/validierung/persisch_gegenpruefung.json`.
