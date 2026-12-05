import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W))

import pandas as pd
import streamlit as st

from i18n import sprache, t
from persian_meters import METREN, grundmass

TEXT = {
"de": """
## Silbengewicht
jeder vers wird in silben zerlegt. lang (—): ӣ, ӯ, о, е oder geschlossene silbe. kurz (∪): offene silbe mit а. offen mit и/у: kurz oder lang. die letzte silbe ist frei (×). vasl und hiat werden vor dem abgleich berücksichtigt.

## Versmaß
- jeder vers wird mit den persischen halbvers-mustern unten verglichen. er zählt für ein maß ab 85 % übereinstimmung der positionen.
- eine druckzeile darf einen ganzen bayt enthalten, also zwei halbverse im selben maß.
- kleingeschriebene fortsetzungszeilen werden an den vorigen vers angehängt.
- bei kurzzeilen-strophen (median höchstens 8 silben, mindestens 6 zeilen) werden je zwei zeilen als ein halbvers gelesen, wenn sonst kein maß gefunden wird.
- ein gedicht hat ein maß, wenn mindestens 40 % seiner verse (und mindestens zwei) im selben grundmaß stehen.

## Freier Vers
- mit maß: frei (nimāʾī), wenn mindestens 20 % der verse um mehr als 30 % von der mittleren länge abweichen und das maß weniger als 75 % der verse trägt, oder wenn mindestens 15 % der verse kürzer als 60 % der mittleren länge sind und das maß weniger als 90 % trägt.
- ohne maß: frei, wenn mindestens 10 % der verse so abweichen. sonst: gebunden, maß nicht gefunden.

## Lesungen und Prüfung
Eine Lesung geht der Rechnung vor. Jedes Gedicht trägt seine Quelle: *von Hand gezählt* (Handzählung zu Dilorom Soliboeva in „Stille Stürme“, Anhang B; handskandierte Stichproben zu Farzona), *maschinell gelesen* (Lesungen durch Claude, nicht von einer Person geprüft) oder *errechnet*. Das errechnete Ergebnis bleibt in jedem Fall daneben erhalten (`meter_status_auto`).

Jede Lesung gehört über ihre Prüfsumme fest zu einem Entwicklungs- oder einem Testteil; Regeln werden nur am Entwicklungsteil eingestellt. Übereinstimmung der Rechnung mit den Handzählungen (freier gegen gebundenen Vers, Stand 05.12.2026, `scripts/validierung.py`):

| Satz | n | Übereinstimmung | Präzision frei | Trefferquote frei |
|---|---|---|---|---|
| Farzona, Entwicklungsstichprobe | 39 | 97,4 % | 100 % | 80,0 % |
| Farzona, zurückgehaltene Stichprobe | 36 | 100 % | 100 % | 100 % |
| Dilorom, Handzählung | 107 | 98,1 % | 100 % | 96,9 % |
| alle Handzählungen | 182 | 98,4 % | 100 % | 96,2 % |

Die maschinellen Lesungen (899) überschneiden sich nur in zwei Fällen mit Handzählungen; ihre Zuverlässigkeit ist damit nicht belegt.

## Wortschatz
mtld nach mccarthy und jarvis (2010), schwelle 0,72, mittel aus vorwärts- und rückwärtslauf. wortfelder zählen grundform und gebeugte formen ohne titel und widmung; angehängtes -у/-ву („und“) zählt nicht.
""",
"en": """
## syllable weight
each line is split into syllables. long (—): ӣ, ӯ, о, е or a closed syllable. short (∪): open syllable with а. open with и/у: short or long. the last syllable is free (×). vasl and hiatus are applied before matching.

## metre
- each line is matched against the persian hemistich patterns below. it counts for a metre at 85 % positional agreement.
- a printed line may hold a whole bayt, two hemistichs in the same metre.
- continuation lines that begin in lower case are joined to the line before.
- in short-line stanzas (median at most 8 syllables, at least 6 lines) two lines are read as one hemistich when no metre is found otherwise.
- a poem has a metre when at least 40 % of its lines (and at least two) share one basic measure.

## free verse
- with a metre: free (nimāʾī) if at least 20 % of the lines deviate by more than 30 % from the median length and the metre covers less than 75 %, or if at least 15 % of the lines are shorter than 60 % of the median and the metre covers less than 90 %.
- without a metre: free if at least 10 % of the lines deviate in that way. otherwise: bound, metre not found.

## readings and validation
A reading outranks the computation. Every poem records its source: *counted by hand* (hand count of Dilorom Soliboeva in 'Stille Stürme', appendix B; hand-scanned samples of Farzona), *machine reading* (readings by Claude, not checked by a person) or *computed*. The computed result is always kept (`meter_status_auto`).

Each reading belongs by its hash to a development or a test share; rules are tuned on the development share only. Agreement of the computation with the hand counts (free vs. bound verse, 5 Dec 2026, `scripts/validierung.py`): Farzona development sample 39 poems, 97.4 %; Farzona held-out sample 36, 100 %; Dilorom hand count 107, 98.1 %; all 182, 98.4 % (precision for free verse 100 %, recall 96.2 %). The 899 machine readings overlap with hand counts in two cases only; their reliability is therefore not established.

## vocabulary
mtld after mccarthy and jarvis (2010), threshold 0.72, mean of forward and backward runs. word fields count base and inflected forms without title and dedication; the enclitic -у/-ву ('and') does not count.
""",
"tg": """
## вазни ҳиҷо
ҳар мисраъ ба ҳиҷоҳо ҷудо мешавад. дароз (—): ӣ, ӯ, о, е ё ҳиҷои баста. кӯтоҳ (∪): ҳиҷои кушода бо а. кушода бо и/у: кӯтоҳ ё дароз. ҳиҷои охир озод аст (×). васл ва ҳиатус пеш аз муқоиса ба назар гирифта мешаванд.

## вазн
- ҳар мисраъ бо намунаҳои нимбайти форсии зер муқоиса мешавад. аз 85 % мутобиқат ба вазн ҳисоб мешавад.
- як сатри чопӣ метавонад як байти пурра, яъне ду мисраъ дар як вазн, дошта бошад.
- сатрҳои идомаи бо ҳарфи хурд оғозшаванда ба сатри пешин пайваст мешаванд.
- дар бандҳои кӯтоҳсатр (миёна то 8 ҳиҷо, ақаллан 6 сатр) ду сатр ҳамчун як мисраъ хонда мешавад, агар дигар вазн ёфт нашавад.
- шеър вазн дорад, агар ақаллан 40 % мисраъҳояш (ва ақаллан ду) дар як баҳр бошанд.

## шеъри озод
- бо вазн: озод (нимоӣ), агар ақаллан 20 % мисраъҳо беш аз 30 % аз дарозии миёна фарқ кунанд ва вазн камтар аз 75 %-ро фаро гирад, ё агар ақаллан 15 % мисраъҳо аз 60 % дарозии миёна кӯтоҳтар бошанд ва вазн камтар аз 90 %-ро фаро гирад.
- бе вазн: озод, агар ақаллан 10 % мисраъҳо чунин фарқ кунанд. дар акси ҳол: мавзун, вазн ёфт нашуд.

## хониш ва санҷиш
Хониш аз ҳисоб болотар аст. Ҳар шеър манбаъашро нишон медиҳад: *дастӣ шумурда шуд* (шумориши дастии шеърҳои Дилором Солибоева дар «Stille Stürme», замимаи B; намунаҳои дастӣ тақтеъшудаи Фарзона), *хониши мошинӣ* (хониши Claude, аз ҷониби инсон санҷиданашуда) ё *ҳисобшуда*. Натиҷаи ҳисоб ҳамеша нигоҳ дошта мешавад (`meter_status_auto`).

Ҳар хониш аз рӯи ҳаш ба қисми таҳия ё санҷиш тааллуқ дорад. Мутобиқати ҳисоб бо шумориши дастӣ (озод ё мавзун, 05.12.2026): ҳамагӣ 182 шеър, 98,4 %; намунаи нигоҳдошташудаи Фарзона 36 шеър, 100 %. 899 хониши мошинӣ танҳо дар ду ҳолат бо шумориши дастӣ мувофиқ меоянд; эътимоднокии онҳо исбот нашудааст.

## луғат
mtld аз рӯи маккарти ва ҷарвис (2010), ҳадди 0,72. майдонҳои луғавӣ шакли асосӣ ва тасрифиро бе унвон ва бахшиш ҳисоб мекунанд; пасванди -у/-ву («ва») ҳисоб намешавад.
""",
}

st.title(t("nav_method"))
st.markdown(TEXT.get(sprache(), TEXT["en"]))

st.markdown(f"## {t('metres')}")
st.caption("elwell-sutton 1976 \\ thiesen 1982")


def zeichen(m):
    return " ".join("".join("—" if c == "L" else "∪" for c in f) for f in m.split())


rubai = [m for n, m in METREN if n == "rubāʿī"]
df = pd.DataFrame([{"": n, "∑": grundmass(n), " ": zeichen(m), "#": len(m.replace(" ", ""))}
                   for n, m in METREN if n != "rubāʿī"])
st.dataframe(df, hide_index=True, use_container_width=True)
st.caption(f"+ rubāʿī: {len(rubai)}")

st.markdown("## " + {"de": "Vergleichsschalter", "en": "comparison switches", "tg": "калидҳои муқоиса"}.get(sprache(), "comparison switches"))
st.caption({"de": "Umgebungsvariablen, die einzelne Regeln abschalten oder ein früheres Verhalten wiederherstellen; nur für Vergleiche.",
            "en": "environment variables that switch off single rules or restore earlier behaviour; for comparisons only.",
            "tg": "тағйирёбандаҳои муҳит барои хомӯш кардани қоидаҳо; танҳо барои муқоиса."}.get(sprache(), ""))
st.markdown("""`TPA_OHNE_BAYT` `TPA_OHNE_PAARE` `TPA_OHNE_ZEILENVERBUND` `TPA_OHNE_GRUNDMASS` `TPA_ALTE_GESAMTWERTUNG`
`TPA_OHNE_VASL` `TPA_OHNE_UEBERLANG` `TPA_KURZES_O` `TPA_NUR_ARABISCH` `TPA_METER_OHNE_RADIF` `TPA_ALTER_STATUS`
`TPA_ALTE_MTLD` `TPA_ALTE_WIDMUNG`""")
