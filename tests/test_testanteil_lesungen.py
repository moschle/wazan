"""The held-out share of the readings stays the same when a text is corrected."""
import json

from wazan.testanteil import held_out


def test_share_follows_the_first_hash(tmp_path):
    zeilen = [{"sha256": "e1", "label": "frei"}, {"sha256": "a1", "label": "frei", "sha_vorher": "e1"},
              {"sha256": "f2", "label": "frei", "sha_vorher": "b2"}, {"sha256": "c3", "label": "geb"}]
    (tmp_path / "review.jsonl").write_text("\n".join(map(json.dumps, zeilen)), encoding="utf-8")
    assert [held_out(h, tmp_path) for h in ("e1", "a1", "f2", "b2", "c3")] == [True, True, False, False, False]
