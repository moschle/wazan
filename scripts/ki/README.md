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
| 6 | Mensch | `pruefung/<ordner>_ki.md`: Einträge ohne Anfang, Anfänge ohne Eintrag, abweichende Seitenzahlen, Paratext-Zonen, unlesbare Antworten |

Ergebnisse liegen in der Basis, nicht im Repository: `ki/<ordner>/seiten.jsonl` (Antwort je Seite mit
Prüfart; ein abgebrochener Lauf setzt dort fort), `ki/<ordner>/befund.json`, `pruefung/<ordner>_ki.md`.
`--nur-abgleich` rechnet Schritt 4 bis 6 ohne Modell neu.

Hat ein Band kein Inhaltsverzeichnis, bleiben alle Anfänge „ohne Eintrag“; der Band ist dann ganz zu lesen
und so zu vermerken, wie es die Aufnahmeregel verlangt.

## Schnittstelle (`src/wazan/ki.py`)

Eine Schnittstelle für alle Aufgaben am Seitenbild, damit Prompts und Anbindung nur einmal gepflegt werden:

- `seite_ordnen(bild, zeilen, vorseite=None)` → Seitenart, Anfänge, Verzeichniseinträge (nur Nummern)
- `lesart_waehlen(zeilenbild, kandidaten)` → Nummer der Lesart, die das Zeilenbild zeigt, oder `None` für
  „unklar“; gedacht für die Gegenkontrolle des Wortlauts, wenn zwei Lesungen einer Zeile vorliegen.
  Dieser Aufruf ist gebaut und getestet, aber noch an keinem Scan gemessen.
- `erreichbar()`, `zeilen_aus_tsv(tsv)`, `prompt(name)`

Die Prompts liegen als Dateien in `src/wazan/ki_prompts/`. Temperatur 0, Antwort per JSON-Schema erzwungen.
Jede Antwort trägt ihre Prüfart, z. B. `lokale KI (Qwen3-VL-4B-Instruct-UD-Q4_K_XL, Prompt seite_ordnen 55a9fff4d4f7)`;
ändert sich ein Prompt, ändert sich der Hash.

## Messung (19.12.2026)

Gemessen mit Qwen3-VL 4B auf einem Rechner ohne Grafikkarte (4 Kerne, llama.cpp). Die Wahrheit kommt aus dem
geprüften Korpus (Anfangsseite je Gedicht); die Seitenarten wurden am Seitenbild bestimmt. Es sind zwei Bände,
also eine kleine Probe: sie zeigt die Fehlerarten, keine Fehlerquote für andere Bände.

| Band | Seiten | Gedichtanfänge gefunden | falsche Anfänge nach Skriptprüfung | Inhaltsverzeichnis | bleibt für die Durchsicht |
|---|---|---|---|---|---|
| Ибодуллоҳи Солеҳ, „Ишқи захмин“ (2022): Kolumnentitel, Vorwort mit Versproben, bis zu 4 Gedichte je Seite | 1–26 und die erste Verzeichnisseite | 17 von 17 | 0 (13 Meldungen im Vorwort in der Paratext-Zone, 13 weitere durch die Satzprüfung verworfen) | 16 der 17 Anfänge einem Eintrag zugeordnet, bei 8 davon Seitenzahl um eins verrutscht | 1 Anfang ohne Eintrag, 1 Eintrag ohne Anfang (dasselbe Gedicht, Seitenzahl um zwei verrutscht), 8 Seitenzahlen |
| Муъмин Қаноат, „Оташи ишқ“ (1985): sauber gesetzt, 10 Bildseiten, Verzeichnis in Spalten | Stichprobe von 32 der 84 Seiten, erste Fassung des Prompts (ohne Kontext der Vorseite) | 12 von 12 | 0 (6 Meldungen auf Fortsetzungsseiten verworfen) | 27 von 31 Einträgen mit richtiger Seitenzahl gelesen | nicht ausgewertet |

Rechenzeit für „Ишқи захмин“: 24,5 Minuten für 27 Seiten, davon 3,8 Minuten für die eine Verzeichnisseite.

Was die Skripte auffangen mussten:

- **Fortsetzungsseiten:** Ohne Kontext meldete das Modell auf jeder Seite, die mitten im Gedicht beginnt, einen
  neuen Anfang und nahm den ersten Vers als Titel. Schritt 4 verwirft das.
- **Kolumnentitel** (Dichtername, Buchtitel oben auf jeder Seite) wurden als Titel gemeldet.
- **Vorwort mit Versproben:** Eine einzelne Seite zeigt nicht, dass sie im Vorwort steht. Die 13 dort gemeldeten
  Anfänge fallen durch die Paratext-Zone weg, die der Eintrag des Vorworts im Inhaltsverzeichnis eröffnet.
- **Inhaltsverzeichnis in Spalten:** Liefert die Texterkennung Titel und Seitenzahlen getrennt, kann nur das
  Modell sie am Bild zuordnen. Es verrutscht dabei gelegentlich um eine Zeile, etwa wenn eine Abschnittszeile
  (ШЕЪРҲО) keine Seitenzahl hat. Der Abgleich läuft deshalb über den Titel und meldet abweichende Seitenzahlen.

## Grenzen

- Das Modell kann nur Zeilen nennen, die die Texterkennung gefunden hat. Eine übersehene Titelzeile fehlt.
- Tempo ohne Grafikkarte: etwa 45 Sekunden je Seite, eine volle Verzeichnisseite mehrere Minuten; ein Band läuft
  dann über Nacht. Auf Rechnern mit Grafikbeschleunigung (Apple-Chips, CUDA, Vulkan) ist es deutlich schneller;
  gemessen ist das noch nicht.
- Nicht gemessen: persische Schrift, Sammelbände, Doppelseiten-Scans (vorher mit `scripts/import/ocr_doppelseite.py`
  trennen), andere Modelle als das genannte.
- Für kein kleines Bildmodell gibt es veröffentlichte Messungen zu tadschikischen Buchseiten. Deshalb liest das
  Modell keine Wörter, und deshalb ersetzt die Vorarbeit keine Prüfung.
