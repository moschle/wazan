"""Interface strings in English, German and Tajik. Tajik wording to be proofread."""
import streamlit as st

SPRACHEN = {"en": "English", "de": "Deutsch", "tg": "Тоҷикӣ"}

T = {
    "app_sub": {"en": "Corpus and metre analysis of Tajik poetry",
                "de": "Korpus- und Versmaßanalyse tadschikischer Lyrik",
                "tg": "Таҳлили корпус ва вазни шеъри тоҷикӣ"},
    "nav_start": {"en": "Start", "de": "Start", "tg": "Саҳифаи асосӣ"},
    "nav_poem": {"en": "Poem", "de": "Gedicht", "tg": "Шеър"},
    "nav_corpus": {"en": "Corpus", "de": "Korpus", "tg": "Корпус"},
    "nav_compare": {"en": "Compare", "de": "Vergleich", "tg": "Муқоиса"},
    "nav_method": {"en": "Method", "de": "Methode", "tg": "Усул"},
    "nav_data": {"en": "Data", "de": "Daten", "tg": "Маълумот"},
    "nav_import": {"en": "Add poems", "de": "Gedichte hinzufügen", "tg": "Илова кардани шеър"},
    "lang": {"en": "Language", "de": "Sprache", "tg": "Забон"},
    "poems": {"en": "poems", "de": "Gedichte", "tg": "шеър"},
    "authors": {"en": "authors", "de": "Autorinnen und Autoren", "tg": "муаллифон"},
    "works": {"en": "works", "de": "Werke", "tg": "асарҳо"},
    "read": {"en": "decided by reading", "de": "durch Lesung entschieden", "tg": "бо хониш муайян"},
    "free_share": {"en": "free verse", "de": "freier Vers", "tg": "шеъри озод"},
    "intro": {
        "en": "wazan determines for every poem whether it follows a quantitative metre (ʿarūż) or is "
              "free verse, which metre and form it has, and how its vocabulary is built. Every result "
              "can be traced back to a rule on the Method page. Poem texts stay on this computer; only "
              "derived data is shared.",
        "de": "wazan bestimmt für jedes Gedicht, ob es einem quantitierenden Versmaß (ʿarūż) folgt oder "
              "freier Vers ist, welches Maß und welche Form es hat und wie sein Wortschatz gebaut ist. "
              "Jedes Ergebnis lässt sich auf eine Regel der Methodenseite zurückführen. Die Gedichttexte "
              "bleiben auf diesem Rechner; geteilt werden nur abgeleitete Daten.",
        "tg": "wazan барои ҳар шеър муайян мекунад, ки он ба вазни аруз пайравӣ мекунад ё шеъри озод аст, "
              "кадом вазн ва шакл дорад ва луғати он чӣ гуна сохта шудааст. Ҳар натиҷа ба қоидае дар "
              "саҳифаи «Усул» бармегардад. Матни шеърҳо дар ҳамин компютер мемонад; танҳо маълумоти "
              "ҳосилшуда мубодила мешавад."},
    "status_identified": {"en": "metrical", "de": "metrisch", "tg": "вазндор"},
    "status_free_verse": {"en": "free verse", "de": "freier Vers", "tg": "шеъри озод"},
    "status_detection_failed": {"en": "bound, metre not identified", "de": "gebunden, Maß nicht bestimmt",
                                "tg": "мавзун, вазн муайян нашуд"},
    "src_reading": {"en": "reading", "de": "Lesung", "tg": "хониш"},
    "src_automatic": {"en": "automatic", "de": "automatisch", "tg": "худкор"},
    "poem_input": {"en": "Paste a poem (Tajik Cyrillic)", "de": "Gedicht einfügen (tadschikisch-kyrillisch)",
                   "tg": "Шеърро ворид кунед (кириллии тоҷикӣ)"},
    "poem_pick": {"en": "or choose from the corpus", "de": "oder aus dem Korpus wählen",
                  "tg": "ё аз корпус интихоб кунед"},
    "analyse": {"en": "Analyse", "de": "Analysieren", "tg": "Таҳлил"},
    "result": {"en": "Result", "de": "Ergebnis", "tg": "Натиҷа"},
    "metre": {"en": "Metre", "de": "Versmaß", "tg": "Вазн"},
    "form": {"en": "Form", "de": "Form", "tg": "Шакл"},
    "status": {"en": "Status", "de": "Einstufung", "tg": "Ҳолат"},
    "source": {"en": "Source", "de": "Quelle", "tg": "Манбаъ"},
    "lines_in_metre": {"en": "Lines in metre", "de": "Verse im Maß", "tg": "Мисраъҳо дар вазн"},
    "radif": {"en": "Radīf", "de": "Radīf", "tg": "Радиф"},
    "scansion": {"en": "Scansion, line by line", "de": "Skansion, Vers für Vers", "tg": "Тақтеъ, мисраъ ба мисраъ"},
    "scansion_note": {
        "en": "— long, ∪ short, × free. A line counts for a metre at ≥ 85 % positional agreement.",
        "de": "— lang, ∪ kurz, × frei. Ein Vers zählt für ein Maß ab 85 % Übereinstimmung der Positionen.",
        "tg": "— дароз, ∪ кӯтоҳ, × озод. Мисраъ аз 85 % мутобиқат ба вазн ҳисоб мешавад."},
    "versions": {"en": "Other versions", "de": "Andere Fassungen", "tg": "Таҳрирҳои дигар"},
    "filter": {"en": "Filter", "de": "Filter", "tg": "Филтр"},
    "author": {"en": "Author", "de": "Autorin/Autor", "tg": "Муаллиф"},
    "work": {"en": "Work", "de": "Werk", "tg": "Асар"},
    "year": {"en": "Year", "de": "Jahr", "tg": "Сол"},
    "timeline": {"en": "Free verse over time", "de": "Freier Vers im Zeitverlauf", "tg": "Шеъри озод дар тӯли вақт"},
    "metres": {"en": "Metres", "de": "Versmaße", "tg": "Вазнҳо"},
    "forms": {"en": "Forms", "de": "Formen", "tg": "Шаклҳо"},
    "list": {"en": "Poems", "de": "Gedichte", "tg": "Шеърҳо"},
    "share_free_pct": {"en": "Share of free verse (%)", "de": "Anteil freier Vers (%)", "tg": "Ҳиссаи шеъри озод (%)"},
    "empty": {"en": "The corpus is empty. Add poems on the Data page.",
              "de": "Das Korpus ist leer. Gedichte auf der Seite Daten hinzufügen.",
              "tg": "Корпус холист. Шеърҳоро дар саҳифаи «Маълумот» илова кунед."},
    "local_note": {"en": "Texts are shown locally only and never exported.",
                   "de": "Texte werden nur lokal angezeigt und nie exportiert.",
                   "tg": "Матнҳо танҳо дар ҳамин ҷо нишон дода мешаванд ва содир намешаванд."},
}


def sprache() -> str:
    return st.session_state.get("lang", "en")


def t(key: str) -> str:
    e = T.get(key)
    if not e:
        return key
    return e.get(sprache()) or e["en"]
