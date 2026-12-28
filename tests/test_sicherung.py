"""Sicherungen des Korpus: komprimiert, geprüft, zurückspielbar."""
import json
import os

import pytest

from wazan import sicherung as S


@pytest.fixture(params=["vorgabe", "gzip"])
def korpus(tmp_path, monkeypatch, request):
    if request.param == "gzip":
        monkeypatch.setattr(S, "zstd", None)
    p = tmp_path / "corpus.json"
    p.write_text(json.dumps({"poems": [{"id": f"P{i}", "text": "Эй булбули шӯрида"} for i in range(500)]},
                            ensure_ascii=False), encoding="utf-8")
    os.utime(p, (1_700_000_000, 1_700_000_000))
    return p


def test_sichern_und_lesen(korpus):
    s = S.sichern(korpus, "probe", "2026-12-28")
    assert s.name == "corpus_vor_probe_2026-12-28.json" + (".zst" if S.zstd else ".gz")
    assert s.stat().st_size < korpus.stat().st_size / 5
    assert int(s.stat().st_mtime) == 1_700_000_000
    with S.oeffnen(s) as f:
        assert f.read() == korpus.read_bytes()
    assert S.lesen(s) == S.lesen(korpus)
    assert S.liste(korpus.parent) == [s]
    assert not list(korpus.parent.glob("*.teil"))


def test_ueberschreibt_nie(korpus):
    """Auch eine alte, nicht komprimierte Sicherung gleichen Namens belegt den Namen."""
    alt = korpus.with_name("corpus_vor_probe_2026-12-28.json")
    alt.write_text("alt")
    erste, zweite = (S.sichern(korpus, "probe", "2026-12-28") for _ in range(2))
    assert alt.read_text() == "alt"
    assert erste.name.startswith("corpus_vor_probe_2026-12-28_2.") and zweite.name.startswith("corpus_vor_probe_2026-12-28_3.")


def test_finden_unter_altem_namen(korpus):
    s = S.sichern(korpus, "probe", "2026-12-28")
    assert S.finden("corpus_vor_probe_2026-12-28.json", korpus.parent) == s
    assert S.finden("corpus_vor_probe_2026-12-28", korpus.parent) == s
    for name in ("corpus_vor_anderes.json", "../corpus.json"):
        with pytest.raises(FileNotFoundError):
            S.finden(name, korpus.parent)


def test_zurueckspielen_sichert_den_jetzigen_stand(korpus):
    alt = korpus.read_bytes()
    s = S.sichern(korpus, "probe")
    korpus.write_text('{"poems": []}', encoding="utf-8")
    jetzt = S.zurueckspielen(s, korpus)
    assert korpus.read_bytes() == alt
    assert S.lesen(jetzt) == {"poems": []}
    assert s.exists()


def test_beschaedigte_sicherung_ersetzt_nichts(korpus, capsys):
    alt = korpus.read_bytes()
    s = S.sichern(korpus, "probe")
    s.write_bytes(s.read_bytes()[:-20])
    assert S.main(["--korpus", str(korpus), "zurueck", s.name, "--ausfuehren"]) == 1
    assert "Fehler" in capsys.readouterr().err
    assert korpus.read_bytes() == alt
    assert sorted(p.name for p in korpus.parent.iterdir()) == sorted(["corpus.json", s.name])


def test_ungleiche_sicherung_wird_verworfen(korpus, monkeypatch):
    summen = iter(["a", "b"])
    monkeypatch.setattr(S, "_kopieren", lambda *a: next(summen))
    with pytest.raises(RuntimeError, match="gleicht dem Original nicht"):
        S.sichern(korpus, "probe")
    assert [p.name for p in korpus.parent.iterdir()] == ["corpus.json"]


def test_aufruf(korpus, capsys):
    k = ["--korpus", str(korpus)]
    assert S.main([*k, "anlegen", "probe"]) == 0
    assert S.main([*k, "anlegen", "../weg"]) == 1
    name = S.liste(korpus.parent)[0].name
    assert S.main([*k, "zurueck", name]) == 0
    assert "500 Gedichte" in capsys.readouterr().out
    ziel = korpus.with_name("ausgepackt.json")
    assert S.main([*k, "entpacken", name, str(ziel)]) == 0
    assert ziel.read_bytes() == korpus.read_bytes()
    assert S.main([*k, "entpacken", name, str(ziel)]) == 1   # vorhandene Datei bleibt
