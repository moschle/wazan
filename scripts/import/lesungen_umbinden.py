"""Bindet die Lesungen (review.jsonl, farzona_metrum_gold.json) an die berichtigten Texte.

Die Lesungen hängen am Hash des Textes. Werden Wörter berichtigt, ändert sich der Hash und die Lesung
ginge verloren. Das Gedicht ist dasselbe, also gilt sein Befund weiter: review.jsonl erhält eine neue
Zeile mit `sha_vorher`, die alte bleibt stehen; in der Stichprobe wird der Hash ersetzt.

    python scripts/import/lesungen_umbinden.py <Korpus vor der Berichtigung> [--ausfuehren]
"""
import json
import sys
from pathlib import Path

W = Path(__file__).resolve().parents[2]
V = W / "data/validierung"


def main():
    lies = lambda f: {p["id"]: p["text_sha256"] for p in json.loads(Path(f).read_text(encoding="utf-8"))["poems"]}  # noqa: E731
    alt, neu = lies(sys.argv[1]), lies(W / "tajik_corpus/corpus/corpus.json")
    um = {h: (i, neu[i]) for i, h in alt.items() if i in neu and neu[i] != h}
    r = V / "review.jsonl"
    zeilen = [json.loads(z) for z in r.read_text(encoding="utf-8").splitlines() if z.strip()]
    da = {z["sha256"] for z in zeilen}
    dazu = [z | {"id": um[z["sha256"]][0], "sha256": um[z["sha256"]][1], "sha_vorher": z["sha256"]}
            for z in zeilen if z["sha256"] in um and um[z["sha256"]][1] not in da]
    g = V / "farzona_metrum_gold.json"
    gold, n = json.loads(g.read_text(encoding="utf-8")), 0
    for stichprobe in gold["stichproben"].values():
        for d in stichprobe:
            if d["sha256"] in um:
                d["sha_vorher"] = d.get("sha_vorher", d["sha256"])  # decides about the held-out share
                d["sha256"], n = um[d["sha256"]][1], n + 1
    print(f"{len(um)} Gedichte mit neuem Text, {len(dazu)} Lesungen und {n} Stichprobeneinträge umgebunden")
    if "--ausfuehren" in sys.argv:
        with r.open("a", encoding="utf-8") as f:
            f.writelines(json.dumps(z, ensure_ascii=False) + "\n" for z in dazu)
        g.write_text(json.dumps(gold, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
