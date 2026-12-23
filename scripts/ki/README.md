# Lokale KI („Bonsai“): Vorarbeit an gescannten Bänden

Optional. wazan rechnet ohne sie; nichts hiervon wird für Analyse, App oder Tests gebraucht.

Ein kleines Bildmodell, das auf dem eigenen Rechner läuft, sieht sich bei einem neuen Scan jede Seite an und
sagt, was dort steht: Gedicht, Titel, Vorwort, Impressum, Inhaltsverzeichnis, Bild. Skripte prüfen jede dieser
Angaben, vor allem gegen das Inhaltsverzeichnis. Übrig bleibt eine kurze Liste für die Durchsicht am Seitenbild.

**Das Modell liefert nie Wortlaut.** Es bekommt das Seitenbild und die nummerierten Zeilen der Texterkennung
und antwortet nur mit Zeilennummern und Seitenzahlen; ein JSON-Schema lässt nichts anderes zu. Der Text der
Gedichte kommt weiter aus Tesseract (`tgk`) oder der Textschicht. Grund: Sprachmodelle verlesen beim Abschreiben
gerade die tadschikischen Sonderzeichen (ҳ/х, ҷ/ч), und ein falscher Buchstabe ändert Silbenzahl und Metrum.

Ins Korpus kommt durch die Vorarbeit nichts. Was aufgenommen wird, regelt die Import-Kette
(`scripts/import/README.md`): nur Gedichte aus Gedichtbänden, Abgleich mit dem Inhaltsverzeichnis, Prüfvermerk.

## Einrichten

```bash
python3 scripts/ki/bonsai.py laden      # Modell holen: 3,4 GB nach ~/.wazan/ki, Prüfsummen werden verglichen
python3 scripts/ki/bonsai.py starten    # llama-server mit diesem Modell auf http://127.0.0.1:8080
python3 scripts/ki/bonsai.py pruefen    # antwortet ein Server, und mit welchem Modell?
```

- **Modell:** Qwen3-VL 4B Instruct, 4-Bit-GGUF mit Bildteil, Lizenz Apache 2.0 (liegt nach dem Laden daneben).
  Braucht etwa 4 GB Arbeitsspeicher. Die Dateien liegen nicht im Repository.
- **Server:** `llama-server` aus [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT). macOS:
  `brew install llama.cpp`, Windows: `winget install llama.cpp`. Gefunden wird auch der Server einer
  Bonsai-Installation (`~/Bonsai-demo/bin/`); `WAZAN_LLAMA_SERVER` nennt ein anderes Programm.
- **Eigener Server:** Läuft unter `WAZAN_KI_URL` (Standard `http://127.0.0.1:8080`) schon ein llama.cpp-Server
  mit einem Bildmodell, etwa die Bonsai-App mit einem stärkeren Modell, nutzt wazan diesen; `laden` und
  `starten` entfallen. Jedes Ergebnis vermerkt, welches Modell geantwortet hat.
- Nichts verlässt den Rechner: Seitenbilder und Zeilen gehen nur an diese lokale Adresse.

## Ablauf

```bash
WAZAN_OCR_BASIS=data/<sammlung> python3 scripts/import/ki_vorarbeit.py ORDNER [--seiten 1-40]
```

| Schritt | Wer | Was |
|---|---|---|
| 1 | Skript | Zeilen der Texterkennung mit Nummer, Lage und Schriftgröße (`ki.zeilen_aus_tsv`) |
| 2 | Skript | Seiten ohne Text (Bild, leer) und Verzeichnisseiten, deren Zeilen Titel und Seitenzahl zusammen tragen, gehen nicht ans Modell |
| 3 | Modell | je Seite: Seitenart, Gedichtanfänge (Titelzeile, erste Verszeile), Verzeichniseinträge (Titelzeile, Seitenzahl); als Kontext die Seitenart und die drei letzten Zeilen der Vorseite |
| 4 | Skript | ein Anfang zählt nur, wenn seine Titelzeile im Satz abgesetzt ist (Versalien, größere Schrift, `***`, Nummer); Zeilen, die auf mehreren Seiten oben gleich stehen, sind Kolumnentitel und nie Titel |
| 5 | Skript | Abgleich mit dem Inhaltsverzeichnis: Seitenversatz, Eintrag ↔ Anfang über den Titel; Einträge wie Сарсухан oder Шарҳи ҳол eröffnen eine Paratext-Zone bis zum nächsten Eintrag, dort zitierte Verse zählen nicht |
| 6 | Mensch | `pruefung/<ordner>_ki.md`: Einträge ohne Anfang, Anfänge ohne Eintrag, abweichende Seitenzahlen, Paratext-Zonen, jede vom Skript verworfene Meldung mit Seite und Zeile, Seiten mit wenig Text, nicht untersuchte Seiten |

Ergebnisse liegen in der Basis, nicht im Repository: `ki/<ordner>/seiten.jsonl` (Antwort je Seite mit
Prüfart; ein abgebrochener Lauf setzt dort fort), `ki/<ordner>/befund.json`, `pruefung/<ordner>_ki.md`.
`--nur-abgleich` rechnet Schritt 4 bis 6 ohne Modell neu.

Eine gespeicherte Antwort gilt nur für die Zeilen, den Prompt und das Modell, mit denen sie entstand. Nach
neuer Texterkennung, geändertem Prompt oder anderem Modell wird die Seite neu gefragt. Seiten ohne
Texterkennung und Seiten ohne gültige Antwort nennt die Prüfliste ausdrücklich als nicht untersucht.

Das PDF sucht das Skript im Bandordner, sonst über `WAZAN_PDF_QUELLE` und die Bandliste (`baende.csv`);
`--pdf` nennt es ausdrücklich.

Hat ein Band kein Inhaltsverzeichnis, bleiben alle Anfänge „ohne Eintrag“; der Band ist dann ganz zu lesen
und so zu vermerken, wie es die Aufnahmeregel verlangt.

## Schnittstelle (`src/wazan/ki.py`)

Eine Schnittstelle für alle Aufgaben am Seitenbild, damit Prompts und Anbindung nur einmal gepflegt werden:

- `seite_ordnen(bild, zeilen, vorseite=None)` → Seitenart, Anfänge, Verzeichniseinträge (nur Nummern)
- `lesart_waehlen(zeilenbild, kandidaten)` → Nummer der Lesart, die das Zeilenbild zeigt, oder `None` für
  „unklar“; gedacht für die Gegenkontrolle des Wortlauts, wenn zwei Lesungen einer Zeile vorliegen.
  Gemessen mit Qwen3.5-9B: für Buchstabenentscheidungen an Scans nicht geeignet (siehe unten).
- `erreichbar()`, `zeilen_aus_tsv(tsv)`, `prompt(name)`

Die Prompts liegen als Dateien in `src/wazan/ki_prompts/`. Temperatur 0, Antwort per JSON-Schema erzwungen.
Jede Antwort trägt ihre Prüfart, z. B. `lokale KI (Qwen3-VL-4B-Instruct-UD-Q4_K_XL, Prompt seite_ordnen 55a9fff4d4f7)`;
ändert sich ein Prompt, ändert sich der Hash.

## Messung (19.12.2026)

Zwei Bände, zwei Modelle. Die Wahrheit kommt aus dem geprüften Korpus (Anfangsseite je Gedicht); die
Seitenarten wurden am Seitenbild bestimmt. Es ist eine kleine Probe: sie zeigt die Fehlerarten, keine
Fehlerquote für andere Bände. Kein Mensch hat die Läufe Seite für Seite gegengelesen; ausgewertet hat ein
Skript gegen diese Wahrheit.

- **A:** Ибодуллоҳи Солеҳ, „Ишқи захмин“ (2022), PDF-Seiten 1–26 und die erste Verzeichnisseite: Kolumnentitel,
  Vorwort mit Versproben, bis zu 4 Gedichte je Seite; 17 Gedichtanfänge.
- **B:** Муъмин Қаноат, „Оташи ишқ“ (1985), ganzer Band, 84 Seiten: sauber gesetzt, 10 Bildseiten,
  Inhaltsverzeichnis in Spalten; 31 Gedichtanfänge.

| Band | Modell, Rechner | Anfänge gefunden | Anfang gemeldet, wo keiner ist | Inhaltsverzeichnis | bleibt für die Durchsicht | Rechenzeit |
|---|---|---|---|---|---|---|
| A | Qwen3-VL 4B (der Download), 4 Kerne ohne Grafikkarte | 17 von 17 | 0 (13 Meldungen im Vorwort fallen in die Paratext-Zone, 13 weitere verwirft die Satzprüfung) | 16 der 17 Anfänge einem Eintrag zugeordnet, bei 8 Seitenzahl um eins verrutscht | 1 Anfang ohne Eintrag und 1 Eintrag ohne Anfang (dasselbe Gedicht), 8 Seitenzahlen | 24,5 min |
| A | Qwen3.5-9B in Bonsai, Apple M1 Pro | 17 von 17 | 0 (das Vorwort erkennt das Modell meist selbst als Prosa; 2 Meldungen dort fallen in die Paratext-Zone, 7 weitere verwirft die Satzprüfung) | alle 17 zugeordnet, alle Seitenzahlen richtig | nichts offen | 6,6 min |
| B | Qwen3-VL 4B (der Download), 4 Kerne ohne Grafikkarte | 30 von 31 auf der richtigen Seite, davon 3 mit falscher Zeile als Titel (zweite Titelzeile, Seitenzahl, verlesene Zeile); 1 übersehen | 0 (34 Meldungen verwirft die Satzprüfung) | 25 von 31 Einträgen zugeordnet | 6 Einträge ohne Anfang, 5 Anfänge ohne Eintrag; darunter alle 4 Fehler | 48 min |
| B | Qwen3.5-9B in Bonsai, Apple M1 Pro | 29 von 31 auf der richtigen Seite, davon 2 mit falscher Zeile als Titel; 2 übersehen (das Modell meldet dort keinen Anfang) | 0 (2 Meldungen verwirft die Satzprüfung) | 24 von 31 Einträgen zugeordnet | 6 Einträge ohne Anfang, 5 Anfänge ohne Eintrag; darunter alle 4 Fehler | 20,5 min |

Das größere Modell ist nicht in allem besser. Es nennt bei vielen Anfängen nur den ersten Vers und keine
Titelzeile; mit der ersten Fassung der Satzprüfung blieben in Band B deshalb nur 20 von 31 Anfängen stehen.
Die Regel „steht über dem ersten Vers eine abgesetzte Zeile, ist sie der Titel“ kam nach diesem Lauf hinzu und
ist an denselben beiden Bänden geprüft, nicht an einem dritten. Die Zahlen der Tabelle gelten mit dieser Regel;
für Qwen3-VL 4B ändert sie nichts.

Der übersehene Anfang in Band B bei Qwen3-VL 4B („Иди бахт“) ist ein Titel in gewöhnlicher Schrift: Das Modell meldete den
ersten Vers statt der Titelzeile, die Satzprüfung verwarf ihn. Er steht zweimal auf der Prüfliste, als Eintrag
ohne Anfang und als verworfene Meldung mit Seite und Zeile. Die zwei von Qwen3.5-9B übersehenen Anfänge stehen
als Einträge ohne Anfang darauf.

Was die Skripte auffangen mussten:

- **Fortsetzungsseiten:** Ohne Kontext meldete das Modell auf jeder Seite, die mitten im Gedicht beginnt, einen
  neuen Anfang und nahm den ersten Vers als Titel. Schritt 4 verwirft das.
- **Kolumnentitel** (Dichtername, Buchtitel oben auf jeder Seite) wurden als Titel gemeldet.
- **Vorwort mit Versproben:** Eine einzelne Seite zeigt nicht, dass sie im Vorwort steht. Die 13 dort gemeldeten
  Anfänge fallen durch die Paratext-Zone weg, die der Eintrag des Vorworts im Inhaltsverzeichnis eröffnet.
- **Inhaltsverzeichnis in Spalten:** Liefert die Texterkennung Titel und Seitenzahlen getrennt, kann nur das
  Modell sie am Bild zuordnen. Es verrutscht dabei gelegentlich um eine Zeile, etwa wenn eine Abschnittszeile
  (ШЕЪРҲО) keine Seitenzahl hat. Der Abgleich läuft deshalb über den Titel und meldet abweichende Seitenzahlen.

## Messung von `lesart_waehlen` (19.12.2026): nicht bestanden

Gemessen von der Gegenkontrolle des Korpus mit Qwen3.5-9B in Bonsai (Apple M1 Pro). Aufgabe: Bild einer
Zeile, zwei Lesarten, die sich in einem Buchstaben unterscheiden; die richtige ist aus am Seitenbild
entschiedenen Probezeilen bekannt. Jede Frage wurde in beiden Reihenfolgen gestellt und zählt nur bei
gleicher Antwort. Die Grenze für den Einsatz war höchstens 2 % falsche Entscheidungen.

Ergebnis: 445 Vergleiche, 315 richtig, 27 falsch (6,1 %), 103 unentschieden (23 %); 3,5 Sekunden je Vergleich.

| richtig ist … statt | richtig | falsch | unentschieden |
|---|---|---|---|
| ҳ statt х | 24 | 1 | 8 |
| х statt ҳ | 24 | 7 | 25 |
| ӣ statt и | 80 | 1 | 5 |
| и statt ӣ | 13 | 2 | 5 |
| ӯ statt у | 41 | 7 | 21 |
| у statt ӯ | 24 | 0 | 2 |
| қ statt к | 38 | 2 | 11 |
| к statt қ | 10 | 1 | 3 |
| ҷ statt ч | 19 | 0 | 3 |
| ч statt ҷ | 3 | 6 | 8 |
| ғ statt г | 31 | 0 | 6 |
| г statt ғ | 8 | 0 | 6 |

Größere Zeilenbilder und Ausschnitte einzelner Wörter waren schlechter (8 und 21 Fehler auf 150 Vergleiche
gegenüber 6). Der Aufruf bleibt in der Schnittstelle, wird aber für keine Entscheidung am Wortlaut benutzt;
die Gegenkontrolle mit diesem Modell ist nicht gestartet. Qwen3-VL 4B wurde hierfür nicht gemessen.

## Jede Seite einmal lesen (`seiten_lesen.py`, 20.12.2026)

Bonsai schreibt jede Seite der gescannten Bände ab (`ki.seite_lesen`, Prompt `seite_lesen`); ein Skript sucht jede
gelesene Zeile im Korpus. Was dort nicht steht, ist ein Fund: eine fehlende Verszeile, aber ebenso Überschrift,
Widmung, Vorwort oder ein Lesefehler des Modells. Die Lesung dient nur diesem Vergleich und geht nie ins Korpus.
Eingetragen wird nur, was am Seitenbild bestätigt ist.

```bash
scripts/ki/seiten_lesen.command          # Doppelklick im Finder: startet Bonsai bei Bedarf, hält den Mac wach
python3 scripts/ki/seiten_lesen.py stand # eine Zeile: Seiten fertig, Tempo, voraussichtliches Ende, Funde
python3 scripts/ki/seiten_lesen.py liste # Funde, lokal mit Text
python3 scripts/ki/seiten_lesen.py schrift # Schrift der früher gelesenen Seiten mit Funden nachtragen (Tesseract)
```

Seit dem 23.12.2026 trennt die Liste drei weitere Arten vom Vers: **Kopfzeile** (ein Fund, der auf mindestens drei
Seiten des Bandes steht, etwa Buchtitel oder Name des Dichters über jeder Seite), **Ort und Jahr** (unter einem
Gedicht: „Чолпон-Ота. 1993“, „Душанбе. Москва.“; ein einzelnes Wort mit Punkt bleibt Vers) und **Persische Schrift**
(Tesseract erkennt die Schrift der Seite; zweischriftige Bände wie Gulnoz, „Парвози дунё“, drucken jedes Gedicht auch
persisch, und das Modell macht daraus eine erfundene kyrillische Umschrift). Persische Seiten werden gezählt (`stand`)
und gelistet (`liste --persisch`), nicht verworfen. Gemessen an der Nacht 22./23.12. (913 Seiten): von 347 Vers-Funden
bleiben 184; umgestuft 114 persische Schrift (12 Seiten), 33 Kopfzeilen, 16 Ort und Jahr. Die 49 Kopf- und Ortszeilen
sind einzeln, die 12 persischen Seiten am Seitenbild durchgesehen; keine Zeile war eine fehlende Verszeile. Tesseract
urteilt nur mit Zuversicht ab 2 und auf Seiten mit mindestens fünf gelesenen Zeilen: eine kyrillische Seite mit
durchscheinender Rückseite (Deḥotī, „Куллиёт“ 1, S. 224) hielt es sonst für persisch. Die eine echte Lücke der Nacht (Gulnazar Keldi, „Дар
чодари сафеди маҳтобӣ“ 2, S. 285) bleibt Fund.

Der Lauf setzt nach jedem Abbruch fort und wartet, solange kein Server antwortet. Es läuft immer nur einer. Bricht eine
Antwort an der Längengrenze ab, wird die Seite einmal mit doppelter Länge gelesen; bricht auch das ab, zählt `stand`
sie als „nicht zu Ende gelesen“ (ihre unteren Zeilen sind dann nicht geprüft). Ergebnis nur lokal und nie im
Repository, weil die Funde Verstext enthalten: `tajik_corpus/corpus/bonsai_seiten.jsonl`.

Gemessen mit Qwen3.5-9B in Bonsai (Apple M1 Pro) an Seiten, deren Vollständigkeit am Seitenbild geprüft war; ein Teil
davon mit einer künstlich aus der Liste genommenen Zeile, dazu Seiten mit am 20.12. ergänzten Zeilen. Kleine Proben:

| Frage an das Modell | fehlende Zeilen gefunden | vorhandene richtig erkannt | Einsatz |
|---|---|---|---|
| ganze Seite gegen nummerierte Liste, Zeilen in Druckfolge zuordnen (zwei Fassungen) | 1 von 14 an der richtigen Stelle | – | nein |
| Seite mit Zeilennummern am Rand, je Zeile eine Listennummer | 2 von 22 | 176 von 442 | nein |
| eine Druckzeile, welche Listenzeile? | 0 von 52 (wählt immer eine) | 140 von 154 | nein |
| eine Druckzeile und eine Listenzeile: gleich oder verschieden? | 49 von 52 als verschieden | 45 von 50 als gleich | nein |
| eine Druckzeile abschreiben, Skript vergleicht (Ähnlichkeit ≥ 0,75) | 50 von 50 | 46 von 50 | – |
| ganze Seite abschreiben, Skript vergleicht | 3 von 3 | 311 von 314 | ja |

Etwa 29 Sekunden je Seite, wenn der Rechner sonst wenig zu tun hat. Abgestimmt wurde auf einer Hälfte der Testseiten;
die Messung der ganzen Seite auf der anderen Hälfte steht noch aus. Kein Mensch hat diese Messung gegengelesen.

## Grenzen

- Das Modell kann nur Zeilen nennen, die die Texterkennung gefunden hat. Eine übersehene Titelzeile fehlt.
- Nennt das Modell nur den ersten Vers, nimmt das Skript die abgesetzte Zeile darüber als Titel. Steht dort eine
  Abschnittsüberschrift statt eines Titels, wird sie zum Titel; ein solcher Anfang hat dann keinen Eintrag im
  Inhaltsverzeichnis und steht als „ohne Eintrag“ auf der Prüfliste.
- Titel in gewöhnlicher Schrift (nicht versal, nicht größer, ohne `***` oder Nummer) besteht die Satzprüfung
  nicht. Solche Anfänge gehen nicht verloren, stehen aber nur als verworfene Meldung und als Eintrag ohne Anfang
  auf der Prüfliste.
- Seiten mit weniger als sechs Wörtern gehen nicht ans Modell. Die Prüfliste nennt sie mit ihrem Text.
- Tempo ohne Grafikkarte: etwa 45 Sekunden je Seite, eine volle Verzeichnisseite mehrere Minuten; ein Band läuft
  dann über Nacht. Auf einem Apple M1 Pro mit dem größeren Qwen3.5-9B waren es etwa 15 Sekunden je Seite.
- Zeilen aus `textschicht.py` tragen keine Seitenmaße; die Lage der Zeilen ist dann aus dem Textblock geschätzt,
  die Ränder fehlen. Gemessen wurde nur mit Zeilen aus Tesseract.
- Bände, deren Texterkennung Doppelseiten geteilt hat (`textschicht.py --doppelseite`), liest die Vorarbeit
  nicht: Seitenbild und Zeilen passen nicht zusammen, das Skript bricht mit einem Hinweis ab.
- Nicht gemessen: persische Schrift, Sammelbände, weitere Modelle.
- Für kein kleines Bildmodell gibt es veröffentlichte Messungen zu tadschikischen Buchseiten. Deshalb liest das
  Modell keine Wörter, und deshalb ersetzt die Vorarbeit keine Prüfung.

