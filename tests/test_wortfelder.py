"""Prüft, dass wortfelder.py die in „Stille Stürme“ gedruckten Zahlen reproduziert.
Braucht den lokalen Korpus (tajik_corpus/corpus/corpus.json); ohne ihn wird übersprungen."""
import json, logging, sys
from pathlib import Path
import pytest
WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL / "src")); logging.disable(logging.WARNING)
from wazan import wortfelder as wf
KORPUS = WURZEL / "tajik_corpus" / "corpus" / "corpus.json"
SOLL = {"Tūfonhoi sokit": {("садо",): 32, ("садо", "овоз", "сукут"): 41, ("шаб",): 26,   # gedruckt 25: DT36 „Шаб мерасад“ beginnt mit dieser Zeile, bis 2.5.4 als Titel weggelassen
                           ("касе",): 17, ("ғам", "андӯҳ", "танҳо"): 28},
        "Бо аноре ҳамхун": {("шаб",): 7, ("ғам", "андӯҳ", "танҳо"): 14}}

@pytest.mark.skipif(not KORPUS.exists(), reason="lokaler Korpus fehlt")
@pytest.mark.parametrize("werk,woerter,soll", [(w, k, v) for w, d in SOLL.items() for k, v in d.items()])
def test_buchzahlen(werk, woerter, soll):
    c = json.loads(KORPUS.read_text(encoding="utf-8"))
    P = [p for p in c["poems"] if c["works"][p["work_id"]]["title"] == werk]
    n = sum(wf.treffer(p["text"], {"f": list(woerter)})["f"]["gesamt"] for p in P)
    assert n == soll

def test_beugung():
    assert wf.passt("садоҳоям", "садо") and wf.passt("шабе", "шаб")
    assert not wf.passt("шабнам", "шаб") and not wf.passt("ғаму", "ғам")
