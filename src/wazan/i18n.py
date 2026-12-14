"""interface strings: english, deutsch, тоҷикӣ. tajik wording to be proofread."""
import math

import streamlit as st

SPRACHEN = {"en": "english", "de": "deutsch", "tg": "тоҷикӣ"}

T = {
    'nav_start': {'en': 'Start', 'de': 'Start', 'tg': 'Оғоз'},
    'nav_compare': {'en': 'Compare', 'de': 'Vergleich', 'tg': 'Муқоиса'},
    'nav_data': {'en': 'Data', 'de': 'Daten', 'tg': 'Маълумот'},
    'lang': {'en': 'Language', 'de': 'Sprache', 'tg': 'Забон'},
    'poems': {'en': 'poems', 'de': 'Gedichte', 'tg': 'шеър'},
    'authors': {'en': 'authors', 'de': 'Autor:innen', 'tg': 'муаллифон'},
    'works': {'en': 'works', 'de': 'Werke', 'tg': 'асарҳо'},
    'read': {'en': 'Counted by hand', 'de': 'Von Hand gezählt', 'tg': 'Дастӣ шумурда шуд'},
    'free_share': {'en': 'Free verse', 'de': 'Freier Vers', 'tg': 'Шеъри озод'},
    'intro': {'en': 'wazan (Persian/Tajik vazn, ‘measure’) serves to build a digital corpus of Tajik poetry. The tool divides input texts into single poems, including the recognition of titles, dedications and epigraphs, converts the Cyrillic input into a phonetic representation and computes syllable weights from it. At its core is an ʿarūż metrics that matches the syllable weights of each line against the basic measures and the derived forms current in Persian poetry. In addition it recognises qāfiya and radīf and derives the poetic form from them.\n\nEach poem is stored with author, work and year of publication; texts transmitted more than once are stored with all their versions. Works, authors and periods can thus be compared by form and metre as well as by word fields, word frequencies and lexical diversity.\n\nFree verse here denotes poems without an identifiable ʿarūż metre whose lines vary in length, and poems whose lines follow a measure but vary strongly in length or are interspersed with short lines (in the manner of šeʿr-i nimāʾī; free verse on a metrical basis). Rhyme and radīf play no part in this decision; the rules and thresholds are on the method page. The absence of regular patterns is not to be equated with metrical freedom; the boundary between freely set poems on a metrical basis and bound verse set in broken lines remains difficult.\n\nThe hand counts remain authoritative; the tool serves to check them and allows statements about quantities of text that can no longer be surveyed by hand. Poem texts remain local; only derived data is published.', 'de': 'wazan (pers./tadsch. vazn, ‚Maß‘) dient dem Aufbau eines digitalen Korpus tadschikischer Lyrik. Das Werkzeug trennt eingegebene Texte in Einzelgedichte, einschließlich der Erkennung von Titeln, Widmungen und Epigraphen, überführt die kyrillische Eingabe in eine phonetische Repräsentation und berechnet auf dieser Grundlage Silbengewichte. Im Kern steht eine ʿarūż-Metrik, die das Silbengewicht jeder Zeile gegen die Grundmaße und die in der persischen Lyrik gebräuchlichen abgeleiteten Formen abgleicht. Ergänzend erkennt es qāfiya und radīf und bestimmt daraus die Gedichtform.\n\nJedes Gedicht wird mit Autor:in, Werk und Erscheinungsjahr abgelegt, mehrfach überlieferte Texte mit ihren Fassungen. Werke, Autor:innen und Zeiträume lassen sich so nach Form und Metrum ebenso wie nach Wortfeldern, Worthäufigkeiten und lexikalischer Diversität vergleichen.\n\nAls freier Vers gelten Gedichte ohne identifizierbares ʿarūż-Metrum, deren Zeilen in der Länge wechseln, und Gedichte, deren Zeilen einem Maß folgen, in der Länge aber stark wechseln oder von Kurzzeilen durchsetzt sind (nach Art des šeʿr-i nimāʾī; freier Vers mit metrischer Grundlage). Reim und Radīf spielen für diese Entscheidung keine Rolle; Regeln und Schwellen stehen auf der Methodenseite. Die Abwesenheit regelmäßiger Muster ist dabei nicht mit metrischer Ungebundenheit gleichzusetzen; schwierig bleibt vor allem die Grenze zwischen frei gesetzten Gedichten auf metrischer Grundlage und gebundenen Versen in gebrochenem Satz.\n\nMaßgeblich bleiben die Zählungen von Hand; das Werkzeug dient ihrer Kontrolle und macht Aussagen über Textmengen möglich, die sich von Hand nicht mehr überblicken lassen. Die Gedichttexte verbleiben lokal; veröffentlicht werden nur die abgeleiteten Daten.', 'tg': 'wazan (форсӣ/тоҷикӣ вазн) барои сохтани корпуси рақамии шеъри тоҷикӣ хизмат мекунад. Абзор матнҳои воридшударо ба шеърҳои алоҳида ҷудо мекунад, аз ҷумла унвон, бахшиш ва эпиграфро муайян менамояд, матни кириллиро ба шакли фонетикӣ мегардонад ва дар асоси он вазни ҳиҷоҳоро ҳисоб мекунад. Асоси онро арӯз ташкил медиҳад, ки вазни ҳиҷоҳои ҳар мисраъро бо баҳрҳои асосӣ ва шаклҳои мушаххаси маъмул дар шеъри форсӣ муқоиса мекунад. Илова бар ин қофия ва радифро муайян карда, шакли шеърро аз онҳо мебарорад.\n\nҲар шеър бо муаллиф, асар ва соли нашр нигоҳ дошта мешавад; матнҳое, ки якчанд бор омадаанд, бо ҳамаи таҳрирҳояшон. Бо ҳамин асарҳо, муаллифон ва давраҳоро аз рӯи шакл ва вазн, инчунин аз рӯи майдонҳои луғавӣ, басомади калимаҳо ва гуногунии луғавӣ муқоиса кардан мумкин аст.\n\nШеъри озод шеърҳоеро меноманд, ки вазни муайяни арӯзӣ надоранд ва мисраъҳояшон аз ҷиҳати дарозӣ гуногунанд. Қофия ва радиф дар муайян кардани шеъри озод ба ҳисоб гирифта намешаванд. Шеърҳое, ки мисраъҳояшон ба вазн пайравӣ мекунанд, вале дарозиашон хеле фарқ мекунад (ба тарзи шеъри нимоӣ), ҳамчун шеъри озод бо асоси вазнӣ сабт мешаванд. Набудани намунаҳои мунтазам ба озодии вазнӣ баробар нест; марзи байни шеърҳои озодчопи дорои асоси вазнӣ ва байтҳои мавзуни шикастачоп душвор боқӣ мемонад.\n\nШумориши дастӣ меъёр боқӣ мемонад; абзор барои санҷиши он хизмат мекунад ва дар бораи ҳаҷми матнҳое, ки дастӣ фаро гирифтан ғайриимкон аст, хулоса баровардан имкон медиҳад. Матни шеърҳо дар ҳамин ҷо мемонад; танҳо маълумоти ҳосилшуда нашр мешавад.'},
    'status_identified': {'en': 'Metrical', 'de': 'Metrisch', 'tg': 'Вазндор'},
    'status_free_verse': {'en': 'Free verse', 'de': 'Freier Vers', 'tg': 'Шеъри озод'},
    'status_detection_failed': {'en': 'Bound, metre not found', 'de': 'Gebunden, Maß nicht gefunden', 'tg': 'Мавзун, вазн ёфт нашуд'},
    'src_reading': {'en': 'Read by hand', 'de': 'Von Hand gelesen', 'tg': 'Дастӣ хонда шуд'},
    'src_automatic': {'en': 'Computed', 'de': 'Errechnet', 'tg': 'Ҳисобшуда'},
    'rel_ueberarbeitung': {'en': 'Revision', 'de': 'Überarbeitung', 'tg': 'Таҳрир'},
    'rel_starke_ueberarbeitung': {'en': 'Heavy revision', 'de': 'Starke Überarbeitung', 'tg': 'Таҳрири ҷиддӣ'},
    'rel_neufassung': {'en': 'New version', 'de': 'Neufassung', 'tg': 'Таҳрири нав'},
    'decided': {'en': 'Decided by reading', 'de': 'Durch Lesung entschieden', 'tg': 'Бо хониш муайян'},
    'provisional': {'en': 'Provisional', 'de': 'Vorläufig', 'tg': 'Муваққатӣ'},
    'poem_input': {'en': 'Poem (Tajik Cyrillic)', 'de': 'Gedicht (tadschikisch-kyrillisch)', 'tg': 'Шеър (кириллии тоҷикӣ)'},
    'poem_pick': {'en': 'From the corpus', 'de': 'Aus dem Korpus', 'tg': 'Аз корпус'},
    'result': {'en': 'Result', 'de': 'Ergebnis', 'tg': 'Натиҷа'},
    'metre': {'en': 'Metre', 'de': 'Versmaß', 'tg': 'Вазн'},
    'status': {'en': 'Status', 'de': 'Einstufung', 'tg': 'Ҳолат'},
    'source': {'en': 'Source', 'de': 'Quelle', 'tg': 'Манбаъ'},
    'lines_in_metre': {'en': 'Lines in metre', 'de': 'Verse im Maß', 'tg': 'Мисраъҳо дар вазн'},
    'radif': {'en': 'Radīf', 'de': 'Radīf', 'tg': 'Радиф'},
    'scansion': {'en': 'Scansion', 'de': 'Skansion', 'tg': 'Тақтеъ'},
    'scansion_note': {'en': '— long \\ ∪ short \\ × free \\ ⏓ short or long. A line counts for a metre at 85 % agreement; it is then shown as read under that metre.', 'de': '— lang \\ ∪ kurz \\ × frei \\ ⏓ kurz oder lang. Ein Vers zählt für ein Maß ab 85 % Übereinstimmung und wird dann so gezeigt, wie er in diesem Maß gelesen wird.', 'tg': '— дароз \\ ∪ кӯтоҳ \\ × озод. Мисраъ аз 85 % мутобиқат ба вазн ҳисоб мешавад.'},
    'versions': {'en': 'Other versions', 'de': 'Andere Fassungen', 'tg': 'Таҳрирҳои дигар'},
    'author': {'en': 'Author', 'de': 'Autor:in', 'tg': 'Муаллиф'},
    'work': {'en': 'Work', 'de': 'Werk', 'tg': 'Асар'},
    'year': {'en': 'Year', 'de': 'Jahr', 'tg': 'Сол'},
    'timeline': {'en': 'Free verse by year', 'de': 'Freier Vers nach Jahren', 'tg': 'Шеъри озод аз рӯи сол'},
    'metres': {'en': 'Metres', 'de': 'Versmaße', 'tg': 'Вазнҳо'},
    'forms': {'en': 'Status', 'de': 'Einstufung', 'tg': 'Ҳолат'},
    'share_free_pct': {'en': 'Free verse in %', 'de': 'Freier Vers in %', 'tg': 'Шеъри озод бо %'},
    'empty': {'en': 'The corpus is empty.', 'de': 'Das Korpus ist leer.', 'tg': 'Корпус холист.'},
    'local_note': {'en': 'Texts are shown here only and never exported.', 'de': 'Texte werden nur hier angezeigt und nie exportiert.', 'tg': 'Матнҳо танҳо дар ин ҷо нишон дода мешаванд ва содир намешаванд.'},
    'exp_public': {'en': 'Public data', 'de': 'Öffentliche Daten', 'tg': 'Маълумоти оммавӣ'},
    'exp_public_txt': {'en': 'Derived data per poem: hash (SHA-256), incipit, work, year, metre, form, rhyme, counts. The file contains no poem texts and is intended for publication (CC BY 4.0).', 'de': 'Abgeleitete Daten je Gedicht: Prüfsumme (SHA-256), Incipit, Werk, Jahr, Metrum, Form, Reim, Zählungen. Die Datei enthält keine Gedichttexte und ist zur Veröffentlichung bestimmt (CC BY 4.0).', 'tg': 'Маълумоти ҳосилшуда барои ҳар шеър: ҳаш (SHA-256), мисраи аввал, асар, сол, вазн, шакл, қофия, шумор. Файл матни шеър надорад ва барои нашр пешбинӣ шудааст (CC BY 4.0).'},
    'exp_private': {'en': 'Full backup', 'de': 'Vollständige Sicherung', 'tg': 'Нусхаи пурра'},
    'exp_private_txt': {'en': 'Complete research state including the poem texts. To be shared only within the research group (cf. § 60d UrhG).', 'de': 'Vollständiger Forschungsstand einschließlich der Gedichttexte. Weitergabe nur innerhalb der Forschungsgruppe (vgl. § 60d UrhG).', 'tg': 'Ҳолати пурраи тадқиқот бо матни шеърҳо. Танҳо дар доираи гурӯҳи тадқиқотӣ супорида мешавад (ниг. § 60d UrhG).'},
    'make': {'en': 'Create', 'de': 'Erzeugen', 'tg': 'Сохтан'},
    'download': {'en': 'Download', 'de': 'Herunterladen', 'tg': 'Боргирӣ'},
    'restore': {'en': 'Restore a backup', 'de': 'Sicherung einspielen', 'tg': 'Барқарор кардан'},
    'done': {'en': 'Done', 'de': 'Fertig', 'tg': 'Тайёр'},
    'profiles': {'en': 'Profiles', 'de': 'Profile', 'tg': 'Тавсиф'},
    'two_groups': {'en': 'Two groups', 'de': 'Zwei Gruppen', 'tg': 'Ду гурӯҳ'},
    'word_fields': {'en': 'Word fields', 'de': 'Wortfelder', 'tg': 'Майдонҳои луғавӣ'},
    'group_by': {'en': 'Group by', 'de': 'Gruppieren nach', 'tg': 'Гурӯҳбандӣ аз рӯи'},
    'few': {'en': 'Fewer than 5 poems in a group. Figures only, no test.', 'de': 'Weniger als 5 Gedichte in einer Gruppe. Nur Zahlen, kein Test.', 'tg': 'Дар гурӯҳ камтар аз 5 шеър. Танҳо рақамҳо, бе санҷиш.'},
    'cohen': {'en': "Cohen's d: 0.2 small \\ 0.5 medium \\ 0.8 large.", 'de': 'Cohens d: 0,2 klein \\ 0,5 mittel \\ 0,8 groß.', 'tg': 'd-и Коэн: 0,2 хурд \\ 0,5 миёна \\ 0,8 калон.'},
    'wf_txt': {'en': 'A word field is a list of words. Counted: base form and inflected forms, without title and dedication. No theme is assigned. A search is a field with one word.', 'de': 'Ein Wortfeld ist eine Liste von Wörtern. Gezählt werden Grundform und gebeugte Formen, ohne Titel und Widmung. Es wird kein Thema zugewiesen. Eine Suche ist ein Feld mit einem Wort.', 'tg': 'Майдони луғавӣ рӯйхати калимаҳост. Шакли асосӣ ва шаклҳои тасрифӣ, бе унвон ва бахшиш, ҳисоб мешаванд. Мавзӯъ таъин намешавад. Ҷустуҷӯ майдони як калима аст.'},
    'fields': {'en': 'Fields', 'de': 'Felder', 'tg': 'Майдонҳо'},
    'search': {'en': 'Search (comma between words)', 'de': 'Suche (Komma zwischen Wörtern)', 'tg': 'Ҷустуҷӯ (бо вергул)'},
    'edit_field': {'en': 'Edit or add a field', 'de': 'Feld bearbeiten oder anlegen', 'tg': 'Тағйир ё илова кардани майдон'},
    'new_field': {'en': 'New field', 'de': 'Neues Feld', 'tg': 'Майдони нав'},
    'name': {'en': 'Name', 'de': 'Name', 'tg': 'Ном'},
    'words': {'en': 'Words, one per line', 'de': 'Wörter, eins pro Zeile', 'tg': 'Калимаҳо, ҳар сатр як калима'},
    'save': {'en': 'Save', 'de': 'Speichern', 'tg': 'Нигоҳ доштан'},
    'hits': {'en': 'hits', 'de': 'Treffer', 'tg': 'мавридҳо'},
    'every_hit': {'en': 'Every hit', 'de': 'Alle Treffer', 'tg': 'Ҳамаи мавридҳо'},
    'versions_txt': {'en': 'Texts that reappear in another work in changed form. They stay separate poems. Which texts belong together follows the hand-made concordance.', 'de': 'Texte, die in einem anderen Werk verändert wiederkehren. Sie bleiben eigene Gedichte. Was zusammengehört, folgt der Konkordanz von Hand.', 'tg': 'Матнҳое, ки дар асари дигар бо тағйир такрор мешаванд. Онҳо шеърҳои алоҳида мемонанд. Мансубият аз рӯи конкордансияи дастӣ муайян шудааст.'},
    'matching': {'en': 'same words', 'de': 'gleiche Wörter', 'tg': 'калимаҳои якхела'},
    'relation': {'en': 'Relation', 'de': 'Beziehung', 'tg': 'Робита'},
    'line_by_line': {'en': 'Line by line', 'de': 'Vers für Vers', 'tg': 'Мисраъ ба мисраъ'},
    'imp_txt': {'en': 'A .txt (UTF-8) or .pdf file. Poems are separated at lines of ***** or ----- or at two blank lines.', 'de': 'Eine .txt-Datei (UTF-8) oder .pdf. Gedichte werden an Zeilen aus ***** oder ----- oder an zwei Leerzeilen getrennt.', 'tg': 'Файли .txt (UTF-8) ё .pdf. Шеърҳо бо сатрҳои ***** ё ----- ё бо ду сатри холӣ ҷудо мешаванд.'},
    'file': {'en': 'File', 'de': 'Datei', 'tg': 'Файл'},
    'pub_year': {'en': 'Year of publication', 'de': 'Erscheinungsjahr', 'tg': 'Соли нашр'},
    'comp_year': {'en': 'Year of writing (if known)', 'de': 'Entstehungsjahr (falls bekannt)', 'tg': 'Соли эҷод (агар маълум)'},
    'source_type': {'en': 'Kind of source', 'de': 'Art der Quelle', 'tg': 'Навъи манбаъ'},
    'draft': {'en': 'Draft', 'de': 'Entwurf', 'tg': 'Сиёҳнавис'},
    'analyse_save': {'en': 'Analyse and add', 'de': 'Analysieren und aufnehmen', 'tg': 'Таҳлил ва илова'},
    'added': {'en': 'added', 'de': 'aufgenommen', 'tg': 'илова шуд'},
    'src_human': {'en': 'Counted by hand', 'de': 'Von Hand gezählt', 'tg': 'Дастӣ шумурда шуд'},
    'src_llm': {'en': 'Machine reading (Claude, unchecked)', 'de': 'Maschinell gelesen (Claude, ungeprüft)', 'tg': 'Хониши мошинӣ (Claude, санҷиданашуда)'},
    'nav_library': {'en': 'Library', 'de': 'Bibliothek', 'tg': 'Китобхона'},
    'nav_review': {'en': 'Review', 'de': 'Prüfen', 'tg': 'Санҷиш'},
    'nav_help': {'en': 'Guide and method', 'de': 'Anleitung und Methode', 'tg': 'Дастур ва усул'},
    'tab_guide': {'en': 'Guide', 'de': 'Anleitung', 'tg': 'Дастур'},
    'tab_background': {'en': 'Background', 'de': 'Hintergrund', 'tg': 'Заминаи кор'},
    'tab_method': {'en': 'Method', 'de': 'Methode', 'tg': 'Усул'},
    'tab_file': {'en': 'Add a file', 'de': 'Datei aufnehmen', 'tg': 'Илова кардани файл'},
    'tab_paste': {'en': 'Analyse a text', 'de': 'Text analysieren', 'tg': 'Таҳлили матн'},
    'poems_found': {'en': 'poems found.', 'de': 'Gedichte erkannt.', 'tg': 'шеър ёфт шуд.'},
    'show_titles': {'en': 'Titles', 'de': 'Titel', 'tg': 'Унвонҳо'},
    'publisher': {'en': 'Publisher', 'de': 'Verlag', 'tg': 'Нашриёт'},
    'st_printed': {'en': 'Printed volume', 'de': 'Gedruckter Band', 'tg': 'Китоби чопӣ'},
    'st_periodical': {'en': 'Periodical', 'de': 'Zeitschrift, Zeitung', 'tg': 'Нашрияи даврӣ'},
    'st_samizdat': {'en': 'Samizdat', 'de': 'Samisdat', 'tg': 'Самиздат'},
    'st_manuscript': {'en': 'Manuscript', 'de': 'Manuskript', 'tg': 'Дастнавис'},
    'st_online': {'en': 'Online', 'de': 'Online', 'tg': 'Онлайн'},
    'st_oral': {'en': 'Oral, recording', 'de': 'Mündlich, Aufnahme', 'tg': 'Шифоҳӣ, сабт'},
    'st_unknown': {'en': 'Unknown', 'de': 'Unbekannt', 'tg': 'Номаълум'},
    'not_added': {'en': 'texts could not be analysed and were not added:', 'de': 'Texte ließen sich nicht analysieren und wurden nicht aufgenommen:', 'tg': 'матн таҳлил нашуд ва илова нагардид:'},
    'not_saved': {'en': 'Not saved.', 'de': 'Nicht gespeichert.', 'tg': 'Нигоҳ дошта нашуд.'},
    'search_title': {'en': 'Title or first line', 'de': 'Titel oder erster Vers', 'tg': 'Унвон ё мисраи аввал'},
    'pick_row': {'en': 'select a row for the analysis', 'de': 'Zeile anklicken für die Analyse', 'tg': 'барои таҳлил сатрро интихоб кунед'},
    'title': {'en': 'Title', 'de': 'Titel', 'tg': 'Унвон'},
    'certainty': {'en': 'Certainty', 'de': 'Sicherheit', 'tg': 'Эътимод'},
    'cert_low': {'en': 'low', 'de': 'gering', 'tg': 'паст'},
    'cert_mid': {'en': 'medium', 'de': 'mittel', 'tg': 'миёна'},
    'cert_high': {'en': 'high', 'de': 'hoch', 'tg': 'баланд'},
    'computed_was': {'en': 'Computed', 'de': 'Errechnet', 'tg': 'Ҳисобшуда'},
    'hand_reading': {'en': 'Reading by hand', 'de': 'Lesung von Hand', 'tg': 'Хониши дастӣ'},
    'initials': {'en': 'Initials', 'de': 'Kürzel', 'tg': 'Ихтисор'},
    'lab_bound': {'en': 'Bound, metre not determined', 'de': 'Gebunden, Maß nicht bestimmt', 'tg': 'Мавзун, вазн муайян нашуд'},
    'lab_unclear': {'en': 'Unclear', 'de': 'Unklar', 'tg': 'Номуайян'},
    'review_txt': {'en': 'Computed statuses, lowest certainty first. A reading by hand outranks the computation.', 'de': 'Errechnete Einstufungen, beginnend mit der geringsten Sicherheit. Eine Lesung von Hand geht der Rechnung vor.', 'tg': 'Ҳолатҳои ҳисобшуда, аз камтарин эътимод. Хониши дастӣ аз ҳисоб болотар аст.'},
    'incl_llm': {'en': 'Include machine readings', 'de': 'Maschinelle Lesungen einbeziehen', 'tg': 'Бо хониши мошинӣ'},
    'open_poems': {'en': 'poems without a reading by hand', 'de': 'Gedichte ohne Lesung von Hand', 'tg': 'шеър бе хониши дастӣ'},
    'poem': {'en': 'Poem', 'de': 'Gedicht', 'tg': 'Шеър'},
    'restore_now': {'en': 'Restore', 'de': 'Einspielen', 'tg': 'Барқарор кардан'},
    'overview': {'en': 'Overview', 'de': 'Überblick', 'tg': 'Шарҳ'},
    'others': {'en': 'Contributions of others', 'de': 'Beiträge anderer', 'tg': 'Саҳми дигарон'},
    'others_txt': {'en': 'Poem texts stay on the computer they were entered on; what others add does not appear here by itself. Only readings and derived data (without texts) are shared, through the repository: once a contribution has been accepted there, `git pull` brings it into your copy and the app takes it into account at the next start. The research group exchanges the full state including texts as a backup (above).', 'de': 'Gedichttexte bleiben auf dem Rechner, auf dem sie eingegeben wurden; was andere aufnehmen, erscheint hier nicht von selbst. Geteilt werden nur Lesungen und abgeleitete Daten (ohne Texte), und zwar über das Repository: Ist ein Beitrag dort aufgenommen, holt `git pull` ihn in die eigene Kopie, und die App berücksichtigt ihn beim nächsten Start. Den vollständigen Stand einschließlich der Texte tauscht die Forschungsgruppe als Sicherung aus (oben).', 'tg': 'Матни шеърҳо дар компютере мемонад, ки дар он ворид шудаанд; иловаҳои дигарон худ ба худ дар ин ҷо пайдо намешаванд. Танҳо хонишҳо ва маълумоти ҳосилшуда (бе матн) тавассути репозиторий мубодила мешаванд: пас аз қабул шудан дар он ҷо, `git pull` онро ба нусхаи шумо меорад. Ҳолати пурраро бо матнҳо гурӯҳи тадқиқотӣ ҳамчун нусха мубодила мекунад (дар боло).'},
    'all': {'en': 'All', 'de': 'Alle', 'tg': 'Ҳама'},
    'with_hand': {'en': 'with a reading by hand', 'de': 'mit Lesung von Hand', 'tg': 'бо хониши дастӣ'},
    'scan_expert': {'en': 'Scansion by hand (for specialists)', 'de': 'Skansion von Hand (für Fachleute)', 'tg': 'Тақтеъи дастӣ (барои мутахассисон)'},
    'scan_expert_txt': {'en': 'Confirm or correct the computed scansion of each line: — or L long, ∪ or S short, × free. Saved lines serve as reference for measuring the scansion line by line (scripts/pruefung/skansion_pruefen.py). Only a checksum of the line is stored, not its text.', 'de': 'Die errechnete Skansion jedes Verses bestätigen oder berichtigen: — oder L lang, ∪ oder S kurz, × frei. Gespeicherte Verse dienen als Maßstab, an dem die Skansion Vers für Vers gemessen wird (scripts/pruefung/skansion_pruefen.py). Gespeichert wird nur eine Prüfsumme des Verses, nicht sein Text.', 'tg': 'Тақтеъи ҳисобшудаи ҳар мисраъро тасдиқ ё ислоҳ кунед: — ё L дароз, ∪ ё S кӯтоҳ, × озод. Мисраъҳои нигоҳдошта ҳамчун меъёр барои санҷиши тақтеъ хизмат мекунанд. Танҳо ҳаши мисраъ нигоҳ дошта мешавад.'},
    'update_available': {'en': 'wazan {tag} is available. Nothing changes until you update; your corpus and readings stay as they are.', 'de': 'wazan {tag} ist verfügbar. Bis du aktualisierst, ändert sich nichts; Korpus und Lesungen bleiben, wie sie sind.', 'tg': 'wazan {tag} дастрас аст. То шумо навсозӣ накунед, ҳеҷ чиз тағйир намеёбад; корпус ва хонишҳо бетағйир мемонанд.'},
    'update_now': {'en': 'Update to {tag}', 'de': 'Auf {tag} aktualisieren', 'tg': 'Навсозӣ ба версияи {tag}'},
    'update_done': {'en': 'Updated to {tag}. Close wazan and start it again.', 'de': 'Auf {tag} aktualisiert. wazan schließen und neu starten.', 'tg': 'wazan ба {tag} навсозӣ шуд. Онро пӯшед ва аз нав кушоед.'},
    'update_failed': {'en': 'The update could not be applied; see the console. wazan goes on with the installed version.', 'de': 'Die Aktualisierung ließ sich nicht anwenden (siehe Konsole). wazan läuft mit der installierten Version weiter.', 'tg': 'Навсозӣ анҷом наёфт (ниг. консол); wazan бо версияи ҳозира кор мекунад.'},
    'lines_saved': {'en': 'lines saved.', 'de': 'Verse gespeichert.', 'tg': 'мисраъ нигоҳ дошта шуд.'},
    'choose_file': {'en': 'Choose a file', 'de': 'Datei wählen', 'tg': 'Интихоби файл'},
    'nr': {'en': 'No.', 'de': 'Nr.', 'tg': '№'},
    'line': {'en': 'Line', 'de': 'Vers', 'tg': 'Мисраъ'},
    'feature': {'en': 'Quantity', 'de': 'Größe', 'tg': 'Бузургӣ'},
    'mean_values': {'en': 'Means per poem.', 'de': 'Mittelwerte je Gedicht.', 'tg': 'Қиматҳои миёна барои ҳар шеър.'},
    'group_a': {'en': 'Group A', 'de': 'Gruppe A', 'tg': 'Гурӯҳи А'},
    'group_b': {'en': 'Group B', 'de': 'Gruppe B', 'tg': 'Гурӯҳи Б'},
    'basic_measure': {'en': 'Basic measure', 'de': 'Grundmaß', 'tg': 'Баҳр'},
    'pattern': {'en': 'Pattern', 'de': 'Muster', 'tg': 'Намуна'},
    'syllables': {'en': 'Syllables', 'de': 'Silben', 'tg': 'Ҳиҷоҳо'},
    'rubai_patterns': {'en': 'rubāʿī patterns in addition', 'de': 'rubāʿī-Muster zusätzlich', 'tg': 'намунаи рубоӣ илова бар ин'},
    'f_lines': {'en': 'Lines', 'de': 'Verse', 'tg': 'Мисраъҳо'},
    'f_words': {'en': 'Words', 'de': 'Wörter', 'tg': 'Калимаҳо'},
    'f_unique_words': {'en': 'Different words', 'de': 'Verschiedene Wörter', 'tg': 'Калимаҳои гуногун'},
    'f_mtld': {'en': 'MTLD', 'de': 'MTLD', 'tg': 'MTLD'},
    'f_syllables_mean': {'en': 'Syllables per line, mean', 'de': 'Silben je Vers, Mittel', 'tg': 'Ҳиҷо дар мисраъ, миёна'},
    'f_syllables_variance': {'en': 'Syllables per line, variance', 'de': 'Silben je Vers, Varianz', 'tg': 'Ҳиҷо дар мисраъ, дисперсия'},
    'f_line_length_min': {'en': 'Shortest line (syllables)', 'de': 'Kürzester Vers (Silben)', 'tg': 'Мисраи кӯтоҳтарин (ҳиҷо)'},
    'f_line_length_max': {'en': 'Longest line (syllables)', 'de': 'Längster Vers (Silben)', 'tg': 'Мисраи дарозтарин (ҳиҷо)'},
    'f_enjambment_score': {'en': 'Enjambment', 'de': 'Enjambement', 'tg': 'Анжамбеман'},
    'f_line_variation_score': {'en': 'Variation of line length', 'de': 'Schwankung der Verslänge', 'tg': 'Тағйирёбии дарозии мисраъ'},
}


def sprache() -> str:
    return st.session_state.get("lang", "de")


def t(key: str) -> str:
    e = T.get(key)
    if not e:
        return key
    return e.get(sprache()) or e["en"]


def fehlt(x) -> bool:
    """True for None and for not-a-number."""
    return x is None or (isinstance(x, float) and math.isnan(x))


def zahl(x, stellen: int = 2) -> str:
    """Number with the decimal sign of the interface language; '—' if missing."""
    if fehlt(x):
        return "—"
    s = f"{x:.{stellen}f}"
    return s if sprache() == "en" else s.replace(".", ",")


def prozent(x, stellen: int = 0) -> str:
    """Share 0..1 as per cent, e.g. '83 %' (with a no-break space, as in the method texts)."""
    if fehlt(x):
        return "—"
    return zahl(x * 100, stellen) + "\u00a0%"
