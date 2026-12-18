# Goldmenge: Klassiker in kyrillischer Schrift mit bekanntem Metrum

Öffentliche Prüfmenge für die Metrumerkennung, ohne das lokale Korpus. Gebaut mit
`scripts/pruefung/goldmenge_bauen.py`, gemessen mit `scripts/pruefung/goldmenge_pruefen.py`
(in CI bei jedem Push gegen `stand.json`).

| Datei | Inhalt |
|---|---|
| `halbverse.tsv` | 1.679 Halbverse von 17 Dichtern in 40 Maßen, je Maß höchstens 60, je Dichter und Maß höchstens 25, je Gedicht höchstens 3 |
| `gedichte.tsv` | 232 Pseudogedichte aus je 8 aufeinanderfolgenden Halbversen eines Gedichts (in der Quelldatei direkt hintereinander), je Maß höchstens 8 |
| `prosa.tsv` | 1.000 Stücke tadschikischer Prosa zu 10 bis 12 Vokalen: das Nullmodell (ein Metrum dort ist ein Zufallstreffer) |
| `quellen.json` | Herkunft (Commits der Quellen), Zählungen, SHA-256 der Dateien |
| `stand.json` | Messergebnis des aktuellen Regelstands, gegen das CI vergleicht |

Herkunft:

- Text: kyrillische Zeilen aus [ParsTranslit](https://github.com/merchantrayyan/ParsTranslit)
  (Merchant & Tang 2026, MIT), Dateien `poetry_parts.tsv`, `shahnameh.tsv`, `masnavi.tsv`, prosa aus `prose_parts.tsv`.
  Jede Zeile hat dort ihre persische Schreibung.
- Metrum: die persische Zeile wird im offenen [Ganjoor-Export](https://github.com/ganjoor/ganjoor-data) gesucht,
  der für jedes Gedicht das Metrum in afāʿīl nennt. Die Spalte `ganjoor` ist die Adresse des Gedichts, `rhythmus` die
  Angabe von Ganjoor, `muster` die daraus abgeleitete Lang-Kurz-Folge. Das Etikett hängt damit nicht an wazans eigenem
  Metrenverzeichnis.
- Die Texte sind klassische Dichtung (Rūdakī bis Bīdil) und gemeinfrei; der persische Text wird nicht gespeichert.

Grenzen: Ganjoor nennt ein Metrum je Gedicht und eine Fußfolge; übliche Varianten (faʿlun statt faʿilun am Ende,
fāʿilātun statt faʿilātun am Anfang, die 24 Rubāʿī-Formen) zählt die Messung als dasselbe Maß. Die Zeilen aus
`poetry_parts.tsv` waren Quelle des Vokallängen-Lexikons (`data/vokallaengen.json`, Stand 17.12.2026); der Effekt auf die
Messung mit `TPA_LEXIKON=1` ist klein (richtiges Grundmaß 79,1 % mit, 78,9 % ohne diese Zeilen im Lexikon).
`vokallaengen_bauen.py` lässt die Goldmenge seitdem aus.
