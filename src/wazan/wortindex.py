"""Wortindex: jedes Wort des Korpus mit seinem Auftreten.

Jedes Vorkommen eines Wortes ist ein Beleg mit eigenem Schlüssel
``<Gedicht-Hash, 16 Zeichen>.<Vers>.<Stelle>``. Der Gedicht-Hash ist ``text_sha256``, der Hash des Textes
wie erfasst (corpus_core.text_hash); er ändert sich nicht, wenn das Gedicht eine andere Nummer, einen
anderen Titel oder einen weiteren Abdruck bekommt. Über ihn hängt jeder Beleg an Gedicht, Dichter:in,
Jahr, Ort und Band, und an jedem weiteren Band, der das Gedicht abdruckt.

Der Index ist eine SQLite-Datei neben dem Korpus (tajik_corpus/wortindex.sqlite, nicht im Repo, weil
die Belege den Wortlaut der Gedichte wiederherstellen). Sie lässt sich mit jedem SQLite-Werkzeug,
mit pandas oder in der App lesen; die Tabellen beschreibt SCHEMA. corpus.json wird nur gelesen.

Gezählt werden die Verse ohne Titel und Widmung, wie bei den Wortfeldern. Die Wortform für Suche
und Zählung ist klein geschrieben und typografisch angeglichen (ў als ӯ, й am Wortende nach
Konsonant als ӣ; analyzer.angleichen); die gedruckte Form bleibt im Beleg erhalten. Die Grundform
ist ein Vorschlag: steht die Wortform im Lexikon, sie selbst; sonst der längste Stamm (mindestens
drei Buchstaben), der nach Abtrennen der Endungen der Wortfelder (Plural, Izofa, Possessiv, Kasus,
Kopula, Komparation) im Lexikon steht; ohne Lexikontreffer die Wortform.
"""
from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np

from wazan import WURZEL
from wazan.corpus_core import abdruck_arten

DATEI = WURZEL / "tajik_corpus" / "wortindex.sqlite"
FORMAT = 1  # erhöhen, wenn sich das Schema oder die Zählung ändert: der Index wird dann neu gebaut

SCHEMA = """
CREATE TABLE meta (schluessel TEXT PRIMARY KEY, wert TEXT);
-- ein Gedicht: Jahr, Ort und Band seines Erstdrucks
CREATE TABLE gedichte (
  nr INTEGER PRIMARY KEY,       -- nur innerhalb dieser Datei; nach außen gilt der Hash
  hash TEXT UNIQUE,             -- text_sha256, stabil
  gedicht_id TEXT, titel TEXT,
  autor_id TEXT, autor TEXT,
  werk_id TEXT, werk TEXT, ort TEXT,
  druckjahr INTEGER,            -- Jahr des Erstdrucks im Korpus
  datiert_von INTEGER, datiert_bis INTEGER,   -- Datierung des Gedichts, falls erschlossen
  jahr INTEGER,                 -- Jahr für Zeitreihen: Datierung (Mitte der Spanne), sonst Erstdruck
  jahr_quelle TEXT,             -- 'datiert', 'spanne' oder 'erstdruck'
  einstufung TEXT,              -- meter_status
  art TEXT,                     -- 'erst', 'fassung' (Fassung eines früheren Gedichts), 'wieder'
  verse INTEGER, woerter INTEGER
);
-- jeder Band, der ein Gedicht abdruckt, der Erstdruck eingeschlossen
CREATE TABLE drucke (
  nr INTEGER, werk_id TEXT, werk TEXT, autor_werk TEXT, jahr INTEGER, ort TEXT,
  art TEXT,                     -- 'erst', 'fassung', 'wieder'
  erster INTEGER,               -- 1: dieser Druck steht für das Gedicht, wenn jedes Gedicht einmal zählt
  PRIMARY KEY (nr, werk_id)
);
-- jede Wortform einmal
CREATE TABLE woerter (
  wnr INTEGER PRIMARY KEY,
  wort TEXT UNIQUE,             -- klein, angeglichen
  grundform TEXT
);
CREATE INDEX woerter_grundform ON woerter (grundform);
-- jedes Vorkommen eines Wortes
CREATE TABLE vorkommen (
  nr INTEGER, vers INTEGER, stelle INTEGER,
  wnr INTEGER,
  gedruckt TEXT,                -- wie im Text, wo es von der Wortform abweicht
  PRIMARY KEY (nr, vers, stelle)
) WITHOUT ROWID;
CREATE INDEX vorkommen_wort ON vorkommen (wnr);
CREATE TABLE verse (nr INTEGER, vers INTEGER, text TEXT, PRIMARY KEY (nr, vers)) WITHOUT ROWID;
-- die Belege lesbar: Schlüssel <Gedicht-Hash, 16 Zeichen>.<Vers>.<Stelle>, Wort, Gedicht, Dichter:in, Jahr, Ort, Band
CREATE VIEW belege AS
  SELECT substr(g.hash, 1, 16) || '.' || v.vers || '.' || v.stelle AS beleg,
         g.hash, v.vers, v.stelle, coalesce(v.gedruckt, w.wort) AS gedruckt, w.wort, w.grundform,
         g.gedicht_id, g.titel, g.autor, g.jahr, g.ort, g.werk, g.druckjahr, g.einstufung, g.art
  FROM vorkommen v JOIN woerter w USING (wnr) JOIN gedichte g USING (nr);
"""

# Wörter aus Buchstaben, auch mit Bindestrich verbunden (к-аз, бад-он)
WORT = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")


def woerter(vers: str) -> List[str]:
    return WORT.findall(vers)


def normal(form: str) -> str:
    from wazan.analyzer import angleichen
    return angleichen(form).lower()


class Grundformen:
    """Grundform als Vorschlag: die Form selbst, wenn sie im Lexikon steht, sonst der längste Stamm im
    Lexikon nach Abtrennen bekannter Endungen."""

    def __init__(self, lexikon: Optional[Iterable[str]] = None):
        if lexikon is None:
            pfad = WURZEL / "data" / "tajik_lexicon.json"
            lexikon = json.loads(pfad.read_text(encoding="utf-8")) if pfad.exists() else []
        self.lexikon = {w.lower() for w in lexikon}
        from wazan.wortfelder import ENDUNGEN
        self.endungen = ENDUNGEN
        self._cache: Dict[str, str] = {}

    def __call__(self, wort: str) -> str:
        g = self._cache.get(wort)
        if g is None:
            g = self._cache[wort] = self._suchen(wort)
        return g

    def _staemme(self, wort: str, tiefe: int = 0):
        if tiefe > 3:
            return
        for e in self.endungen:
            if wort.endswith(e) and len(wort) - len(e) >= 3:
                s = wort[: -len(e)]
                yield s
                yield from self._staemme(s, tiefe + 1)

    def _suchen(self, wort: str) -> str:
        if "-" in wort or wort in self.lexikon:
            return wort
        treffer = [s for s in self._staemme(wort) if s in self.lexikon]
        return max(treffer, key=len) if treffer else wort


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


def bauen(data: Dict, ziel: Path = DATEI, stand: str = "") -> Dict[str, int]:
    """Baut den Index aus den Korpusdaten neu (in eine Zwischendatei, dann ersetzt)."""
    from wazan.wortfelder import gedichtkoerper
    works, authors = data.get("works", {}), data.get("authors", {})
    index = {p["id"]: p for p in data.get("poems", [])}
    gf = Grundformen()
    tmp = ziel.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(tmp)
    con.executescript(SCHEMA)
    n_belege = 0
    gesehen = set()
    wnr: Dict[str, int] = {}
    for p in data.get("poems", []):
        h = p.get("text_sha256")
        if not h or h in gesehen:
            continue
        gesehen.add(h)
        arten = abdruck_arten(p, data, index)
        wid0, art0 = arten[0]
        w0 = works.get(wid0, {})
        von, bis, jahr, quelle = datierung(p, _jahr(w0))
        verse = gedichtkoerper(p.get("text", ""))
        nr = len(gesehen)
        belege, zeilen = [], []
        for v, vers in enumerate(verse, 1):
            zeilen.append((nr, v, vers.strip()))
            for s, form in enumerate(woerter(vers), 1):
                wort = normal(form)
                if wort not in wnr:
                    wnr[wort] = len(wnr) + 1
                    con.execute("INSERT INTO woerter VALUES (?,?,?)", (wnr[wort], wort, gf(wort)))
                belege.append((nr, v, s, wnr[wort], None if form == wort else form))
        con.executemany("INSERT INTO vorkommen VALUES (?,?,?,?,?)", belege)
        con.executemany("INSERT INTO verse VALUES (?,?,?)", zeilen)
        n_belege += len(belege)
        f = p.get("features") or {}
        con.execute("INSERT INTO gedichte VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            nr, h, p["id"], p.get("title", ""), p.get("author_id"),
            authors.get(p.get("author_id"), {}).get("name", "?"),
            wid0, w0.get("title", "?"), w0.get("city") or "", _jahr(w0), von, bis, jahr, quelle,
            f.get("meter_status"), art0, len(verse), len(belege)))
        for i, (wid, art) in enumerate(arten):
            w = works.get(wid, {})
            con.execute("INSERT OR IGNORE INTO drucke VALUES (?,?,?,?,?,?,?,?)", (
                nr, wid, w.get("title", "?"), authors.get(w.get("author_id"), {}).get("name", ""),
                _jahr(w), w.get("city") or "", art, int(i == 0 and art != "wieder")))
    con.executemany("INSERT INTO meta VALUES (?,?)", [
        ("format", str(FORMAT)), ("stand", stand), ("gedichte", str(len(gesehen))), ("belege", str(n_belege))])
    con.commit()
    con.close()
    tmp.replace(ziel)
    return {"gedichte": len(gesehen), "belege": n_belege}


def korpus_stand(korpus_datei: Path) -> str:
    """Kennung des Korpusstands: Größe und Änderungszeit von corpus.json."""
    s = korpus_datei.stat()
    return f"{s.st_size}:{int(s.st_mtime)}"


def aktuell(ziel: Path, stand: str) -> bool:
    if not ziel.exists():
        return False
    try:
        con = sqlite3.connect(f"file:{ziel}?mode=ro", uri=True)
        meta = dict(con.execute("SELECT schluessel, wert FROM meta").fetchall())
        con.close()
    except sqlite3.Error:
        return False
    return meta.get("format") == str(FORMAT) and meta.get("stand") == stand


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


def vergleich(a: Counter, na: int, b: Counter, nb: int, gedichte_a: Counter, gedichte_b: Counter,
              dichter_a: Counter, dichter_b: Counter) -> List[Dict]:
    """Je Wort: Häufigkeit in A und B je 10.000 Wörter mit Intervall, Verhältnis, G² und Streuung."""
    zeilen = []
    for w in set(a) | set(b):
        ka, kb = a.get(w, 0), b.get(w, 0)
        ra, rb = JE * ka / na if na else 0.0, JE * kb / nb if nb else 0.0
        la, ha = poisson_intervall(ka, na)
        lb, hb = poisson_intervall(kb, nb)
        # Verhältnis B zu A, log2, mit 0,5 geglättet, damit neue und verschwundene Wörter endlich bleiben
        lr = float(np.log2(((kb + .5) / nb) / ((ka + .5) / na))) if na and nb else float("nan")
        zeilen.append({"wort": w, "a": ka, "b": kb, "a_je": ra, "a_lo": la, "a_hi": ha,
                       "b_je": rb, "b_lo": lb, "b_hi": hb, "log2": lr,
                       "g2": log_likelihood(ka, na, kb, nb) if na and nb else float("nan"),
                       "gedichte_a": gedichte_a.get(w, 0), "gedichte_b": gedichte_b.get(w, 0),
                       "dichter_a": dichter_a.get(w, 0), "dichter_b": dichter_b.get(w, 0)})
    return zeilen
