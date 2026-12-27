# Druckmenge: ungesehene Dichter aus kyrillischen Drucken

Vergleichsmenge nur zum Messen. Gebaut mit `scripts/pruefung/druckmenge_bauen.py`: Halbverse aus der Textschicht
gedruckter tadschikischer Ausgaben (Reihe „Ахтарони адаб“, Душанбе: Адиб, und Iqbals „Куллиёт“, Паёми ошно 2008;
PDF bei kitobkhon.net, Adressen und SHA-256 in `quellen.json`), das Metrum je Gedicht aus dem offenen
[Ganjoor-Export](https://github.com/ganjoor/ganjoor-data). An dieser Menge werden keine Regeln abgestimmt.

Anders als `data/goldmenge` und `data/goldmenge_halteteil` kommt der kyrillische Text nicht aus ParsTranslit.
Enthalten sind nur Dichter, die im Lernstoff fehlen: Anvarī, ʿAsjadī, ʿAṭṭār, Daqīqī, Farrukhī, Hilālī, Iqbāl,
Kalīm, Khāqānī, Amīr Khusrav, Manūčihrī, ʿUbayd Zākānī, ʿUnṣurī, Adīb Ṣābir, Ṣāʾib, Sanāʾī. Ausgeschlossen sind alle
Dichter mit mindestens 100 Zeilen in ParsTranslit (Quelle der Goldmenge, des lernenden Abgleichs und des
Vokallängen-Lexikons) und jedes einzelne Ganjoor-Gedicht, von dem dort eine Zeile steht.

| Datei | Inhalt |
|---|---|
| `halbverse.tsv` | 2.915 Halbverse von 16 Dichtern in 28 Maßen, je Maß höchstens 150, je Dichter und Maß höchstens 40, je Gedicht höchstens 3 |
| `gedichte.tsv` | 282 Pseudogedichte aus je 8 Halbversen, die im Band und im Ganjoor-Gedicht aufeinander folgen, je Maß höchstens 12 |
| `etikett_zweifel.tsv` | 178 Ganjoor-Gedichte, deren Maßangabe nicht zum Text gehört (siehe unten); sie sind ausgelassen |
| `quellen.json` | Bände, Commits der Quellen, Zählungen, SHA-256 der Dateien |
| `stand.json` | Messergebnis vom 27.12.2026 mit den Regeln von 2.5.7 |

Messen: `python scripts/pruefung/goldmenge_pruefen.py --menge data/goldmenge_drucke`

## Zuordnung ohne persische Schreibung

Die Bände sind einschriftig. Beide Schriften werden deshalb auf ein Konsonantengerüst gebracht: Vokale, в/й und و/ی,
ҳ und ه/ح, ʿAyn und Hamza fallen weg, arabische Buchstaben, die das Tadschikische gleich schreibt (س ص ث, ز ذ ض ظ, ت ط),
fallen zusammen, Doppelkonsonanten werden einfach. Eine Zeile gilt als gefunden, wenn ihr Gerüst (mindestens 9
Konsonanten) in genau einem Ganjoor-Gedicht steht, oder wenn die Nachbarzeile im Band den Nachbarvers desselben
Gedichts trifft. So sind 90.268 Zeilen der zwölf Bände zugeordnet, 80.100 davon verwendbar.

## Falsche Maßangaben bei Ganjoor

Ganjoors Maßangaben sind nicht bei allen Dichtern gleich verlässlich. In den Ghaselen Hilālīs und im Dīvān Sanāʾīs
trägt etwa jedes fünfte Gedicht das Maß eines anderen (Hilālī, Ghasel 357: »Дил нест ин, ки дар тани афсурдаи ман
аст« steht im muḍāriʿ, angegeben ist ramal). `scripts/pruefung/druckmenge_etiketten.py` zählt je Gedicht mit
mindestens 6 Zeilen, wie viele Zeilen nach ihren Silbengewichten auf das angegebene Muster oder eine seiner üblichen
Varianten passen; welches Maß wazan wählt, spielt dabei keine Rolle. Die Verteilung hat zwei Haufen: Bei 3.594 von
4.044 Gedichten passen mindestens 90 % der Zeilen, bei 160 weniger als 10 %, dazwischen liegt wenig. Unter 25 % gilt
die Angabe als falsch (178 Gedichte, 2.574 Zeilen; 90 davon Ghaselen Hilālīs, 70 aus Sanāʾīs Dīvān). Die 18 übrigen
wurden einzeln am Text gelesen: 15 falsche Angaben, zwei Gedichte Iqbāls, deren Halbverse im Druck geteilt sind,
und ein Abschnitt des Jāvīdnāma mit wechselndem Maß.

Die Liste ist mit den Regeln von 2.5.7 geschrieben und wird nicht erneuert, damit die Menge dieselbe bleibt.

## Stand 27.12.2026

Einmal gemessen, mit den Regeln von 2.5.7: richtiges Grundmaß bei 94,5 % der Halbverse, Skansion passt bei 96,6 %,
fest gewogene Silben zu 98,8 % richtig, 96,1 % der 282 Pseudogedichte gebunden mit richtigem Grundmaß (96,5 % ohne
die Prüfung des ganzen Gedichts, `TPA_GEDICHTPASSUNG=-9`). Ohne das Aussondern der falschen Angaben wären es 88,4 %
der Halbverse und 90,3 % der Pseudogedichte.

Je Dichter liegen die Werte zwischen 85,4 % (Manūčihrī) und 98,8 % (ʿUbayd, ʿUnṣurī). Schwach sind die Qasiden des
11. Jahrhunderts (Farrukhī 88,6 %, Manūčihrī 85,4 %): Dort zählt -н nach langem Vokal noch als eigene Kürze
(»фарвардин«), was wazan nicht vorsieht. An 8.000 weiteren Zeilen derselben Bände in ihrer natürlichen Häufigkeit
der Maße sind es 96,2 %.

## Grenzen

- Die falschen Maßangaben sind mit wazans Silbengewichten ausgesondert. Ein Gedicht, das wazan fast durchweg falsch
  wägt, fiele damit ebenfalls heraus; bei 160 von 178 Gedichten in zwei Abteilungen zweier Dichter und nach der
  Lektüre der übrigen 18 ist das nicht der Fall. Unter den 11 falsch erkannten Pseudogedichten sind drei weitere
  falsche Angaben, die die Schwelle nicht erfasst (kürzere Gedichte): Die Menge enthält also noch solche Fälle.
- 0,5 % der Halbverse stehen in einem Maß, das im Verzeichnis fehlt (vor allem mafʿūlu fāʿilātu mafāʿīlu fāʿilātun
  bei Anvarī); sie zählen als falsch.
- Die Wörter dieser Dichter stehen großenteils im Vokallängen-Lexikon, weil es aus der klassischen Dichtersprache
  stammt; die Zeilen selbst nicht.
- Die kyrillische Umschrift stammt von den Herausgebern der Bände. Aufgenommen sind einzelne Halbverse und Achtzeiler
  gemeinfreier Dichter, keine ganzen Werke. Kein Nullmodell: Prosa steht in `data/goldmenge/prosa.tsv`.
