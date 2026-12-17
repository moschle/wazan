"""A new poem gets the next free P-number, also after a poem has been removed."""
import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W / "src"))
from wazan.corpus_core import Corpus  # noqa: E402


def test_next_id_after_removal(tmp_path):
    c = Corpus(tmp_path)
    ids = [c.add_poem(title=str(i), text=f"мисраъ {i}\nдуюм {i}", author="А", work_title="Аввал") for i in range(3)]
    assert ids == ["P0001", "P0002", "P0003"]
    c.data["poems"] = [p for p in c.data["poems"] if p["id"] != "P0001"]
    c.data["poems"].append(dict(c.data["poems"][0], id="DT01", text_sha256="x"))
    nav = c.add_poem(title="нав", text="мисраи нав\nдуюм", author="А", work_title="Аввал")
    assert nav == "P0004"
    assert len({p["id"] for p in c.data["poems"]}) == len(c.data["poems"])
