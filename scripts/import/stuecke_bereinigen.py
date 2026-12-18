"""Applies a list of checked corrections to the local corpus: pieces that are no poem (title page, imprint,
running head, editor's note) are removed, and a footnote of the volume at the end of a poem is cut off; the
shortened poem gets its new text hash and is analysed again.

Aufruf: stuecke_bereinigen.py LISTE [--ausfuehren]
LISTE: Name einer JSON-Datei in data/import/ mit {"weg": {id: Grund}, "fussnote_weg": {id: Grund}}.
Ohne --ausfuehren wird nur gezählt. Vorher das Korpus sichern und die Sperre IMPORT.lock nehmen."""
import json
import os
import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(W / "src"))
from wazan.analyzer import EnhancedTajikPoemAnalyzer  # noqa: E402
from wazan.corpus_core import Corpus, analyse_eintragen, apply_reading_check, text_hash  # noqa: E402

IMPORT = W / "data" / "import"
treffer = [e for e in os.listdir(IMPORT) if e == sys.argv[1] and e.endswith(".json")]
if not treffer:
    sys.exit(f"{sys.argv[1]} gibt es in data/import nicht")
liste = json.loads((IMPORT / treffer[0]).read_text(encoding="utf-8"))
c = Corpus(W / "tajik_corpus")
ids = {p["id"] for p in c.data["poems"]}
weg = [i for i in liste.get("weg", {}) if i in ids]
kurz = [i for i in liste.get("fussnote_weg", {}) if i in ids]
print("weg", len(weg), "von", len(liste.get("weg", {})), "| Fußnote ab", len(kurz), "von", len(liste.get("fussnote_weg", {})))
if "--ausfuehren" in sys.argv:
    an = EnhancedTajikPoemAnalyzer(enable_corpus=False)
    for p in c.data["poems"]:
        if p["id"] in kurz:
            z = p["text"].rstrip("\n").split("\n")
            # the last block after an empty line is the footnote; without one it is the last line
            z = z[:len(z) - 1 - z[::-1].index("")] if "" in z else z[:-1]
            p["text"] = "\n".join(z).rstrip()
            p["text_sha256"] = text_hash(p["text"])
            analyse_eintragen(p, an)
    c.data["poems"] = [p for p in c.data["poems"] if p["id"] not in set(weg)]
    apply_reading_check(c.data)
    c.save()
    print("Korpus", len(c.data["poems"]))
