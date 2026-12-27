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
die Angabe als falsch (178 Gedichte, 2.574 Zeilen; 90 davon Ghaselen Hilālīs, 70 aus Sanāʾīs Dīvān).

Dieses Aussondern beruht auf wazans eigenen Silbengewichten und ist darum nicht unabhängig von wazan. Zur Kontrolle
hat ein Sprachmodell (Claude), kein Mensch, 38 der 178 Gedichte ohne wazans Ergebnis an ihren Anfangszeilen gegen die Angabe gelesen: die 18
außerhalb der beiden Abteilungen ganz (15 falsche Angaben, zwei Gedichte Iqbāls, deren Halbverse im Druck geteilt
sind, ein Abschnitt des Jāvīdnāma mit wechselndem Maß) und 20 zufällig gezogene aus den beiden Abteilungen (19 falsche
Angaben, meist schon an Silbenzahl oder Versanfang zu sehen, ein unklarer Fall: Sanāʾī, Qasida 172). Beide Zahlen
stehen deshalb unten nebeneinander; die ohne Aussondern ist die untere Grenze.

Die Liste ist mit den Regeln von 2.5.7 geschrieben und wird nicht erneuert, damit die Menge dieselbe bleibt.

## Stand 27.12.2026

Einmal gemessen, mit den Regeln von 2.5.7:

| | Halbverse im richtigen Grundmaß | Pseudogedichte gebunden mit richtigem Grundmaß |
|---|---|---|
| alle zugeordneten Gedichte (untere Grenze, enthält falsche Angaben von Ganjoor) | 88,4 % von 2.987 | 90,3 % von 289 |
| ohne die 178 Gedichte der Liste (diese Dateien) | 94,5 % von 2.915 | 96,1 % von 282 |

In den Dateien passt die Skansion bei 96,6 % der Halbverse, fest gewogene Silben sind zu 98,8 % richtig; ohne die
Prüfung des ganzen Gedichts (`TPA_GEDICHTPASSUNG=-9`) sind 96,5 % der Pseudogedichte richtig.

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
