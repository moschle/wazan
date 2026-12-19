"""Which readings belong to the held-out share. Apart from corpus_core, so that it does not count as a rule."""
from __future__ import annotations

import functools
import json
from pathlib import Path
from typing import Dict

from wazan.corpus_core import VALIDIERUNG


def held_out(sha: str, ordner: Path = VALIDIERUNG) -> bool:
    """True if the reading belongs to the held-out share (hash of the text begins with e or f).

    A corrected text has a new hash; the share must not change with it. Therefore the hash the
    reading was first entered under decides, found by following 'sha_vorher'."""
    vorher = _earlier_hashes(str(ordner))
    gesehen = set()
    while sha in vorher and sha not in gesehen:
        gesehen.add(sha)
        sha = vorher[sha]
    return sha[:1] in ("e", "f")


@functools.lru_cache(maxsize=4)
def _earlier_hashes(ordner: str) -> Dict[str, str]:
    r, g, zeilen = Path(ordner) / "review.jsonl", Path(ordner) / "farzona_metrum_gold.json", []
    if r.exists():
        zeilen += [json.loads(z) for z in r.read_text(encoding="utf-8").splitlines() if z.strip()]
    if g.exists():
        for stichprobe in json.loads(g.read_text(encoding="utf-8")).get("stichproben", {}).values():
            zeilen += stichprobe
    return {z["sha256"]: z["sha_vorher"] for z in zeilen if z.get("sha256") and z.get("sha_vorher")}
