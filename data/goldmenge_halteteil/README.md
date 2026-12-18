# Halteteil: ungesehene Klassiker in kyrillischer Schrift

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
die an dieser Menge nicht abgestimmt wurden: richtiges Grundmaß bei 91,2 % der Halbverse (mit dem Regelstand 2.4.0
waren es 86,7 %), Skansion passt bei 93,0 %, fest gewogene Silben zu 96,8 % richtig, 150 von 150 Pseudogedichten
gebunden mit richtigem Grundmaß (vorher 149).

Grenzen:

- Die Menge hat nur ein Metrum. Von 15.538 zugeordneten Zeilen stammen 15.475 aus dem Garšāspnāma von Asadī Ṭūsī;
  alle stehen im mutaqārib (Maß des Šāhnāma). Andere ungesehene Dichter bietet ParsTranslit kaum.
  Die Menge prüft also Silbenwägung und Umschrift an neuem Text, nicht die Unterscheidung der Maße.
- Die Zeilen stehen in `poetry_parts.tsv` und waren damit Quelle des Vokallängen-Lexikons
  (`data/vokallaengen.json`), das nur mit `TPA_LEXIKON=1` mitliest. `vokallaengen_bauen.py` lässt sie beim
  nächsten Bau aus; das eingecheckte Lexikon ist noch nicht neu gebaut.
- Kein Nullmodell: Prosa steht in `data/goldmenge/prosa.tsv`.
