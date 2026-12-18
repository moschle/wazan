# Gemeinfreie Gedichte

Volltexte von Dichtern, deren Tod vor 1976 belegt ist. Tadschikistan schützt Werke bis 50 Jahre nach dem Tod;
diese Texte sind daher gemeinfrei (siehe LICENSE-DATA.md). Aufgenommen ist nur, wer nachweislich vor 1976
gestorben ist: Das Todesjahr ist bekannt, Ajni nennt 1926 den Tod, oder der Dichter wäre 1976 über 100 Jahre alt
gewesen. Herausgebertexte (Vorworte, Kommentare, Anmerkungen, Lesartenapparate) und Übersetzungen fehlen.

| Datei | Band | Gedichte |
|---|---|---|
| sadriddin-ayni__ashori-muntakhab.jsonl | Садриддин Айнӣ, Ашъори мунтахаб (Душанбе 1958) | 91 |
| abulqosim-lohuti__kulliyot-1.jsonl | Абулқосим Лоҳутӣ, Куллиёт, ҷилди 1 (Душанбе 2010) | 407 |
| abulqosim-lohuti__ashori-muntakhab-ahtaroni-adab-41.jsonl | Абулқосим Лоҳутӣ, Ашъори мунтахаб (Ахтарони адаб 41, 2020) | 491 |
| payrav-sulaymoni__majmuai-sherho.jsonl | Пайрав Сулаймонӣ, Маҷмӯаи шеърҳо (Сталинобод 1941) | 68 |
| payrav-sulaymoni__majmuai-sherho-anhang.jsonl | ebd., Anhang: Gedichte von Lohuti, Ajni und Dehoti auf Payrav | 3 |
| sadriddin-ayni__namunai-adabiyoti-tojik.jsonl | Садриддин Айнӣ (Hg.), Намунаи адабиёти тоҷик (1926; Ausgabe Душанбе 2010) | 662 |

Felder je Zeile: `band`, `nr`, `seite` (PDF-Seite des Scans bzw. der e-Ausgabe), `titel`, `verfasser` (ein Name je Dichter,
`namuna_namen.tsv`), `verfasser_wie_gedruckt` (wo der Band ihn anders schreibt), `rechte`
(Status, Begründung, Quelle), `nachdruck_von` (dasselbe Gedicht in einem früheren Band), `ergaenzt` (Text vom
Seitenbild abgeschrieben, weil die Erkennung versagte), `text`, `sha256`.

Quelle der Scans und e-Ausgaben: kitobkhon.net (Abruf 18.12.2026). Texterkennung mit Tesseract (`tgk`) für die
Scans von 1941 und 1958, sonst die Textschicht der PDF. Erzeugt mit `scripts/import/gemeinfrei_export.py`; die
Trennung ist in `data/import/gemeinfrei_2026-12-18/` nachvollziehbar. In der Намуна wurden 50 Gedichte von
Dichtern ohne belegten Tod vor 1976 ausgeschlossen (`namuna_dichter_todesjahre.tsv`).

Im Korpus ist jeder Band EIN Werk, auch die Намуна (Herausgeber Ajni) und der Anhang zu Payrav (Teil seines
Bandes); jedes Gedicht trägt seinen eigenen Verfasser.

Texterkennung: Die Bände von 2010 und 2020 sind digital gesetzt (Word/Distiller, eingebettete tadschikische
Schriften); ihr Text kommt aus der Textschicht und ist nicht erkannt. Die Scans von 1941 und 1958 haben keine
Textschicht und Seitenbilder von nur etwa 96 ppi; sie sind mit Tesseract (`tgk`) erkannt und anschließend
nachkorrigiert (`nachkorrektur`, 462 Wörter). Dort bleiben Lesefehler, beim Band von 1958 nach einer Stichprobe
etwa ein Fehler auf drei Verse, vor allem қ/к und verwechselte Buchstaben.

Bekannte Grenzen: In der Намуна kann ein Gedicht, das Ajni im Abschnitt eines Dichters von einem anderen zitiert,
noch dem Dichter des Abschnitts zugeschrieben sein. Die Zuordnung des Gedichts S. 150 im Anhang zu Abdusalom
Dehoti ist am Seitenbild noch zu prüfen.
