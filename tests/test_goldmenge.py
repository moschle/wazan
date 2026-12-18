"""Public gold set (data/goldmenge) and reproducibility of results (rules hash, PYTHONHASHSEED)."""
import json
import os
import subprocess
import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W / "scripts" / "pruefung"))

from goldmenge_bauen import muster  # noqa: E402
from goldmenge_pruefen import familie_von_muster  # noqa: E402
from wazan.corpus_core import regelstand, software_version  # noqa: E402
from wazan.persian_meters import MUSTER, grundmass  # noqa: E402


def test_ganjoor_label_to_pattern():
    assert muster("فعولن فعولن فعولن فعل (متقارب مثمن محذوف یا وزن شاهنامه)") == "SLLSLLSLLSL"
    assert muster("فاعلاتن فاعلاتن فاعلن (رمل مسدس محذوف یا وزن مثنوی)") == "LSLLLSLLLSL"
    assert muster("مفعول مفاعیل مفاعیل فعل (وزن رباعی)") == "LLSSLLSSLLSSL"
    assert muster("فعولن ناشناخته") is None


def test_gold_pattern_family():
    assert familie_von_muster("SLLSLLSLLSL", MUSTER, grundmass) == grundmass("mutaqārib musamman maḥdhūf")
    assert familie_von_muster("LSLLLSLLLSL", MUSTER, grundmass) == grundmass("ramal musaddas maḥdhūf")
    assert familie_von_muster("SSSSSSSS", MUSTER, grundmass) is None


def test_gold_set_files_match_their_hashes():
    import hashlib
    q = json.loads((W / "data" / "goldmenge" / "quellen.json").read_text(encoding="utf-8"))
    for name, sha in q["sha256"].items():
        assert hashlib.sha256((W / "data" / "goldmenge" / name).read_bytes()).hexdigest() == sha


def test_rules_hash_names_switches(monkeypatch):
    monkeypatch.delenv("TPA_LEXIKON", raising=False)
    ohne = regelstand()
    assert ohne["hash"] == regelstand()["hash"]
    monkeypatch.setenv("TPA_LEXIKON", "1")
    mit = regelstand()
    assert mit["schalter"] == {"TPA_LEXIKON": "1"} and mit["hash"] != ohne["hash"]
    assert software_version().endswith(" TPA_LEXIKON=1")


def test_analysis_does_not_depend_on_hash_seed():
    code = ("import json,sys; sys.path.insert(0,'src'); from dataclasses import asdict;"
            "from pathlib import Path; from wazan.analyzer import EnhancedTajikPoemAnalyzer as A;"
            "a=A(enable_corpus=False);"
            "print(json.dumps([asdict(a.analyze_poem(p.read_text(encoding='utf-8')))"
            " for p in sorted(Path('examples').glob('*.txt'))],default=str,sort_keys=True))")
    out = []
    for seed in ("1", "2"):
        env = {k: v for k, v in os.environ.items() if not k.startswith("TPA_")}
        env["PYTHONHASHSEED"] = seed
        out.append(subprocess.run([sys.executable, "-c", code], cwd=W, env=env, capture_output=True, text=True,
                                  check=True).stdout)
    assert out[0] == out[1]
