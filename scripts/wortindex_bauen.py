"""Baut den Wortindex (data/wortindex/) aus dem lokalen Korpus. corpus.json wird nur gelesen.

    python scripts/wortindex_bauen.py [--ziel ORDNER]
"""
import argparse
import logging
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL / "src"))
logging.disable(logging.WARNING)

from wazan import wortindex as wi  # noqa: E402
from wazan.corpus_core import Corpus  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ziel", type=Path, default=wi.ORDNER)
    a = ap.parse_args()
    korpus = WURZEL / "tajik_corpus" / "corpus" / "corpus.json"
    if not korpus.exists():
        sys.exit(f"kein Korpus: {korpus}")
    stand = wi.schreiben(Corpus(WURZEL / "tajik_corpus").data, a.ziel)
    print(f"{stand['gedichte']} Gedichte, {stand['woerter']} Wörter, {stand['wortformen']} Wortformen, "
          f"{stand['zeilen']} Zeilen -> {a.ziel}")


if __name__ == "__main__":
    main()
