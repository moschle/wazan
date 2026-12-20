"""Korrekturen der Importkette stehen im Repo nur nach der Stelle, ohne Verstext."""
import importlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def kette(tmp_path, monkeypatch):
    monkeypatch.setenv("WAZAN_OCR_BASIS", str(tmp_path / "probe"))
    monkeypatch.syspath_prepend(str(ROOT / "scripts/import"))
    for m in ("basis", "korrekturen_stellen"):
        sys.modules.pop(m, None)
    yield tmp_path / "probe", importlib.import_module("basis"), importlib.import_module("korrekturen_stellen")
    for m in ("basis", "korrekturen_stellen"):
        sys.modules.pop(m, None)


def test_hin_und_zurueck(kette):
    ordner, basis, stellen = kette
    (ordner / "band").mkdir(parents=True)
    (ordner / "band/p0003.txt").write_text("12\n— Абв, гд еж\nЗик лмн\n", encoding="utf-8")
    alt = {"band": [{"s": 3, "z": "Абв гд", "a": "neu"}, {"s": 3, "z": "Ӯҳ", "a": "weg"}, {"s": 3, "a": "seite_weg"}]}
    (ordner / "korrekturen.json").write_text(json.dumps(alt), encoding="utf-8")
    stellen.main()
    neu = json.loads((ordner / "korrekturen.json").read_text(encoding="utf-8"))["band"]
    assert neu[0] == {"s": 3, "zeile": 2, "zeichen": 9, "a": "neu"}
    assert neu[1] == {"s": 3, "text": "band:1", "a": "weg"}
    z = [c.get("z") for c in basis.korrekturen()["band"]]
    assert stellen.norm(z[0]) == "абвгд" and z[1:] == ["Ӯҳ", None]


def test_ohne_ocr_seiten(kette):
    ordner, basis, _ = kette
    ordner.mkdir(parents=True)
    (ordner / "korrekturen.json").write_text('{"band": [{"s": 1, "zeile": 4, "zeichen": 5, "a": "weg"}]}')
    assert "z" not in basis.korrekturen()["band"][0]
