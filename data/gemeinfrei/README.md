# Gemeinfreie Gedichte

Volltexte von Dichtern, deren Tod vor 1976 belegt ist. Tadschikistan schützt Werke bis 50 Jahre nach dem Tod;
diese Texte sind daher gemeinfrei (siehe LICENSE-DATA.md). Aufgenommen ist nur, wer nachweislich vor 1976
gestorben ist: Das Todesjahr ist bekannt, Ajni nennt 1926 den Tod, oder der Dichter wäre 1976 über 100 Jahre alt
gewesen. Herausgebertexte (Vorworte, Kommentare, Anmerkungen, Lesartenapparate) und Übersetzungen fehlen.

| Datei | Band | Gedichte |
|---|---|---|
| abulqosim-lohuti__kulliyot-1.jsonl | Абулқосим Лоҳутӣ, Куллиёт, ҷилди 1 (Душанбе 2010) | 407 |
| abulqosim-lohuti__ashori-muntakhab-ahtaroni-adab-41.jsonl | Абулқосим Лоҳутӣ, Ашъори мунтахаб (Ахтарони адаб 41, 2020) | 491 |
| sadriddin-ayni__namunai-adabiyoti-tojik.jsonl | Садриддин Айнӣ (Hg.), Намунаи адабиёти тоҷик (1926; Ausgabe Душанбе 2010) | 662 |

Felder je Zeile: `band`, `nr`, `seite` (PDF-Seite der e-Ausgabe), `titel`, `verfasser` (ein Name je Dichter,
`namuna_namen.tsv`), `verfasser_wie_gedruckt` (wo der Band ihn anders schreibt), `rechte`
(Status, Begründung, Quelle), `nachdruck_von` (dasselbe Gedicht in einem früheren Band),
`text`, `sha256`.

Quelle der e-Ausgaben: kitobkhon.net (Abruf 18.12.2026). Erzeugt mit `scripts/import/gemeinfrei_export.py`; die
Trennung ist in `data/import/gemeinfrei_2026-12-18/` nachvollziehbar. In der Намуна wurden 50 Gedichte von
Dichtern ohne belegten Tod vor 1976 ausgeschlossen (`namuna_dichter_todesjahre.tsv`).

Im Korpus ist jeder Band EIN Werk, auch die Намуна (Herausgeber Ajni); jedes Gedicht trägt seinen eigenen Verfasser.

Texterkennung: Die drei Bände sind digital gesetzt (Word/Distiller, eingebettete tadschikische Schriften); ihr Text
kommt aus der Textschicht und ist nicht erkannt.

Zurückgestellt (`data/import/gemeinfrei_2026-12-18/zurueckgestellt.json`): Ajnis Ашъори мунтахаб (1958) und Payravs
Маҷмӯаи шеърҳо (1941) samt Anhang. Diese Scans haben keine Textschicht und Seitenbilder von nur etwa 96 ppi; auch nach
Nachkorrektur blieben zu viele Lesefehler (Ajni etwa einer auf drei Verse, Payrav mindestens 5 in 30 zufälligen
Versen). Sie kommen dazu, sobald bessere Scans vorliegen. Gedichte von Ajni und Payrav aus der Намуна sind enthalten.

Bekannte Grenzen: In der Намуна kann ein Gedicht, das Ajni im Abschnitt eines Dichters von einem anderen zitiert,
noch dem Dichter des Abschnitts zugeschrieben sein.
