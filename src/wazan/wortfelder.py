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
dort oder in der App an. Eine freie Wortsuche ist ein Wortfeld mit einem Wort.
"""
import json
import re
from pathlib import Path

from wazan import WURZEL

DATEI = WURZEL / "data" / "wortfelder.json"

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


def laden(pfad: Path = DATEI) -> dict:
    """Wortfelder als {Name: [Wörter]}."""
    if not pfad.exists():
        return {}
    d = json.loads(pfad.read_text(encoding="utf-8"))
    return {name: f["woerter"] for name, f in d.get("felder", {}).items()}


def speichern(felder: dict, pfad: Path = DATEI) -> None:
    d = json.loads(pfad.read_text(encoding="utf-8")) if pfad.exists() else {}
    alt = d.get("felder", {})
    d["felder"] = {n: {**alt.get(n, {}), "woerter": sorted(set(w.strip().lower() for w in ws if w.strip()))}
                   for n, ws in felder.items()}
    pfad.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def _rest_ist_endung(rest: str, tiefe: int = 0) -> bool:
    if rest == "":
        return True
    if tiefe > 3:
        return False
    return any(rest.startswith(e) and _rest_ist_endung(rest[len(e):], tiefe + 1) for e in ENDUNGEN)


def passt(token: str, wort: str) -> bool:
    """Ist token die Grundform `wort` oder eine flektierte Form davon?"""
    return token.startswith(wort) and _rest_ist_endung(token[len(wort):])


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
