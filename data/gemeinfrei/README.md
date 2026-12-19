# Gemeinfreie Gedichte

Volltexte eines Dichters, dessen Tod vor 1976 belegt ist. Tadschikistan schützt Werke bis 50 Jahre nach dem Tod;
diese Texte sind daher in Tadschikistan gemeinfrei (siehe LICENSE-DATA.md). In Deutschland gilt der
Schutzfristenvergleich (Art. 7 Abs. 8 RBÜ, Art. 7 Schutzdauer-Richtlinie 2006/116/EG): Bei Erstdruck in Tadschikistan
sind es 50 Jahre. Lohuti starb 1957; bei Gedichten, die zuerst in Moskau erschienen, könnte die russische Frist von
70 Jahren den Schutz bis Ende 2027 verlängern. Auf Hinweis von Rechteinhabern werden die betroffenen Texte entfernt.
Herausgebertexte (Vorworte, Kommentare, Anmerkungen, Lesartenapparate) und Übersetzungen fehlen.

| Datei | Band | Gedichte |
|---|---|---|
| abulqosim-lohuti__kulliyot-1.jsonl | Абулқосим Лоҳутӣ, Куллиёт, ҷилди 1 (Душанбе 2010) | 398 |
| abulqosim-lohuti__ashori-muntakhab-ahtaroni-adab-41.jsonl | Абулқосим Лоҳутӣ, Ашъори мунтахаб (Ахтарони адаб 41, 2020) | 264 |

Jedes Gedicht steht einmal, in dem Band, aus dem sein Text stammt; ein Nachdruck im anderen Band steht unter `belege`.

Felder je Zeile: `id` (im Korpus), `band`, `seite` (PDF-Seite der e-Ausgabe), `titel`, `verfasser`, `rechte` (Status,
Begründung, Quelle), `belege` (weitere Drucke), `beitext` (Datums-, Orts- und Widmungszeilen, die der Band beim Gedicht
druckt; sie gehören nicht zum Verstext), `text`, `sha256`.

Quelle der e-Ausgaben: kitobkhon.net (Abruf 18.12.2026). Erzeugt mit `scripts/import/gemeinfrei_export.py` aus dem
geprüften Korpus. Beide Bände sind digital gesetzt (eingebettete tadschikische Schriften); ihr Text kommt aus der
Textschicht und ist nicht erkannt. Was an den Bänden geprüft wurde, steht in `data/import/BAENDE.md`.

Nicht mehr enthalten ist Ajnis Anthologie Намунаи адабиёти тоҷик: Sie ist eine Literaturgeschichte mit Gedichtzitaten
und kein Gedichtband. Zurückgestellt sind Ajnis Ашъори мунтахаб (1958) und Payravs Маҷмӯаи шеърҳо (1941) wegen zu
schlechter Scans (`data/import/gemeinfrei_2026-12-18/zurueckgestellt.json`).
