# Typografie: Regeln für gespeicherten Text und Analyse (Entwurf, 18.12.2026)

Status: **Entwurf zur Entscheidung.** Bis auf die ў-Regel (seit 17.12.2026) ist nichts davon umgesetzt.

## Grundsätze

1. **Der gespeicherte Text gibt den Druck wieder.** Was im Buch steht, steht im Korpus, auch ў, й für ӣ, alte Satzzeichen und Druckfehler des Originals.
2. **Berichtigt wird nur ein nachgewiesener Erkennungsfehler (OCR).** Grundlage ist das Seitenbild. Die Berichtigung geschieht beim Import, steht in den Handkorrekturen (`data/import/…/hand`) und ist damit nachvollziehbar. Druckfehler des Originals bleiben stehen.
3. **Die Analyse darf angleichen, wenn die Ersatzschreibung eindeutig ist.** Eindeutig heißt: Sie steht nachweislich für genau einen tadschikischen Buchstaben. Jede Angleichung ist abschaltbar (`TPA_*`), steht auf der Methodenseite und wird mit einer Gegenprobe eingeführt (Handlesungen, Maschinenlesungen, Schahname, P3R, Zahl der geänderten Einstufungen).
4. **Bei Mehrdeutigkeit wird nicht angeglichen.** Lässt sich nicht sicher sagen, ob ein Zeichen Ersatzzeichen, Erkennungsfehler oder echte Schreibung ist, bleibt es in der Analyse unverändert. Der Fall wird dann am Bild entschieden und gegebenenfalls nach Grundsatz 2 berichtigt.
5. **Die Satzgestalt gehört zum Text.** Zeilenbruch, Treppensatz, Strophen, Widmung, Motto und Fußnote werden nicht vereinheitlicht. Was nicht zum Gedicht gehört, wird beim Import gekennzeichnet oder gestrichen (Fußnoten, Kolumnentitel, Seitenzahlen), mit Vermerk.

## Bestand im Korpus (9.088 Gedichte, Stand 18.12.2026)

Häufigkeit = Vorkommen / Gedichte. Die Ursache ist an Stichproben bestimmt, nicht an jedem Beleg.

| Zeichen, Schreibung | Häufigkeit | Beispiel | Ursache | Gespeicherter Text | Analyse | Schalter |
|---|---|---|---|---|---|---|
| ў für ӯ | 1.426 / 380 | P0114 „кўҳ“ | Ersatzzeichen (sowjetischer Satz, Schreibmaschine, frühe Computerschrift) | bleibt | **als ӯ lesen** (umgesetzt) | `TPA_OHNE_U_ANGLEICH` |
| й für ӣ am Wortende nach Konsonant | 150 / 136 | DT10 „чй сон“, „нафсй“, „ҳастй“ | Ersatzzeichen wie bei ў (й stand in den Schriften, ӣ fehlte) | bleibt | **Vorschlag: als ӣ lesen**, nur in dieser Stellung | neu, z. B. `TPA_OHNE_I_ANGLEICH` |
| й sonst | ~19.500 / 6.000 | „мой“, „ҷой“ | echter Buchstabe | bleibt | unverändert | – |
| ь für ъ im Wort | einige Dutzend | „шеьр“, „маьно“, „раьно“, „наьра“ | OCR-Fehler (ъ als ь erkannt) | **beim Import berichtigen** (am Bild) | unverändert: ь zählt schon wie ъ als Konsonant und schließt die Silbe | – |
| ь allein oder als Störzeichen | Rest von 1.596 / 763 | „кь“, „ь.“ | OCR-Rauschen | beim Import streichen (am Bild) | unverändert | – |
| ъ | 8.176 / 3.850 | „баъд“ | echter Buchstabe (Ayn/Hamza), schließt die Silbe | bleibt | unverändert (prosodisch wirksam) | – |
| њ ќ љ ї ѓ | 58 / 50, 52 / 51, 28 / 25, 161 / 138, 60 / 57 | „гање“, „ќасе“, „шӯри маҳшара!ї“ | teils alte 8-Bit-Kodierung (ҳ қ ҷ ӣ ғ), meist OCR-Rauschen | Rauschen beim Import streichen, echte Kodierung berichtigen (am Bild) | **unverändert** (nicht eindeutig; im Schahname stehen ї/ѓ für die Izofat) | – |
| Lateinische Buchstaben im kyrillischen Wort | 1 / 1 (DB07 „Дилo“) | | OCR- oder Satzfehler | berichtigen | **Vorschlag: angleichen** (a e o p c x y → а е о р с х у) | neu |
| -- für Gedankenstrich | 1.126 / 550 | P0123 „мотам.--“ | OCR (— als zwei Striche) | bleibt (oder beim Import zu —) | wie — behandeln (Satzzeichen, ohne Wirkung auf Silben) | – |
| – — | 247 / 69 | | Satzzeichen | bleibt | Satzzeichen | – |
| Bindestrich im Wort | 3.467 / 2.147 | „н-овард“, „к-ин“ | echte Schreibung (Elision, Enklitika) | bleibt | unverändert (prosodisch wirksam: zeigt Elision) | – |
| ... und … | 4.297 / 1.787 und 2 / 2 | | Satzzeichen | bleibt | Satzzeichen | – |
| « » „ “ ” | 3.401 / 1.044, 868 / 360 | | Satzzeichen | bleibt | Satzzeichen | – |
| ия, ию (Hiat) | 619 / 470 | „баргрезию“ | echte Schreibung | bleibt | unverändert (Hiat-Regel) | – |
| ё, э | 20.897 / 6.221, 8.613 / 3.777 | | echte Buchstaben | bleibt | unverändert | – |
| Ziffern im Vers | 370 / 225 | P0108 „маҳзунӣ, 1“ | meist Fußnotenzeichen oder OCR | beim Import streichen, wenn Fußnotenzeichen (am Bild) | Vorschlag: ignorieren | – |
| ы, щ | 2 / 2 | P2706 „Щӯҳрати“ | OCR-Fehler | berichtigen | unverändert | – |
| Tabulator, Einrückung | 384 / 33, Treppensatz 3 | | Satzgestalt | bleibt | Treppensatz wird beim Messen zusammengefügt (bestehende Regel) | – |
| Persische Schrift, kombinierende Akzente, nicht-NFC | 0 | | – | – | NFC-Normalisierung (besteht) | – |
| Widmung, Motto, Fußnote | | | Paratext | Widmung im Titel, Motto gekennzeichnet, Fußnote gestrichen (mit Vermerk) | nicht analysiert (bestehende Regel) | `TPA_ALTE_WIDMUNG` |

## Entscheidungsfälle

1. **й für ӣ am Wortende nach Konsonant als ӣ lesen?** Dafür spricht, dass es dieselbe Ersatzschreibung ist wie bei ў. Nach Konsonant am Wortende steht im Tadschikischen kein й. Bisher zählt die Analyse й als Konsonant. „чй“ hat damit keinen Vokal und wird nicht als lange Silbe gelesen. Betroffen sind 136 Gedichte, vor allem Dilorom (DT/DE). Weil das die Handzählung berührt, wäre eine Gegenprobe Pflicht.
2. **ь im Wortinneren (шеьр, маьно) im gespeicherten Text zu ъ berichtigen?** Die Analyse braucht das nicht, denn sie zählt ь schon wie ъ als Konsonant („шеьри“ wird wie „шеъри“ skandiert). Es geht nur um die Treue des Textes. Weil es ein OCR-Fehler ist, wäre die Berichtigung beim Import nach Grundsatz 2 folgerichtig. Bisher ist sie nicht gemacht.
3. **-- beim Import zu — vereinheitlichen** oder stehen lassen? Auf die Analyse hat das keine Wirkung, es betrifft nur die Lesbarkeit und den öffentlichen Anfang des Gedichts.
4. **Lateinische Doppelgänger angleichen?** Der Fall ist im Korpus selten (1 Beleg), bei künftigen OCR-Texten aber billig abzusichern.
5. **Alte Kodierung (њ ќ љ ї ѓ):** Sollen die Bände mit solchen Zeichen am Bild durchgesehen und die echten Fälle berichtigt werden? Es geht um etwa 300 Gedichte, vor allem Farzona-Bände und den Altbestand.
