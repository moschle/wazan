"""Wortfelder — offene, bearbeitbare Wortlisten statt automatischer Themenzuweisung.

Ein Wortfeld ist ein Name plus eine Liste von Wörtern (Grundformen, tadschikisch-kyrillisch).
Gezählt werden Grundform und flektierte Formen im Gedichttext ohne Titel und Widmungen
(so in „Stille Stürme“, Kap. 4.4). Eine Form gilt als flektiert, wenn auf die Grundform
nur Endungen aus ENDUNGEN folgen (Plural, Izofa, Possessiv-, Kasus-, Indefinit-,
Verbalendungen und deren Kombinationen). Das angehängte Bindewort -у/-ву („und“, ғаму,
шабу) zählt nicht: es ist keine Beugung. Mit dieser Regel reproduziert das Modul alle
Wortfeld-Zahlen aus „Stille Stürme“ (T: садо 32, Klang und Stille 41, шаб 25, касе 17,
ғам/андӯҳ/танҳо 28; B: шаб 7, ғам/андӯҳ/танҳо 14), siehe tests/test_wortfelder.py. Es gibt keine Themenzuweisung: das Ergebnis sind
nur die Treffer — welches Wort, in welchem Vers, wie oft.

Die mitgelieferten Beispielfelder stehen in data/wortfelder.json; eigene Felder legt man
in der App an (sie liegen in tajik_corpus/eigene/wortfelder.json). Eine freie Wortsuche ist ein Wortfeld mit einem Wort.
"""
from functools import lru_cache
import json
import re
from pathlib import Path

from wazan import WURZEL

DATEI = WURZEL / "data" / "wortfelder.json"
# eigene Felder dieses Rechners, außerhalb der Dateien des Repositorys
EIGENE = WURZEL / "tajik_corpus" / "eigene" / "wortfelder.json"

# Einzelendungen; Ketten wie -ҳо-и-ам werden durch wiederholtes Abtrennen erkannt.
ENDUNGEN = sorted({
    "ҳо", "он", "гон", "ён", "вон",           # Plural
    "и", "йи", "ӣ", "е", "е",                 # Izofa, Adjektiv/Abstraktum, Indefinit
    "ам", "ат", "аш", "амон", "атон", "ашон",  # Possessiv
    "м", "т", "ш", "мон", "тон", "шон",
    "ро",                                     # Objekt
    "ест", "аст", "ам", "ӣ", "ем", "ед", "анд", "ям", "ӣ",  # Kopula
    "тар", "тарин",                          # Komparation
}, key=len, reverse=True)


def _lesen(pfad: Path) -> dict:
    return json.loads(pfad.read_text(encoding="utf-8")) if pfad.exists() else {}


def laden(pfad: Path = DATEI, eigene: Path = None) -> dict:
    """Wortfelder als {Name: [Wörter]}: die mitgelieferten, darüber die eigenen dieses Rechners."""
    eigene = EIGENE if eigene is None and pfad == DATEI else eigene
    felder = {name: f["woerter"] for name, f in _lesen(pfad).get("felder", {}).items()}
    if eigene:
        e = _lesen(eigene)
        felder = {n: w for n, w in felder.items() if n not in e.get("entfernt", [])}
        felder.update({name: f["woerter"] for name, f in e.get("felder", {}).items()})
    return felder


def speichern(felder: dict, pfad: Path = None, mitgeliefert: Path = DATEI) -> None:
    """Schreibt die eigenen Felder nach tajik_corpus/eigene/ und lässt data/wortfelder.json unberührt.

    Die mitgelieferte Datei gehört zum Repository: eine Änderung an ihr hielte jede Aktualisierung der
    App an. Gespeichert wird deshalb nur, was von ihr abweicht: neue und geänderte Felder und die Namen
    der entfernten.
    """
    pfad = pfad or EIGENE
    alt = {name: f["woerter"] for name, f in _lesen(mitgeliefert).get("felder", {}).items()}
    neu = {n: sorted(set(w.strip().lower() for w in ws if w.strip())) for n, ws in felder.items()}
    d = {"felder": {n: {"woerter": w} for n, w in neu.items() if alt.get(n) != w},
         "entfernt": sorted(n for n in alt if n not in neu)}
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def _rest_ist_endung(rest: str, tiefe: int = 0) -> bool:
    if rest == "":
        return True
    if tiefe > 3:
        return False
    return any(rest.startswith(e) and _rest_ist_endung(rest[len(e):], tiefe + 1) for e in ENDUNGEN)


# Eigene Wörter, die wie ein kürzeres Wort mit Endung aussehen: шабон (Hirte) ist kein Plural von шаб,
# борон (Regen) keiner von бор, равон (fließend) keine Form von рав. Sie und ihre Beugungen zählen
# nicht zum kürzeren Wort. Die Liste ist von Hand geführt und nicht vollständig.
EIGENE_WOERTER = frozenset("""
замон борон ҳамон равон ҷавон чунон ҳамчунон ҷовидон гарон бимон намон даврон камон гардон сӯзон гумон арзон
тобон гурезон даҳон чандон шабон печон гузарон девон шитобон дамон домон нигарон ногаҳон парешон ҷонон хонадон
чароғон шодон вагон
""".split())


def _eigenes_wort(token: str, wort: str) -> bool:
    """Gehört token zu einem eigenen Wort, das mit `wort` nur beginnt (шабонро zu шабон, nicht zu шаб)?"""
    return any(len(e) > len(wort) and e.startswith(wort) and token.startswith(e)
               and _rest_ist_endung(token[len(e):]) for e in EIGENE_WOERTER)


@lru_cache(maxsize=200_000)
def passt(token: str, wort: str) -> bool:
    """Ist token die Grundform `wort` oder eine flektierte Form davon?

    Ein Wort auf -ӣ (озодӣ, зиндагӣ) schreibt vor einer Endung -и-: озодии, озодиро, озодиам. Diese
    Formen gehören zu ihm; das bloße озоди ist die Izofa von озод und gehört nicht dazu.
    """
    if token == wort:
        return True
    if _eigenes_wort(token, wort):
        return False
    if token.startswith(wort) and _rest_ist_endung(token[len(wort):]):
        return True
    return wort.endswith("ӣ") and token.startswith(wort[:-1] + "и") and nach_i(token[len(wort):])


def nach_i(rest: str) -> bool:
    """Folgen auf das -и- eines Wortes auf -ӣ nur Endungen? Ein einzelnes -м, -т, -ш gilt hier nicht:
    дониш ist keine Form von донӣ, навишт keine von навӣ."""
    if not rest or (rest[0] in "мтш" and not rest.startswith(("мон", "тон", "шон"))):
        return False
    return _rest_ist_endung(rest)


TOKEN = re.compile(r"[\wӣӯҳқҷғ]+")


def gedichtkoerper(text: str) -> list:
    """Verse ohne Titel und Widmung (über den Vorverarbeiter des Analysators)."""
    from wazan.analyzer import PoemPreprocessor
    teile = PoemPreprocessor().extract_poem_body(text)
    return teile.get("body_lines") or [z for z in text.splitlines() if z.strip()]


def treffer(text: str, felder: dict) -> dict:
    """{Feld: {"gesamt": n, "woerter": {wort: n}, "verse": [(versnr, vers, [formen])]}}"""
    verse = gedichtkoerper(text)
    erg = {}
    for name, woerter in felder.items():
        ws = [w.lower() for w in woerter]
        zaehl, belege = {w: 0 for w in ws}, []
        for i, vers in enumerate(verse, 1):
            formen = []
            for tok in TOKEN.findall(vers.lower()):
                for w in ws:
                    if passt(tok, w):
                        zaehl[w] += 1
                        formen.append(tok)
                        break
            if formen:
                belege.append((i, vers.strip(), formen))
        erg[name] = {"gesamt": sum(zaehl.values()), "woerter": zaehl, "verse": belege}
    return erg


def korpus_zaehlung(gedichte, felder: dict, gruppe) -> dict:
    """Summen je Gruppe. gedichte: iterierbar mit Text; gruppe(gedicht) -> Schlüssel."""
    summe = {}
    for g in gedichte:
        k = gruppe(g)
        for name, r in treffer(g["text"], felder).items():
            s = summe.setdefault(k, {}).setdefault(name, {"gesamt": 0, "gedichte": 0})
            s["gesamt"] += r["gesamt"]
            s["gedichte"] += 1 if r["gesamt"] else 0
    return summe
