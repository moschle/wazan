# Typografie: Regeln für gespeicherten Text und Analyse

Beschlossen von Moritz Schlenstedt am 18.12.2026 (die ў-Regel am 17.12.2026). Umgesetzt in `src/wazan/analyzer.py` (`angleichen`) und `src/wazan/typografie.py` (`berichtigen`).

## Grundsätze

1. **Der gespeicherte Text gibt den Druck wieder.** Was im Buch steht, steht im Korpus: ў, й für ӣ, die sowjetische Schreibung mit ь, Satzzeichen und Druckfehler des Originals.
2. **Berichtigt wird nur ein nachweislicher Erkennungsfehler (OCR).** Nachweisbar heißt: am Seitenbild geprüft oder nach einer Regel, die aus der Schreibung selbst folgt (siehe unten). Jede Berichtigung steht am Gedicht im Feld `typografie` (Datum, Art, Anzahl). Die Prüfsumme `text_sha256` bleibt die des erfassten Textes; Lesungen und die Zuordnung zu Entwicklungs- und Testteil hängen an ihr und verschieben sich nicht.
3. **Die Analyse darf angleichen, wenn die Ersatzschreibung eindeutig ist.** Eindeutig heißt: Das Zeichen steht in dieser Stellung nachweislich für genau einen tadschikischen Buchstaben. Jede Angleichung ist abschaltbar (`TPA_*`), steht auf der Methodenseite und wurde mit einer Gegenprobe eingeführt.
4. **Bei Mehrdeutigkeit wird nicht angeglichen.** Was Ersatzzeichen, Erkennungsfehler oder echte Schreibung sein kann, bleibt in der Analyse unverändert und wird am Seitenbild entschieden.
5. **Die Satzgestalt gehört zum Text.** Zeilenbruch, Treppensatz, Strophen, Widmung und Motto werden nicht vereinheitlicht. Was nicht zum Gedicht gehört (Fußnoten, Kolumnentitel, Seitenzahlen), wird beim Import mit Vermerk gekennzeichnet oder gestrichen.

## Regeln

| Zeichen, Schreibung | Bestand (Vorkommen / Gedichte) | Ursache | Gespeicherter Text | Analyse | Schalter |
|---|---|---|---|---|---|
| ў für ӯ | 1.426 / 380 | Ersatzzeichen (sowjetischer Satz, Schreibmaschine, frühe Computerschrift) | bleibt | als ӯ | `TPA_OHNE_U_ANGLEICH` |
| й für ӣ am Wortende nach Konsonant (чй, ҳастй) | 150 / 136 | dasselbe Ersatzzeichen; nach Konsonant am Wortende hat das Tadschikische kein й | bleibt | als ӣ | `TPA_OHNE_I_ANGLEICH` |
| й sonst (мой, ҷой) | rund 19.500 / 6.000 | echter Buchstabe | bleibt | unverändert | – |
| Lateinische Doppelgänger im kyrillischen Wort (a e o p c x y, A E O P C X Y K M H B T) | 1 / 1 | OCR- oder Satzfehler | berichtigt | als kyrillisch | `TPA_OHNE_LATEIN_ANGLEICH` |
| ь nach Vokal im Wort (шеьр, маьно, Баьд) | 13 | OCR: ъ als ь erkannt. Weder tadschikische noch russische Schreibung setzt ь nach Vokal | berichtigt zu ъ | ь und ъ zählen gleich (Konsonant, schließt die Silbe) | – |
| ь nach Konsonant vor а, и, о, у, ӣ, ӯ, wenn das Wort mit ъ im Korpus mindestens zweimal belegt ist (барьакс, суньии) | 2 (zusammen mit der Zeile davor: 15 Stellen in 14 Gedichten) | OCR wie oben | berichtigt zu ъ | wie oben | – |
| ь vor я, ю, е, ё (гирья, ҳадья, такья) | 1.534 | sowjetische Schreibung (heute гиря, ҳадя) | bleibt | unverändert | – |
| ь sonst (Энгельс, Бухенвальд; кь, ь. als Störzeichen) | Rest | russische Namen; Rauschen | bleibt; Rauschen wird am Seitenbild entschieden | unverändert | – |
| ъ | 8.176 / 3.850 | echter Buchstabe (Ayn, Hamza) | bleibt | unverändert | – |
| zwei oder mehr Bindestriche | 1.126 / 550 | OCR des Gedankenstrichs | berichtigt zu — | Satzzeichen | – |
| – — | 247 / 69 | Satzzeichen | bleibt | Satzzeichen | – |
| Bindestrich im Wort (н-овард, к-ин) | 3.467 / 2.147 | echte Schreibung (Elision, Enklitika) | bleibt | unverändert (zeigt Elision) | – |
| ... … « » „ “ ” | | Satzzeichen | bleibt | Satzzeichen | – |
| ия, ию (Hiat) | 619 / 470 | echte Schreibung | bleibt | unverändert | – |
| ё, э | | echte Buchstaben | bleibt | unverändert | – |
| њ ќ љ ї ѓ (alte 8-Bit-Kodierung für ҳ қ ҷ ӣ ғ) | 348 / 292 | teils Kodierung, meist OCR-Rauschen | nur nach Durchsicht am Seitenbild | unverändert (nicht eindeutig; ќасе ist касе, nicht қасе; im Schahname stehen ї/ѓ für die Izofat) | – |
| Ziffern im Vers | 370 / 225 | meist Fußnotenzeichen oder OCR | nach Durchsicht am Seitenbild | unverändert | – |
| ы, щ | 2 / 2 | OCR | nach Durchsicht am Seitenbild | unverändert | – |
| Tabulator, Einrückung, Treppensatz | | Satzgestalt | bleibt | Treppensatz wird beim Messen zusammengefügt | – |
| Widmung, Motto, Fußnote | | Paratext | Widmung im Titel, Motto gekennzeichnet, Fußnote gestrichen (mit Vermerk) | nicht analysiert | `TPA_ALTE_WIDMUNG` |

Persische Schrift, kombinierende Akzente und nicht normalisierte Unicode-Zeichen kommen im Korpus nicht vor; Texte werden vor dem Vergleich NFC-normalisiert.

## Umsetzung am 18.12.2026

- **Analyse:** й- und Lateinangleichung betreffen 143 Gedichte. Eine Einstufung ändert sich: P0663 (Farzona, „Рафтем, рафтем то бекарона“) von „Maß nicht gefunden“ zu „gebunden“ (hazaj musaddas akhrab). Bei 3 Gedichten ändert sich das Grundmaß, bei rund 50 der Anteil der Verse im Maß, meist nach oben.
- **Gegenprobe (vorher → nachher):** Handlesungen Entwicklungsteil 92/92 → 92/92, Testteil 15/15 → 15/15; Maschinenlesungen 809/832 → 809/832 und 136/140 → 136/140; Schahname 82,1 % → 82,1 % (Abschnitte 100 %); P3R 68,3 % / 88,0 % → unverändert.
- **Verschlossener Testanteil:** nicht ausgewertet. Keines seiner Gedichte enthält й nach Konsonant am Wortende oder lateinische Doppelgänger; ein Gedicht ist von der Textberichtigung (--) berührt.
- **Gespeicherter Text:** 562 Gedichte berichtigt (1.126 × `--` → —, 15 × ь → ъ, 1 × lateinisch → kyrillisch), Sicherung `tajik_corpus/corpus/corpus_vor_typografie_2026-12-18.json`. Werkzeug: `scripts/import/typografie_berichtigen.py`; neue Importe berichtigt `Corpus.add_poem`.

## Durchsicht am Seitenbild (offen)

Für die Zeichen alter Kodierungen liegt eine Liste aller 348 Stellen in 292 Gedichten vor (lokal, mit Textausschnitten: `data/dushanbe_neu_2026-12-17/altkodierung_durchsicht.json`). Sie ist nach dem Text vorsortiert, nicht entschieden:

| Vorklasse | Stellen | Bedeutung |
|---|---:|---|
| allein | 73 | Zeichen steht allein oder nur mit Satzzeichen: wahrscheinlich Rauschen |
| Rauschen am Wort | 80 | das Wort ohne das Zeichen ist im Korpus belegt |
| Kodierung | 78 | mit ҳ қ ҷ ӣ ғ statt des Zeichens ist das Wort im Korpus belegt (aber: ќасе) |
| unklar | 116 | weder noch |
| versiegelt | 1 | Gedicht des Testanteils: erst nach der Blindlesung |

Die meisten Stellen stammen aus „То бекаронаҳо“ (57), „Муҳри гули мино“ (38), „Меъроҷи шабнам“ (32), „Варақи санг“ (26) und „Девон. Панҷсад ғазали дилангез“ (25). Entschieden wird je Stelle am Seitenbild; berichtigt wird nach Grundsatz 2.
