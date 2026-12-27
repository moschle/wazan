# Halteteil: zurückgehaltene Klassiker in kyrillischer Schrift

Vergleichsmenge nur zum Messen. Gebaut mit `scripts/pruefung/halteteil_bauen.py` aus denselben Quellen wie
`data/goldmenge` (ParsTranslit für den kyrillischen Text, Ganjoor für das Metrum), aber nur aus Zeilen von
Dichtern, die weder in der Goldmenge noch im Lernstoff des lernenden Abgleichs (`scripts/abgleich_lernen.py`)
vorkommen. An dieser Menge werden keine Regeln abgestimmt.

| Datei | Inhalt |
|---|---|
| `halbverse.tsv` | 2.000 Halbverse aus 170 Abschnitten, je Abschnitt höchstens 14 |
| `gedichte.tsv` | 150 Pseudogedichte aus je 8 aufeinanderfolgenden Halbversen |
| `quellen.json` | Herkunft (Commits der Quellen), Zählungen, SHA-256 der Dateien |
| `stand.json` | Messergebnis vom 18.12.2026 mit den Regeln vom selben Tag |

Messen: `python scripts/pruefung/goldmenge_pruefen.py --menge data/goldmenge_halteteil`

Stand 18.12.2026, einmal gemessen nach den Regeln vom 18.12. (ѐ/ё, lange Diphthonge, Vorwissen nach Verszeilen),
die an dieser Menge nicht abgestimmt wurden (siehe aber Grenzen): richtiges Grundmaß bei 91,2 % der Halbverse (mit dem Regelstand 2.4.0
waren es 86,7 %), Skansion passt bei 93,0 %, fest gewogene Silben zu 96,8 % richtig, 150 von 150 Pseudogedichten
gebunden mit richtigem Grundmaß (vorher 149).

Seitdem nach jeder Regeländerung neu gemessen: 92,7 % (Silbentrennung, 18.12.), 98,2 % (klassische Silbengewichte, 2.5.0,
unverändert mit den Regeln vom 23.12.2026), 98,0 % (Prüfung des ganzen Gedichts, 27.12.2026). `stand.json` gibt den Stand von 2.5.0.

Grenzen:

- Nicht völlig ungesehen: Rund die Hälfte der Zeilen (937 von 2.000, nach Textvergleich) lag in der Entwicklungshälfte der
  großen Prüfmenge, an der die erste Regeländerung vom 18.12. entstand. Seit der Silbentrennung vom selben Tag sind die Gedichte
  des Halteteils dort ausgeschlossen.
- Die Menge hat nur ein Metrum. Von 15.538 zugeordneten Zeilen stammen 15.475 aus dem Garšāspnāma von Asadī Ṭūsī;
  alle stehen im mutaqārib (Maß des Šāhnāma). Andere ungesehene Dichter bietet ParsTranslit kaum.
  Die Menge prüft also Silbenwägung und Umschrift an neuem Text, nicht die Unterscheidung der Maße.
- Die Zeilen stehen in `poetry_parts.tsv` und waren damit Quelle des Vokallängen-Lexikons
  (`data/vokallaengen.json`), das seit 2.5.0 die Reihenfolge der angenommenen Maße mitbestimmt. Ohne Lexikon
  (`TPA_LEXIKON=0`) sind es 97,8 statt 98,0 %. `vokallaengen_bauen.py` lässt sie beim
  nächsten Bau aus; das eingecheckte Lexikon ist noch nicht neu gebaut.
- Kein Nullmodell: Prosa steht in `data/goldmenge/prosa.tsv`.
