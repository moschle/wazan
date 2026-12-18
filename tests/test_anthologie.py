"""An anthology is one work: its poems keep their own poets, the work belongs to the editor. Statistics per
poet count by poem, per work by work; the timeline names the poets, not the editor."""
import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W / "src"))
from wazan.corpus_analysis import group_poems  # noqa: E402
from wazan.corpus_core import Corpus  # noqa: E402

TEXT = "якум мисраъ\nдуюм мисраъ\nсеюм мисраъ"


def anthologie(tmp_path):
    c = Corpus(tmp_path)
    for i, dichter in enumerate(["Рӯдакӣ", "Камол", "Камол", "Ҳамдӣ"]):
        c.add_poem(title=f"Шеър {i}", text=f"{TEXT}\n{i}", author=dichter, work_title="Намуна",
                   work_author="Айнӣ", work_kw={"publication_year": 1926, "anthology": True})
    return c


def test_eine_anthologie_ist_ein_werk(tmp_path):
    c = anthologie(tmp_path)
    assert len(c.data["works"]) == 1
    w = next(iter(c.data["works"].values()))
    assert w["anthology"] and c.data["authors"][w["author_id"]]["name"] == "Айнӣ"
    assert {c.data["authors"][p["author_id"]]["name"] for p in c.data["poems"]} == {"Рӯдакӣ", "Камол", "Ҳамдӣ"}


def test_zaehlung_nach_dichter_und_werk(tmp_path):
    c = anthologie(tmp_path)
    nach_dichter = {k: len(v) for k, v in group_poems(c, "author").items()}
    assert nach_dichter == {"Рӯдакӣ": 1, "Камол": 2, "Ҳамдӣ": 1}
    assert {k: len(v) for k, v in group_poems(c, "work").items()} == {"Намуна": 4}


def test_zeitachse_nennt_die_dichter(tmp_path):
    c = anthologie(tmp_path)
    (jahr,) = c.timeline()
    assert jahr["authors"] == ["Камол", "Рӯдакӣ", "Ҳамдӣ"] and jahr["poem_count"] == 4


def test_ohne_herausgeber_bleibt_alles_beim_alten(tmp_path):
    c = Corpus(tmp_path)
    c.add_poem(title="Ш", text=TEXT, author="А", work_title="Б")
    (w,) = c.data["works"].values()
    assert w["author_id"] == c.data["poems"][0]["author_id"] and not w["anthology"]
