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
| ѐ (е mit Gravis) für ё (пиѐда, дарѐ) | 0 / 0 im Korpus; 92 Zeilen der Goldmenge, ParsTranslit | Kodierung mancher Schriften (ergänzt 18.12.2026 nach der großen Prüfmenge) | bleibt | als ё | `TPA_OHNE_IO_ANGLEICH` |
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

## Durchsicht am Seitenbild (18.12.2026)

Für die Zeichen alter Kodierungen liegt eine Liste aller 348 Stellen in 292 Gedichten vor (lokal, mit Textausschnitten: `data/dushanbe_neu_2026-12-17/altkodierung_durchsicht.json`). Sie war nach dem Text vorsortiert:

| Vorklasse | Stellen | Bedeutung |
|---|---:|---|
| allein | 73 | Zeichen steht allein oder nur mit Satzzeichen: wahrscheinlich Rauschen |
| Rauschen am Wort | 80 | das Wort ohne das Zeichen ist im Korpus belegt |
| Kodierung | 78 | mit ҳ қ ҷ ӣ ғ statt des Zeichens ist das Wort im Korpus belegt (aber: ќасе) |
| unklar | 116 | weder noch |
| versiegelt | 1 | Gedicht des Testanteils: erst nach der Blindlesung |

Die meisten Stellen stammen aus „То бекаронаҳо“ (57), „Муҳри гули мино“ (38), „Меъроҷи шабнам“ (32), „Варақи санг“ (26) und „Девон. Панҷсад ғазали дилангез“ (25). Entschieden wird je Stelle am Seitenbild; berichtigt wird nach Grundsatz 2.

### Ergebnis

Jede Stelle wurde auf ihrer OCR-Seite gesucht (347 von 348 gefunden) und als ganze Zeile aus dem Seitenbild (200 dpi) neben die Korpuszeile gestellt. Entschieden wurde nur, was im Bild eindeutig zu lesen ist; die Entscheidungen stehen lokal in `data/dushanbe_neu_2026-12-17/altkodierung_entscheid.tsv`.

| Befund | Stellen | Behandlung |
|---|---:|---|
| Erkennungsfehler: anderer Buchstabe im Druck (б, г, т, ё, н, к …, auch ! und ? am Versende) | 226 | im Text berichtigt, darunter 19 Fußnotenzeichen (*) am Wort, die gestrichen wurden |
| Rauschen: Zeichen ohne Entsprechung im Druck (Schmuckinitialen, Flecken, Randnotizen) | 103 | gestrichen, darunter 14 Fundstellen in Zeilen, die ganz aus Rauschen bestehen (Zierrahmen in „Меъроҷи шабнам“, Punktreihen); diese Zeilen fallen weg |
| echte Ersatzkodierung (ҳ als њ) | 2 | im Text berichtigt |
| unklar (Bild unleserlich, beschnitten oder Zeile nicht gefunden) | 16 | unverändert |
| versiegelt | 1 | übersprungen, erst nach der Blindlesung |

- **Die Vorsortierung trog:** Von den 78 Stellen der Vorklasse „Kodierung“ waren nur 2 tatsächlich alte Kodierung; der aus dem Korpuswortschatz vorgeschlagene Ersatz stimmte nur in 21 Fällen mit dem Druck überein. Eine maschinelle Ersetzung hätte also überwiegend falsche Wörter erzeugt. Grundsatz 2 (nur am Bild) hat sich bestätigt; die Zeichen ї, ѓ, њ, ќ, љ im OCR-Text sind fast immer Fehlleistungen der Erkennung, keine Kodierung.
- **Gespeicherter Text:** 279 Gedichte berichtigt, jede Stelle im Feld `typografie.durchsicht` vermerkt (alt, neu, Art, Datum); die Prüfsumme bleibt die des erfassten Textes. Sicherung `tajik_corpus/corpus/corpus_vor_altkodierung_2026-12-18.json`. Werkzeug: `scripts/import/altkodierung_berichtigen.py`.
- **Einstufungen (ohne Testanteil):** 2 von 279 ändern sich: P0821 von „Maß nicht gefunden“ zu „frei“ (aus „ї китоби“ wird „Эй китоби“), P6797 von „frei“ zu „gebunden“ (mujtathth musamman makhbūn maḥdhūf), weil ein einzelnes ї am Zeilenanfang wegfällt. Zahl der freien Gedichte außerhalb des Testanteils: 1.882 vorher und nachher.
- **Offen:** die 16 unklaren Stellen und die Stelle im Testanteil; außerdem Ziffern im Vers (370 Stellen, meist Fußnotenzeichen), die nach demselben Verfahren durchzusehen wären.

## Bandkodierung (18.12.2026)

Anders als einzelne Zeichen im OCR-Text ist eine **ganze Textschicht** manchmal in einer alten 8-Bit-Schrift gesetzt: Die Glyphen für ҳ қ ҷ ӣ ғ ӯ liegen dann auf њ ќ љ ї ѓ ў, und zwar durchgehend (in „Дигар ишқ!“, 2014: 2.684 × њ, 1.409 × ќ, 1.076 × ў, 877 × ї, 809 × љ, 502 × ѓ, dagegen nur 9 echte ҳ/қ). Dann wird die Zuordnung für den ganzen Band beim Lesen der Textschicht angewandt (`textschicht.py --tj8`), nachdem sie an Seitenbildern geprüft wurde. Das ist keine Ersetzung nach Wahrscheinlichkeit, sondern das Entschlüsseln einer bekannten Schrift.
