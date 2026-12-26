"""Baut den Wortindex (data/wortindex/) aus dem lokalen Korpus. corpus.json wird nur gelesen.

    python scripts/wortindex_bauen.py
    python scripts/wortindex_bauen.py --nur-grundformen   # nur die Spalte grundform neu, ohne Korpus
"""
import logging
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL / "src"))
logging.disable(logging.WARNING)

from wazan import wortindex as wi  # noqa: E402
from wazan.corpus_core import Corpus  # noqa: E402


def main():
    if "--nur-grundformen" in sys.argv[1:]:
        print(f"{wi.grundformen_neu()} Grundformen geändert -> {wi.ORDNER / wi.FORMEN}")
        return
    if sys.argv[1:]:
        sys.exit(__doc__)
    korpus = WURZEL / "tajik_corpus" / "corpus" / "corpus.json"
    if not korpus.exists():
        sys.exit(f"kein Korpus: {korpus}")
    stand = wi.schreiben(Corpus(WURZEL / "tajik_corpus").data)
    print(f"{stand['gedichte']} Gedichte, {stand['woerter']} Wörter, {stand['wortformen']} Wortformen, "
          f"{stand['zeilen']} Zeilen -> {wi.ORDNER}")


if __name__ == "__main__":
    main()
