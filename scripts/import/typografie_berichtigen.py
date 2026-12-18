"""typografie_berichtigen.py -- Typografische Berichtigungen (wazan.typografie) auf das bestehende
Korpus anwenden. Ohne --ausfuehren nur zählen. Sichert das Korpus vorher; text_sha256 bleibt
die Prüfsumme des erfassten Textes, die Berichtigungen stehen im Feld typografie.

Aufruf: PYTHONPATH=src python scripts/import/typografie_berichtigen.py [--ausfuehren]
"""
import collections
import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WURZEL / "src"))
from wazan.typografie import berichtigen, vermerk  # noqa: E402

KORPUS = WURZEL / "tajik_corpus" / "corpus" / "corpus.json"


def main():
    ausfuehren = "--ausfuehren" in sys.argv
    d = json.loads(KORPUS.read_text(encoding="utf-8"))
    woerter = collections.Counter(w for p in d["poems"] for w in re.findall(r"\w+", p["text"].lower()))
    belegt = {w for w, n in woerter.items() if "ъ" in w and n >= 2}
    summe, gedichte = collections.Counter(), []
    for p in d["poems"]:
        neu, z = berichtigen(p["text"], belegt)
        if z:
            summe.update(z)
            gedichte.append(p["id"])
            if ausfuehren:
                p["text"] = neu
                vermerk(p, z)
    print(f"{len(gedichte)} Gedichte, {dict(summe)}")
    if ausfuehren:
        sicherung = KORPUS.with_name(f"corpus_vor_typografie_{date.today().isoformat()}.json")
        shutil.copy2(KORPUS, sicherung)
        KORPUS.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        print("gesichert:", sicherung.name)


if __name__ == "__main__":
    main()
