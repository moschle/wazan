"""The whole-corpus reading by the local model: findings, resuming, no verse text in the output."""
import json
import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W / "scripts" / "import"))
import gesamtlesung as L  # noqa: E402

from wazan import ki  # noqa: E402

VERSE = ["Баҳор омад ба боғу гул шукуфт имрӯз", "Насими субҳ бӯи ёр меорад ба мо",
         "Дили ман аз ғами даврон раҳо гардад", "Ҳама олам пур аз нуру сафо бошад",
         "Ту биё, ки бе ту ин хона хомӯш аст"]


def tsv(datei, zeilen):
    kopf = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"
    aus = [kopf, "1\t1\t0\t0\t0\t0\t0\t0\t1000\t1600\t-1\t"]
    aus += [f"5\t1\t1\t1\t{n}\t1\t100\t{200 + 80 * n}\t700\t30\t90\t{z}" for n, z in enumerate(zeilen, 1)]
    datei.write_text("\n".join(aus), encoding="utf-8")


def test_lauf_findet_und_setzt_fort(tmp_path, monkeypatch):
    korpus = tmp_path / "tajik_corpus" / "corpus"
    korpus.mkdir(parents=True)
    (korpus / "corpus.json").write_text(json.dumps({"poems": [
        {"id": "P1", "title": "", "text": "\n".join(VERSE), "contributor": {"source_filename": "band", "page": 1}}]}),
        encoding="utf-8")
    d = tmp_path / "data" / "ocr_farzona" / "band" / "ocr"
    d.mkdir(parents=True)
    tsv(d / "p0001.tsv", VERSE)
    tsv(d / "p0002.tsv", VERSE)
    monkeypatch.setattr(L.G, "W", tmp_path)
    monkeypatch.setattr(L.G, "KORPUS", korpus)
    monkeypatch.setattr(L.G, "ordner", L.G.ordner)
    monkeypatch.setattr(L.G, "AUS", tmp_path / "aus")
    monkeypatch.setenv("WAZAN_DATEN", "")
    monkeypatch.setattr(L.G, "pdf", lambda band: "band.pdf")
    monkeypatch.setattr(L.G, "doppelseitig", lambda band: False)
    monkeypatch.setattr(L, "bild", lambda band, seite, ziel: ziel / "s.png")
    monkeypatch.setattr(L, "wachhalten", lambda: None)
    monkeypatch.setattr(ki, "erreichbar", lambda url=None: "probe")
    gefragt = []

    def ordnen(bild, zeilen, vorseite=None, url=None):
        gefragt.append(len(zeilen))
        art = "gedicht" if len(gefragt) == 1 else "prosa"
        return {"seitenart": art, "anfaenge": [], "setzt_fort": False, "verzeichnis": [], "pruefart": ki.pruefart("seite_ordnen", "probe")}

    monkeypatch.setattr(ki, "seite_ordnen", ordnen)
    L.lesen()
    funde = (korpus / "gesamtlesung_funde.tsv").read_text(encoding="utf-8").splitlines()
    assert [z.split("\t")[:4] for z in funde[1:]] == [["band", "2", "kein_gedicht", "5"]]
    geschrieben = (korpus / "gesamtlesung.jsonl").read_text(encoding="utf-8") + "".join(funde)
    assert "Баҳор" not in geschrieben
    L.lesen()
    assert len(gefragt) == 2  # a second start reads nothing again
