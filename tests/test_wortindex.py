"""Wortindex: jedes Vorkommen mit Gedicht-Hash, Erstdruck und allen Abdrucken; Häufigkeiten mit Intervall."""
import json
import logging
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pytest

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL / "src"))
logging.disable(logging.WARNING)
from wazan import wortfelder as wf  # noqa: E402
from wazan import wortindex as wi  # noqa: E402
from wazan.corpus_core import Corpus  # noqa: E402

KORPUS = WURZEL / "tajik_corpus" / "corpus" / "corpus.json"

SHAB = "Шаб омад, шабҳо гузашт\nДар дили ман андар шаб\nЎ мегӯяд: шабнам"
DIGAR = "Рӯз аст ва рӯзҳо\nСамолёт парида рафт"


def korpus(tmp_path):
    c = Corpus(tmp_path / "k")
    c.add_poem(title="Шаб", text=SHAB, author="Шоира", work_title="Аввал",
               work_kw={"publication_year": 1985, "city": "Душанбе"})
    # derselbe Text in einem späteren Band: ein Gedicht, zwei Abdrucke
    c.add_poem(title="Шаб", text=SHAB, author="Шоира", work_title="Куллиёт",
               work_kw={"publication_year": 2004, "city": "Теҳрон"})
    c.add_poem(title="Рӯз", text=DIGAR, author="Шоир", work_title="Дигар",
               work_kw={"publication_year": 1999, "city": "Хуҷанд"},
               contributor={"datierung": {"von": 1990, "bis": 1994}})
    return c.data


def test_jedes_vorkommen_mit_hash(tmp_path):
    data = korpus(tmp_path)
    ziel = tmp_path / "wortindex.sqlite"
    n = wi.bauen(data, ziel, stand="t")
    assert n["gedichte"] == 2
    con = sqlite3.connect(ziel)
    h = data["poems"][0]["text_sha256"]
    bel = con.execute("SELECT beleg, gedruckt, wort, autor, jahr, ort, werk FROM belege WHERE hash = ? "
                      "ORDER BY vers, stelle", (h,)).fetchall()
    assert bel[0] == (f"{h[:16]}.1.1", "Шаб", "шаб", "Шоира", 1985, "Душанбе", "Аввал")
    # ў wird für die Zählung als ӯ gelesen, gedruckt bleibt ў
    assert ("Ў", "ӯ") in [(b[1], b[2]) for b in bel]
    # der Schlüssel ist eindeutig, jedes Wort ein Beleg
    assert len({b[0] for b in bel}) == len(bel) == sum(len(wi.woerter(z)) for z in SHAB.splitlines())
    # zwei Abdrucke, der frühere steht für das Gedicht
    drucke = con.execute("SELECT d.werk, d.jahr, d.ort, d.art, d.erster FROM drucke d JOIN gedichte g USING (nr) "
                         "WHERE g.hash = ? ORDER BY d.jahr", (h,)).fetchall()
    assert drucke == [("Аввал", 1985, "Душанбе", "erst", 1), ("Куллиёт", 2004, "Теҳрон", "wieder", 0)]
    # Datierung als Spanne geht vor dem Druckjahr
    assert con.execute("SELECT jahr, jahr_quelle, druckjahr FROM gedichte WHERE titel = 'Рӯз'").fetchone() == \
        (1992, "spanne", 1999)
    assert wi.aktuell(ziel, "t") and not wi.aktuell(ziel, "anders")


def test_grundform_nur_mit_lexikon():
    gf = wi.Grundformen(["шаб", "рӯз", "ас"])
    assert gf("шабҳо") == "шаб" and gf("рӯзҳоям") == "рӯз"
    assert gf("шабнам") == "шабнам"   # -нам ist keine Endung
    assert gf("аст") == "аст"         # kein Stamm unter drei Buchstaben
    assert gf("бад-он") == "бад-он"


def test_bindestrich_bleibt_ein_wort():
    assert wi.woerter("К-аз эътидоли рабеъӣ, 1926") == ["К-аз", "эътидоли", "рабеъӣ"]


def test_intervall_zieht_gedichte():
    # ein Wort zwanzigmal in einem Gedicht, sonst nie: breites Intervall
    gehaeuft = wi.rate_mit_intervall(np.array([20] + [0] * 19), np.full(20, 100))
    gestreut = wi.rate_mit_intervall(np.array([1] * 20), np.full(20, 100))
    assert gehaeuft[0] == pytest.approx(100) == gestreut[0]
    assert gehaeuft[2] - gehaeuft[1] > 100 and gestreut[2] - gestreut[1] == 0


def test_poisson_und_g2():
    lo, hi = wi.poisson_intervall(0, 10_000)
    assert lo == 0 and hi == pytest.approx(3.689, abs=1e-3)
    # gleich häufig: G² = 0; neu in B: endliches Verhältnis
    assert wi.log_likelihood(10, 1000, 20, 2000) == pytest.approx(0)
    zeile = wi.vergleich({}, 1000, {"нав": 8}, 1000, {}, {"нав": 3}, {}, {"нав": 2})[0]
    assert zeile["a"] == 0 and zeile["log2"] == pytest.approx(np.log2(8.5 / .5))
    assert zeile["g2"] > 3.84


@pytest.mark.skipif(not KORPUS.exists(), reason="lokaler Korpus fehlt")
def test_index_zaehlt_wie_die_wortfelder(tmp_path):
    """Die Zahlen aus „Stille Stürme“ (test_wortfelder) kommen auch aus dem Index."""
    c = json.loads(KORPUS.read_text(encoding="utf-8"))
    werke = {w for w, x in c["works"].items() if x["title"] == "Tūfonhoi sokit"}
    teil = dict(c, poems=[p for p in c["poems"] if p["work_id"] in werke])
    ziel = tmp_path / "wortindex.sqlite"
    wi.bauen(teil, ziel)
    formen = sqlite3.connect(ziel).execute(
        "SELECT w.wort, count(*) FROM vorkommen JOIN woerter w USING (wnr) GROUP BY w.wort").fetchall()
    for woerter, soll in [(("шаб",), 25), (("садо", "овоз", "сукут"), 41), (("касе",), 17)]:
        assert sum(n for f, n in formen if any(wf.passt(f, w) for w in woerter)) == soll
