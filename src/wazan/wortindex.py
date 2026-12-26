"""Wortindex: jedes Wort des Korpus mit dem Gedicht, in dem es steht.

Je Wortform und Gedicht eine Zeile mit der Zahl der Vorkommen. Ihr Schlüssel ist das Paar aus
Gedicht-Hash und Wortform; der Gedicht-Hash ist text_sha256, der Hash des Textes wie erfasst
(corpus_core.text_hash), hier in 16 Zeichen. Er bleibt gleich, wenn ein Gedicht eine andere Nummer oder einen weiteren
Abdruck bekommt. Über das Gedicht hängt jede Zeile an Dichter:in, Jahr, Ort und Band, über die
Tabelle der Drucke an jedem weiteren Band, der das Gedicht abdruckt.

Vers und Reihenfolge der Wörter enthält der Index nicht; den Wortlaut stellt er nicht wieder her.
Er liegt als einfache Tabellen in data/wortindex/ (TSV, die Wörter gzip-gepackt), wird mit wazan
ausgeliefert und ist in jedem Fork ohne den lokalen Korpus nutzbar:

    woerter.tsv.gz  gedicht, wort, n
    formen.tsv      wort, grundform, n (alle Vorkommen der Form im Korpus)
    gedichte.tsv    gedicht, id, titel, dichter_id, dichter, band_id, band, druckjahr,
                    datiert_von, datiert_bis, jahr, jahr_quelle, ort, einstufung, art, woerter
    drucke.tsv      gedicht, band_id, band, jahr, ort, art, erster
    stand.json      Datum und Umfang

gedicht ist der Gedicht-Hash in 16 Zeichen. jahr: die Datierung des Gedichts (Mitte einer Spanne),
sonst das Jahr des Erstdrucks. art: 'erst' (Erstdruck), 'fassung' (Fassung eines früher gedruckten
Gedichts), 'wieder' (Wiederabdruck mit eigenem Eintrag). erster: dieser Druck steht für das Gedicht,
wenn jedes Gedicht einmal zählt (wie die Zählung „Erstdruck“ im Vergleich).

Gezählt werden die Verse ohne Titel und Widmung, wie bei den Wortfeldern. Die Wortform ist klein
geschrieben und typografisch angeglichen (ў als ӯ; analyzer.angleichen). Die Grundform ist ein
Vorschlag: ein Stamm (mindestens drei Buchstaben, dazu einige kurze Wörter wie ёр, об, рӯ), der nach
Abtrennen der Endungen der Wortfelder im Lexikon steht, unter mehreren der im Korpus häufigste; sonst die
Wortform. Das angehängte Bindewort «und» (дилу, хонаю, хонаву) wird vorher abgetrennt. Ein Stamm, der allein
kaum vorkommt, während die Form häufig ist, gilt nicht (забон bleibt забон, nicht заб).

Gebaut wird der Index aus corpus.json, das nur gelesen wird: python scripts/wortindex_bauen.py
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np

from wazan import WURZEL
from wazan.corpus_core import abdruck_arten, counted, oeffentlich

ORDNER = WURZEL / "data" / "wortindex"
WOERTER, FORMEN, GEDICHTE, DRUCKE, STAND = ("woerter.tsv.gz", "formen.tsv", "gedichte.tsv", "drucke.tsv",
                                             "stand.json")
FELDER = {
    WOERTER: ["gedicht", "wort", "n"],
    FORMEN: ["wort", "grundform", "n"],
    GEDICHTE: ["gedicht", "id", "titel", "dichter_id", "dichter", "band_id", "band", "druckjahr", "datiert_von",
               "datiert_bis", "jahr", "jahr_quelle", "ort", "einstufung", "art", "woerter"],
    DRUCKE: ["gedicht", "band_id", "band", "jahr", "ort", "art", "erster"],
}

# Wörter aus Buchstaben, auch mit Bindestrich verbunden (к-аз, бад-он)
WORT = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")


def woerter(vers: str) -> List[str]:
    return WORT.findall(vers)


def normal(form: str) -> str:
    from wazan.analyzer import angleichen
    return angleichen(form).lower()


class Grundformen:
    """Grundform als Vorschlag: ein Stamm im Lexikon nach Abtrennen bekannter Endungen (unter mehreren der im
    Korpus häufigste), sonst die Form."""

    def __init__(self, lexikon: Optional[Iterable[str]] = None, haeufigkeit: Optional[Dict[str, int]] = None):
        if lexikon is None:
            pfad = WURZEL / "data" / "tajik_lexicon.json"
            lexikon = json.loads(pfad.read_text(encoding="utf-8")) if pfad.exists() else []
        self.lexikon = {w.lower() for w in lexikon}
        self.haeufigkeit = haeufigkeit or {}
        from wazan.wortfelder import ENDUNGEN
        # -ӣ bildet hier meist ein neues Wort (зиндагӣ, озодӣ), keine Beugung
        self.endungen = [e for e in ENDUNGEN if e != "ӣ"]
        self._cache: Dict[str, str] = {}

    def __call__(self, wort: str) -> str:
        g = self._cache.get(wort)
        if g is None:
            g = self._cache[wort] = self._suchen(wort)
        return g

    NACH_VOKAL = {"м", "т", "ш", "мон", "тон", "шон"}  # Possessiv ohne а- nur nach Vokal (дилам, aber модарам)
    VOKALE = set("аеиоуӯӣэяюё")

    # Wörter aus zwei Buchstaben, die als Stamm gelten (ёрам -> ёр, оби -> об); sonst hat ein Stamm mindestens
    # drei. Ein einzelnes -м, -т, -ш trennt hier nichts ab: ҷом, бӯм, рӯм, пош sind eigene Wörter.
    KURZE = frozenset("об ёр рӯ мӯ по ҷо бӯ хӯ сӯ оҳ".split())
    EINDEUTIG = frozenset("и йи е ро ҳо ҳои ҳоро еро".split())
    # eigene Wörter, die wie ein kürzeres mit Endung aussehen (по + ён, тан + ҳо, саф + ед); von Hand geführt
    KEINE_FORM = frozenset("поён обод обон рӯйиш поиш рӯёнанд танҳо сафед дафтар дониш ором мардум қадам рустам "
                           "фарзанд мотам суруш".split())

    def _staemme(self, wort: str, tiefe: int = 0):
        if tiefe > 3 or wort in self.KEINE_FORM:
            return
        for e in self.endungen:
            if not wort.endswith(e):
                continue
            s = wort[: -len(e)]
            if len(s) < 3 and not (s in self.KURZE and len(e) > 1 or s in self.KURZE and e in ("и", "е")):
                continue
            if e in self.NACH_VOKAL and s[-1] not in self.VOKALE:
                continue
            yield s
            yield from self._staemme(s, tiefe + 1)

    def _traegt(self, wort: str, stamm: str) -> bool:
        """Ist der Stamm als eigenes Wort belegt genug, um die Form zu tragen? Das Lexikon führt auch
        Bruchstücke (ода, заб, милл): ein Stamm, der allein kaum vorkommt, während die Form häufig ist, ist
        keiner (одам, забон, миллат bleiben sie selbst). Die Izofa ist davon ausgenommen: nach ihr steht das
        Wort oft nur in dieser Form (мисли, зидди)."""
        if not self.haeufigkeit or wort[len(stamm):] in ("и", "йи"):
            return True
        return self.haeufigkeit.get(wort, 0) < 10 * max(self.haeufigkeit.get(stamm, 0), 1)

    # Eigene Wörter auf -у, die wie ein kürzeres Wort mit angehängtem «und» aussehen (оҳу Gazelle, nicht оҳ + у).
    # Von Hand geführt und nicht vollständig; die übrigen schützt die Häufigkeit (орзу: орз kommt nicht vor).
    AUF_U = frozenset("оҳу дору бозу зону ҷоду орзу тарозу каду ҳинду бону олу парасту ёҳу ҳаёҳу паҳлу ҳарду ҳамчу "
                      "пату шафтолу зардолу мину ому".split())

    def _belegt(self, form: str) -> int:
        """Wie oft die Form im Korpus allein steht; ohne Zählung: ob sie im Lexikon steht."""
        return self.haeufigkeit.get(form, 0) if self.haeufigkeit else int(form in self.lexikon)

    def _ohne_und(self, wort: str) -> Optional[str]:
        """Das Wort vor dem angehängten Bindewort «und» (-у nach Konsonant, -ю und -ву nach Vokal: дилу, хонаю,
        хонаву), wenn es im Korpus auch allein steht; sonst None. Ein -ӣ schreibt davor -и- (шодию -> шодӣ).
        Nach Vokal + в kann das в zum Wort gehören (наву = нав + у): dann entscheidet die Häufigkeit."""
        if wort in self.AUF_U or len(wort) < 3:
            return None

        def mit_i(rest: str) -> str:
            return rest[:-1] + "ӣ" if rest.endswith("и") and self._belegt(rest[:-1] + "ӣ") else rest

        def waehlen(offen: str, geschlossen: str) -> Optional[str]:
            # хонаву ist хона + ву, наву aber нав + у; хонаю ist хона + ю, тӯю aber тӯй + у
            n_offen, n_zu = self._belegt(offen), self._belegt(geschlossen)
            if n_zu > n_offen or (len(offen) < 3 and n_zu >= 5):
                return geschlossen
            return offen if n_offen else None

        if wort.endswith("ю") and wort[-2] in self.VOKALE:
            return waehlen(mit_i(wort[:-1]), wort[:-1] + "й")
        if wort.endswith("ву") and len(wort) > 3 and wort[-3] in self.VOKALE:
            return waehlen(mit_i(wort[:-2]), wort[:-1])
        if wort.endswith("у") and wort[-2] not in self.VOKALE:
            rest = wort[:-1]
            # das Wort allein muss mindestens halb so oft stehen wie die Form mit «und» (орзу, ҳамчу bleiben)
            return rest if self._belegt(rest) and 2 * self._belegt(rest) >= self.haeufigkeit.get(wort, 0) else None
        return None

    def _suchen(self, wort: str) -> str:
        if "-" in wort:
            return wort
        # das angehängte «und» ist keine Endung des Wortes: дилу ist дил und «und». Die Wortfelder zählen es
        # weiter nicht mit (wortfelder.passt), die Grundform hier nennt das Wort, das dasteht.
        rest = self._ohne_und(wort)
        if rest:
            return self(rest)
        # das Lexikon führt auch gebeugte Formen (дили, сари): ein Stamm im Lexikon geht der Form vor.
        # Unter mehreren Stämmen der im Korpus häufigste als eigenes Wort (одамон -> одам, nicht ода),
        # bei Gleichstand der kürzeste (гулҳоям -> гул); ein -е allein bleibt am Wort, das selbst im Lexikon steht (бале)
        from wazan.wortfelder import EIGENE_WOERTER, _rest_ist_endung, nach_i
        # ein Wort auf -ӣ schreibt vor einer Endung -и- (озодии, озодиро): seine Form, nicht die von озод
        for i in range(len(wort) - 1, 2 if wort[:2] in self.KURZE else 3, -1):  # ёрии -> ёрӣ, aber ёри -> ёр
            if wort[i - 1] == "и" and wort[:i - 1] + "ӣ" in self.lexikon and nach_i(wort[i:]):
                return wort[:i - 1] + "ӣ"
        # ein eigenes Wort, das wie ein kürzeres mit Endung aussieht (шабон, борон), bleibt es selbst;
        # -ӣ bildet auch hier ein neues Wort (ҷавонӣ)
        for e in EIGENE_WOERTER:
            if wort.startswith(e) and "ӣ" not in wort[len(e):] and _rest_ist_endung(wort[len(e):]):
                return e
        staemme = set(self._staemme(wort))
        treffer = set(s for s in staemme if (s in self.lexikon or s in self.KURZE) and self._traegt(wort, s))
        if not treffer:
            # kein Stamm im Lexikon: ein im Korpus selbst belegtes Wort vor einer eindeutigen Endung (турбати -> турбат)
            treffer = set(s for s in staemme if self.haeufigkeit.get(s, 0) >= 5 and wort[len(s):] in self.EINDEUTIG)
        if wort in self.lexikon and wort.endswith("е"):
            treffer.discard(wort[:-1])
        if not treffer:
            return wort
        return min(treffer, key=lambda s: (-self.haeufigkeit.get(s, 0), len(s), s))


def _jahr(w: Dict) -> Optional[int]:
    return w.get("composition_year") or w.get("publication_year")


def datierung(poem: Dict, druckjahr: Optional[int]) -> Tuple[Optional[int], Optional[int], Optional[int], str]:
    """(von, bis, jahr, quelle) eines Gedichts. Die Datierung aus dem Import (contributor.datierung)
    geht vor dem Jahr des Erstdrucks; eine Spanne steht mit ihrer Mitte in der Zeitreihe."""
    d = (poem.get("contributor") or {}).get("datierung") or {}
    von, bis = d.get("von"), d.get("bis")
    if von and bis:
        return von, bis, (von + bis) // 2, "datiert" if von == bis else "spanne"
    if von or bis:
        return von, bis, von or bis, "spanne"
    return None, None, druckjahr, "erstdruck"


def zaehlen(data: Dict) -> Dict[str, List[Dict]]:
    """Die drei Tabellen des Index aus den Korpusdaten."""
    from wazan.wortfelder import gedichtkoerper
    works, authors = data.get("works", {}), data.get("authors", {})
    index = {p["id"]: p for p in data.get("poems", [])}
    tab: Dict[str, List[Dict]] = {WOERTER: [], GEDICHTE: [], DRUCKE: []}
    formen: Counter = Counter()
    gesehen = set()
    for p in counted(data.get("poems", [])):      # marked aphorisms count nowhere, not in word rates either
        h = p.get("text_sha256")
        if not h or h in gesehen:
            continue
        gesehen.add(h)
        g = h[:16]
        zahl = Counter(normal(f) for vers in gedichtkoerper(p.get("text", "")) for f in woerter(vers))
        tab[WOERTER] += [{"gedicht": g, "wort": w, "n": n} for w, n in sorted(zahl.items())]
        formen.update(zahl)
        arten = abdruck_arten(p, data, index)
        wid0, art0 = arten[0]
        w0 = works.get(wid0, {})
        von, bis, jahr, quelle = datierung(p, _jahr(w0))
        tab[GEDICHTE].append({
            "gedicht": g, "id": p["id"], "titel": p.get("title", ""), "dichter_id": p.get("author_id", ""),
            "dichter": authors.get(p.get("author_id"), {}).get("name", "?"), "band_id": wid0,
            "band": w0.get("title", "?"), "druckjahr": _jahr(w0), "datiert_von": von, "datiert_bis": bis,
            "jahr": jahr, "jahr_quelle": quelle, "ort": w0.get("city") or "",
            "einstufung": (p.get("features") or {}).get("meter_status") or "", "art": art0,
            "woerter": sum(zahl.values())})
        for i, (wid, art) in enumerate(arten):
            w = works.get(wid, {})
            tab[DRUCKE].append({"gedicht": g, "band_id": wid, "band": w.get("title", "?"), "jahr": _jahr(w),
                                "ort": w.get("city") or "", "art": art, "erster": int(i == 0 and art != "wieder")})
    gf = Grundformen(haeufigkeit=formen)
    tab[FORMEN] = [{"wort": w, "grundform": gf(w), "n": n} for w, n in sorted(formen.items())]
    return tab


def _tsv(zeilen: List[Dict], felder: List[str], f) -> None:
    w = csv.DictWriter(f, felder, delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows({k: ("" if v is None else v) for k, v in z.items()} for z in zeilen)


def schreiben(data: Dict, ordner: Path = ORDNER) -> Dict:
    """Schreibt den Index nach ordner. Dieselben Zählungen geben dieselben Dateien (kein Zeitstempel im gzip)."""
    tab = zaehlen(oeffentlich(data))         # data/wortindex is public: without volumes marked nur_lokal
    ordner.mkdir(parents=True, exist_ok=True)
    with open(ordner / WOERTER, "wb") as roh, gzip.GzipFile(fileobj=roh, mode="wb", mtime=0) as gz:
        text = io.TextIOWrapper(gz, encoding="utf-8", newline="")
        _tsv(tab[WOERTER], FELDER[WOERTER], text)
        text.flush()
        text.detach()
    for name in (FORMEN, GEDICHTE, DRUCKE):
        with open(ordner / name, "w", encoding="utf-8", newline="") as f:
            _tsv(tab[name], FELDER[name], f)
    stand = {"erstellt": date.today().isoformat(), "gedichte": len(tab[GEDICHTE]), "zeilen": len(tab[WOERTER]),
             "wortformen": len(tab[FORMEN]),
             "woerter": sum(z["woerter"] for z in tab[GEDICHTE])}
    (ordner / STAND).write_text(json.dumps(stand, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return stand


def grundformen_neu(ordner: Path = ORDNER) -> int:
    """Schreibt die Spalte grundform von formen.tsv nach den geltenden Regeln neu, aus den Formen und ihren
    Häufigkeiten allein (ohne Korpus). Gibt die Zahl der geänderten Formen zurück."""
    with open(ordner / FORMEN, encoding="utf-8", newline="") as f:
        zeilen = list(csv.DictReader(f, delimiter="\t"))
    gf = Grundformen(haeufigkeit={z["wort"]: int(z["n"]) for z in zeilen})
    anders = 0
    for z in zeilen:
        neu = gf(z["wort"])
        anders += neu != z["grundform"]
        z["grundform"] = neu
    with open(ordner / FORMEN, "w", encoding="utf-8", newline="") as f:
        _tsv(zeilen, FELDER[FORMEN], f)
    return anders


def als_zip(ordner: Path = ORDNER) -> bytes:
    """Alle Dateien des Index in einem zip-Archiv (zum Herunterladen)."""
    import zipfile
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_STORED) as z:
        for name in (WOERTER, FORMEN, GEDICHTE, DRUCKE, STAND):
            if (ordner / name).exists():
                z.write(ordner / name, f"wortindex/{name}")
    return puffer.getvalue()


def laden(ordner: Path = ORDNER):
    """(woerter, formen, gedichte, drucke, stand) als pandas-Tabellen und dict; None ohne Index."""
    import pandas as pd
    if not (ordner / WOERTER).exists():
        return None
    lesen = dict(sep="\t", keep_default_na=False, dtype=str)
    w = pd.read_csv(ordner / WOERTER, **lesen)
    w["n"] = w["n"].astype(int)
    f = pd.read_csv(ordner / FORMEN, **lesen)
    f["n"] = f["n"].astype(int)
    g = pd.read_csv(ordner / GEDICHTE, **lesen)
    d = pd.read_csv(ordner / DRUCKE, **lesen)
    for t_, spalten in ((g, ["druckjahr", "datiert_von", "datiert_bis", "jahr", "woerter"]), (d, ["jahr", "erster"])):
        for s in spalten:
            t_[s] = pd.to_numeric(t_[s], errors="coerce")
    stand = json.loads((ordner / STAND).read_text(encoding="utf-8")) if (ordner / STAND).exists() else {}
    return w, f, g, d, stand


# ------------------------------------------------------------------ Zählen und Vergleichen

JE = 10_000  # Häufigkeiten je 10.000 Wörter


def rate_mit_intervall(treffer: np.ndarray, woerter_je_gedicht: np.ndarray, wiederholungen: int = 1000,
                       saat: int = 20261218, niveau: float = 0.95) -> Tuple[float, float, float]:
    """Häufigkeit je 10.000 Wörter mit Bootstrap-Intervall über Gedichte.

    Gezogen werden ganze Gedichte, nicht einzelne Wörter: ein Wort, das in einem Gedicht zwanzigmal
    steht, ist kein zwanzigfacher Befund. Das Intervall wird dadurch ehrlich breit, wo eine Zahl an
    wenigen Gedichten hängt.
    """
    t, n = np.asarray(treffer, float), np.asarray(woerter_je_gedicht, float)
    if n.sum() == 0:
        return float("nan"), float("nan"), float("nan")
    rate = JE * t.sum() / n.sum()
    if len(t) < 2:
        return rate, float("nan"), float("nan")
    rng = np.random.default_rng(saat)
    ziehung = rng.integers(0, len(t), size=(wiederholungen, len(t)))
    nn = n[ziehung].sum(1)
    r = JE * t[ziehung].sum(1) / np.where(nn > 0, nn, 1)
    a = (1 - niveau) / 2
    return rate, float(np.quantile(r, a)), float(np.quantile(r, 1 - a))


def poisson_intervall(k: int, n: int, niveau: float = 0.95) -> Tuple[float, float]:
    """Exaktes Poisson-Intervall (Garwood) für k Treffer in n Wörtern, je 10.000 Wörter."""
    from scipy.stats import chi2
    if n == 0:
        return float("nan"), float("nan")
    a = 1 - niveau
    lo = chi2.ppf(a / 2, 2 * k) / 2 if k > 0 else 0.0
    hi = chi2.ppf(1 - a / 2, 2 * k + 2) / 2
    return JE * lo / n, JE * hi / n


def erwartete_typen(haeufigkeiten: np.ndarray, n: int) -> float:
    """Erwartete Zahl verschiedener Wörter in einer Zufallsstichprobe von n Wörtern ohne Zurücklegen
    (Rarefaktion, Hurlbert 1971): der Wortschatz zweier verschieden großer Textmengen bei gleichem Umfang.
    nan, wenn die Menge weniger als n Wörter hat."""
    from scipy.special import gammaln
    f = np.asarray(haeufigkeiten, dtype=float)
    gesamt = f.sum()
    if n <= 0 or gesamt < n:
        return float("nan")
    rest = gesamt - f
    moeglich = rest >= n  # sonst kommt das Wort in jeder Stichprobe vor
    log_fehlt = (gammaln(rest[moeglich] + 1) - gammaln(rest[moeglich] - n + 1)
                 - gammaln(gesamt + 1) + gammaln(gesamt - n + 1))
    return float(len(f) - np.exp(log_fehlt).sum())


def log_likelihood(a: int, na: int, b: int, nb: int) -> float:
    """Dunnings G² für ein Wort mit a Treffern in na Wörtern gegen b Treffer in nb Wörtern."""
    e1 = na * (a + b) / (na + nb)
    e2 = nb * (a + b) / (na + nb)
    g = 0.0
    if a > 0:
        g += a * np.log(a / e1)
    if b > 0:
        g += b * np.log(b / e2)
    return float(2 * g)


def vergleich(a: Dict, na: int, b: Dict, nb: int, gedichte_a: Dict, gedichte_b: Dict,
              dichter_a: Dict, dichter_b: Dict) -> List[Dict]:
    """Je Wort: Häufigkeit in A und B je 10.000 Wörter mit Intervall, Verhältnis, G² und Streuung."""
    zeilen = []
    for w in set(a) | set(b):
        ka, kb = int(a.get(w, 0)), int(b.get(w, 0))
        la, ha = poisson_intervall(ka, na)
        lb, hb = poisson_intervall(kb, nb)
        # Verhältnis B zu A, log2, mit 0,5 geglättet, damit neue und verschwundene Wörter endlich bleiben
        lr = float(np.log2(((kb + .5) / nb) / ((ka + .5) / na))) if na and nb else float("nan")
        zeilen.append({"wort": w, "a": ka, "b": kb, "a_je": JE * ka / na if na else 0.0, "a_lo": la, "a_hi": ha,
                       "b_je": JE * kb / nb if nb else 0.0, "b_lo": lb, "b_hi": hb, "log2": lr,
                       "g2": log_likelihood(ka, na, kb, nb) if na and nb else float("nan"),
                       "gedichte_a": int(gedichte_a.get(w, 0)), "gedichte_b": int(gedichte_b.get(w, 0)),
                       "dichter_a": int(dichter_a.get(w, 0)), "dichter_b": int(dichter_b.get(w, 0))})
    return zeilen


# ------------------------------------------------------------------ Überblick: Verläufe über Jahrzehnte

# Funktionswörter, die im Überblick fehlen (Präpositionen, Konjunktionen, Pronomen, Kopula, Hilfsverben).
# Eine Wortartbestimmung hat wazan nicht; diese Liste ist technisch, keine inhaltliche Auswahl.
FUNKTIONSWOERTER = set("""
ба аз дар ва ки бо то бар зи чу чун агар гар ҳам ё на не низ ҳеҷ ҳар ҳама як барои мисли ҳамчу ҳамчун
андар сӯи назди баъд пеш пас боз вале аммо лекин балки зеро чунки магар хоҳ гӯё мар ро
ин он инҳо онҳо ман ту ӯ вай мо шумо худ касе чизе чӣ чи кӣ куҷо кай чаро чунин чунон инак онак
эй ай маро туро моро шуморо инро онро худро ки-ш к-аз к-ин к-он з-он з-ин
аст ҳаст нест буд будам будӣ буданд бувад бошад бошам бошӣ бошанд шуд шуда мешавад мешаванд шавад
кард карда мекунад мекунам кунад кунам гашт гашта гардад мегардад бигзор хоҳад хоҳам метавон
сӯ ҳарчанд агарчи агарчанд мешавам мекунанд
""".split())


def verlaeufe(zaehl, woerter_je_zeit, min_gesamt: int = 20,
              min_erwartet: float = 3.0):
    """Verlauf jedes Wortes über die Zeitabschnitte (Jahrzehnte) und seine Art.

    zaehl: Spalten wort, zeit, n (Vorkommen, ein Wort je Zeitabschnitt einmal); woerter_je_zeit: alle
    Wörter je Zeitabschnitt. Ein Abschnitt ohne Vorkommen gilt nur dann als Fehlen, wenn das Wort dort bei
    seiner Gesamthäufigkeit mindestens min_erwartet Vorkommen erwarten ließe; sonst ist der Abschnitt
    zu klein, um etwas zu sagen.

    Rückgabe je Wort: gesamt, je (je 10.000 im ganzen Zeitraum), art ('durchgehend', 'aufgetaucht',
    'verschwunden', 'luecke' oder ''), staerke (erwartete Vorkommen in den Abschnitten, in denen es fehlt:
    je größer, desto deutlicher das Fehlen) und von/bis der Fehlstrecke.
    """
    import pandas as pd
    zeiten = sorted(woerter_je_zeit.index)
    tab = zaehl.pivot_table(index="wort", columns="zeit", values="n", aggfunc="sum", fill_value=0)
    tab = tab.reindex(columns=zeiten, fill_value=0)
    gesamt = tab.sum(axis=1)
    tab = tab[gesamt >= min_gesamt]
    gesamt = gesamt[tab.index]
    summe = float(woerter_je_zeit.sum())
    erwartet = np.outer(gesamt.to_numpy() / summe, woerter_je_zeit.reindex(zeiten).to_numpy())
    da = tab.to_numpy() > 0
    fehlt = (~da) & (erwartet >= min_erwartet)
    zeilen = []
    for i, wort in enumerate(tab.index):
        d, f, e = da[i], fehlt[i], erwartet[i]
        art, staerke, von, bis = "", 0.0, None, None
        if d.all():
            art = "durchgehend"
        elif d.any():
            erst, letzt = int(np.argmax(d)), len(d) - 1 - int(np.argmax(d[::-1]))
            kandidaten = []
            if erst > 0 and f[:erst].any():
                kandidaten.append(("aufgetaucht", e[:erst][f[:erst]].sum(), 0, erst - 1))
            if letzt < len(d) - 1 and f[letzt + 1:].any():
                kandidaten.append(("verschwunden", e[letzt + 1:][f[letzt + 1:]].sum(), letzt + 1, len(d) - 1))
            # längste Lücke zwischen zwei Abschnitten mit Vorkommen
            j = erst
            while j <= letzt:
                if not d[j]:
                    k = j
                    while not d[k]:
                        k += 1
                    if f[j:k].any():
                        kandidaten.append(("luecke", e[j:k][f[j:k]].sum(), j, k - 1))
                    j = k
                j += 1
            if kandidaten:
                art, staerke, a, b = max(kandidaten, key=lambda x: x[1])
                von, bis = zeiten[a], zeiten[b]
        zeilen.append({"wort": wort, "gesamt": int(gesamt[wort]), "je": JE * gesamt[wort] / summe,
                       "art": art, "staerke": float(staerke), "von": von, "bis": bis})
    return pd.DataFrame(zeilen)
