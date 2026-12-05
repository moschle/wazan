"""interface strings: english, deutsch, тоҷикӣ. tajik wording to be proofread."""
import streamlit as st

SPRACHEN = {"en": "english", "de": "deutsch", "tg": "тоҷикӣ"}

T = {
    "untertitel": {"en": "tajik poetry \\ metre and corpus", "de": "tadschikische lyrik \\ versmaß und korpus",
                   "tg": "шеъри тоҷикӣ \\ вазн ва корпус"},
    "nav_start": {"en": "start", "de": "start", "tg": "оғоз"},
    "nav_poem": {"en": "poem", "de": "gedicht", "tg": "шеър"},
    "nav_corpus": {"en": "corpus", "de": "korpus", "tg": "корпус"},
    "nav_compare": {"en": "compare", "de": "vergleich", "tg": "муқоиса"},
    "nav_method": {"en": "method", "de": "methode", "tg": "усул"},
    "nav_data": {"en": "data", "de": "daten", "tg": "маълумот"},
    "nav_import": {"en": "add poems", "de": "gedichte hinzufügen", "tg": "илова кардани шеър"},
    "lang": {"en": "language", "de": "sprache", "tg": "забон"},
    "poems": {"en": "poems", "de": "gedichte", "tg": "шеър"},
    "authors": {"en": "authors", "de": "autor:innen", "tg": "муаллифон"},
    "works": {"en": "works", "de": "werke", "tg": "асарҳо"},
    "read": {"en": "read by hand", "de": "von hand gelesen", "tg": "дастӣ хонда шуд"},
    "free_share": {"en": "free verse", "de": "freier vers", "tg": "шеъри озод"},
    "intro": {
        "en": "wazan reads tajik poems for metre. for each poem it records whether it follows an ʿarūż metre "
              "or is free verse, which metre and form it has, its rhyme and radīf, and its vocabulary. "
              "poem texts stay on this computer. only derived data is shared.",
        "de": "wazan liest tadschikische gedichte auf ihr versmaß. für jedes gedicht hält es fest, ob es einem "
              "ʿarūż-metrum folgt oder freier vers ist, welches maß und welche form es hat, reim und radīf "
              "und den wortschatz. die gedichttexte bleiben auf diesem rechner. geteilt werden nur abgeleitete daten.",
        "tg": "wazan шеърҳои тоҷикиро аз рӯи вазн мехонад. барои ҳар шеър қайд мекунад, ки он ба вазни аруз "
              "пайравӣ мекунад ё шеъри озод аст, кадом вазн ва шакл, қофия ва радиф дорад ва луғати он чист. "
              "матни шеърҳо дар ҳамин компютер мемонад. танҳо маълумоти ҳосилшуда мубодила мешавад."},
    "status_identified": {"en": "metrical", "de": "metrisch", "tg": "вазндор"},
    "status_free_verse": {"en": "free verse", "de": "freier vers", "tg": "шеъри озод"},
    "status_detection_failed": {"en": "bound, metre not found", "de": "gebunden, maß nicht gefunden",
                                "tg": "мавзун, вазн ёфт нашуд"},
    "src_reading": {"en": "read by hand", "de": "von hand gelesen", "tg": "дастӣ хонда шуд"},
    "src_automatic": {"en": "computed", "de": "errechnet", "tg": "ҳисобшуда"},
    "rel_ueberarbeitung": {"en": "revision", "de": "überarbeitung", "tg": "таҳрир"},
    "rel_starke_ueberarbeitung": {"en": "heavy revision", "de": "starke überarbeitung", "tg": "таҳрири ҷиддӣ"},
    "rel_neufassung": {"en": "new version", "de": "neufassung", "tg": "таҳрири нав"},
    "decided": {"en": "decided by reading", "de": "durch lesung entschieden", "tg": "бо хониш муайян"},
    "provisional": {"en": "provisional", "de": "vorläufig", "tg": "муваққатӣ"},
    "poem_input": {"en": "poem (tajik cyrillic)", "de": "gedicht (tadschikisch-kyrillisch)", "tg": "шеър (кириллии тоҷикӣ)"},
    "poem_pick": {"en": "from the corpus", "de": "aus dem korpus", "tg": "аз корпус"},
    "result": {"en": "result", "de": "ergebnis", "tg": "натиҷа"},
    "metre": {"en": "metre", "de": "versmaß", "tg": "вазн"},
    "status": {"en": "status", "de": "einstufung", "tg": "ҳолат"},
    "source": {"en": "source", "de": "quelle", "tg": "манбаъ"},
    "lines_in_metre": {"en": "lines in metre", "de": "verse im maß", "tg": "мисраъҳо дар вазн"},
    "radif": {"en": "radīf", "de": "radīf", "tg": "радиф"},
    "scansion": {"en": "scansion", "de": "skansion", "tg": "тақтеъ"},
    "scansion_note": {"en": "— long \\ ∪ short \\ × free. a line counts for a metre at 85 % agreement.",
                      "de": "— lang \\ ∪ kurz \\ × frei. ein vers zählt für ein maß ab 85 % übereinstimmung.",
                      "tg": "— дароз \\ ∪ кӯтоҳ \\ × озод. мисраъ аз 85 % мутобиқат ба вазн ҳисоб мешавад."},
    "versions": {"en": "other versions", "de": "andere fassungen", "tg": "таҳрирҳои дигар"},
    "filter": {"en": "filter", "de": "filter", "tg": "филтр"},
    "author": {"en": "author", "de": "autor:in", "tg": "муаллиф"},
    "work": {"en": "work", "de": "werk", "tg": "асар"},
    "year": {"en": "year", "de": "jahr", "tg": "сол"},
    "timeline": {"en": "free verse by year", "de": "freier vers nach jahren", "tg": "шеъри озод аз рӯи сол"},
    "metres": {"en": "metres", "de": "versmaße", "tg": "вазнҳо"},
    "forms": {"en": "status", "de": "einstufung", "tg": "ҳолат"},
    "list": {"en": "poems", "de": "gedichte", "tg": "шеърҳо"},
    "share_free_pct": {"en": "free verse in %", "de": "freier vers in %", "tg": "шеъри озод бо %"},
    "empty": {"en": "the corpus is empty.", "de": "das korpus ist leer.", "tg": "корпус холист."},
    "local_note": {"en": "texts are shown here only and never exported.",
                   "de": "texte werden nur hier angezeigt und nie exportiert.",
                   "tg": "матнҳо танҳо дар ин ҷо нишон дода мешаванд ва содир намешаванд."},
    # data
    "exp_public": {"en": "public data", "de": "öffentliche daten", "tg": "маълумоти оммавӣ"},
    "exp_public_txt": {"en": "one row per poem: text hash, first line, work, metre, form, rhyme, counts. no poem texts. "
                                "this file can go to github and zenodo.",
                       "de": "eine zeile je gedicht: prüfsumme, erste zeile, werk, versmaß, form, reim, zählungen. "
                             "keine gedichttexte. diese datei darf auf github und zenodo.",
                       "tg": "барои ҳар шеър як сатр: ҳаш, мисраи аввал, асар, вазн, шакл, қофия, шумор. "
                             "бе матни шеър. ин файлро ба github ва zenodo гузоштан мумкин аст."},
    "exp_private": {"en": "full backup", "de": "vollständige sicherung", "tg": "нусхаи пурра"},
    "exp_private_txt": {"en": "everything, including the poem texts. keep it on this computer or within the research group.",
                        "de": "alles, auch die gedichttexte. auf diesem rechner oder in der forschungsgruppe behalten.",
                        "tg": "ҳамааш, бо матни шеърҳо. дар ҳамин компютер ё дар гурӯҳи тадқиқотӣ нигоҳ доред."},
    "make": {"en": "create", "de": "erzeugen", "tg": "сохтан"},
    "download": {"en": "download", "de": "herunterladen", "tg": "боргирӣ"},
    "restore": {"en": "restore a backup", "de": "sicherung einspielen", "tg": "барқарор кардан"},
    "done": {"en": "done", "de": "fertig", "tg": "тайёр"},
    # compare
    "profiles": {"en": "profiles", "de": "profile", "tg": "тавсиф"},
    "two_groups": {"en": "two groups", "de": "zwei gruppen", "tg": "ду гурӯҳ"},
    "word_fields": {"en": "word fields", "de": "wortfelder", "tg": "майдонҳои луғавӣ"},
    "group_by": {"en": "group by", "de": "gruppieren nach", "tg": "гурӯҳбандӣ аз рӯи"},
    "few": {"en": "fewer than 5 poems in a group. figures only, no test.",
            "de": "weniger als 5 gedichte in einer gruppe. nur zahlen, kein test.",
            "tg": "дар гурӯҳ камтар аз 5 шеър. танҳо рақамҳо, бе санҷиш."},
    "cohen": {"en": "cohen's d: 0.2 small \\ 0.5 medium \\ 0.8 large.",
              "de": "cohens d: 0,2 klein \\ 0,5 mittel \\ 0,8 groß.",
              "tg": "d-и коэн: 0,2 хурд \\ 0,5 миёна \\ 0,8 калон."},
    "wf_txt": {"en": "a word field is a list of words. counted: base form and inflected forms, without title and dedication. "
                     "no theme is assigned. a search is a field with one word.",
               "de": "ein wortfeld ist eine liste von wörtern. gezählt werden grundform und gebeugte formen, ohne titel und widmung. "
                     "es wird kein thema zugewiesen. eine suche ist ein feld mit einem wort.",
               "tg": "майдони луғавӣ рӯйхати калимаҳост. шакли асосӣ ва шаклҳои тасрифӣ, бе унвон ва бахшиш, ҳисоб мешаванд. "
                     "мавзӯъ таъин намешавад. ҷустуҷӯ майдони як калима аст."},
    "fields": {"en": "fields", "de": "felder", "tg": "майдонҳо"},
    "search": {"en": "search (comma between words)", "de": "suche (komma zwischen wörtern)", "tg": "ҷустуҷӯ (бо вергул)"},
    "edit_field": {"en": "edit or add a field", "de": "feld bearbeiten oder anlegen", "tg": "тағйир ё илова кардани майдон"},
    "new_field": {"en": "new field", "de": "neues feld", "tg": "майдони нав"},
    "name": {"en": "name", "de": "name", "tg": "ном"},
    "words": {"en": "words, one per line", "de": "wörter, eins pro zeile", "tg": "калимаҳо, ҳар сатр як калима"},
    "save": {"en": "save", "de": "speichern", "tg": "нигоҳ доштан"},
    "hits": {"en": "hits", "de": "treffer", "tg": "мавридҳо"},
    "every_hit": {"en": "every hit", "de": "alle treffer", "tg": "ҳамаи мавридҳо"},
    "versions_txt": {"en": "texts that reappear in another work in changed form. they stay separate poems. "
                           "which texts belong together follows the hand-made concordance.",
                     "de": "texte, die in einem anderen werk verändert wiederkehren. sie bleiben eigene gedichte. "
                           "was zusammengehört, folgt der konkordanz von hand.",
                     "tg": "матнҳое, ки дар асари дигар бо тағйир такрор мешаванд. онҳо шеърҳои алоҳида мемонанд. "
                           "мансубият аз рӯи конкордансияи дастӣ муайян шудааст."},
    "matching": {"en": "same words", "de": "gleiche wörter", "tg": "калимаҳои якхела"},
    "relation": {"en": "relation", "de": "beziehung", "tg": "робита"},
    "line_by_line": {"en": "line by line", "de": "vers für vers", "tg": "мисраъ ба мисраъ"},
    # import
    "imp_txt": {"en": "a .txt file in utf-8. poems separated by a line with *****. author and work are required.",
                "de": "eine .txt-datei in utf-8. gedichte getrennt durch eine zeile mit *****. autor:in und werk sind pflicht.",
                "tg": "файли .txt дар utf-8. шеърҳо бо сатри ***** ҷудо мешаванд. муаллиф ва асар ҳатмист."},
    "file": {"en": "file", "de": "datei", "tg": "файл"},
    "pub_year": {"en": "year of publication", "de": "erscheinungsjahr", "tg": "соли нашр"},
    "comp_year": {"en": "year of writing (if known)", "de": "entstehungsjahr (falls bekannt)", "tg": "соли эҷод (агар маълум)"},
    "source_type": {"en": "kind of source", "de": "art der quelle", "tg": "навъи манбаъ"},
    "draft": {"en": "draft", "de": "entwurf", "tg": "сиёҳнавис"},
    "analyse_save": {"en": "analyse and add", "de": "analysieren und aufnehmen", "tg": "таҳлил ва илова"},
    "added": {"en": "added", "de": "aufgenommen", "tg": "илова шуд"},
}


def sprache() -> str:
    return st.session_state.get("lang", "de")


def t(key: str) -> str:
    e = T.get(key)
    if not e:
        return key
    return e.get(sprache()) or e["en"]
