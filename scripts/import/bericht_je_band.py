"""bericht_je_band.py -- Eine Zeile je Band: Umfang, Einstufung, Zeilenabgleich, Verzeichnis, Prüfart, Wortlaut, offene Stellen.

Fasst die Listen aus data/import/ und das lokale Korpus zusammen und schreibt data/import/bericht_je_band.tsv.
Enthält keinen Verstext."""
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
D = W / "data" / "import"
KURZ = {"durch Skript (": "nur_skript", "von Sonnet": "sonnet_gelesen", "Grenzen vom": "staerkeres_modell",
        "vom stärkeren": "staerkeres_modell", "nachgetragen und": "nachgetragen_geteilt",
        "nachgetragen, einmal": "nachgetragen_am_bild"}


def tsv(datei):
    with open(D / datei, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def zeilen():
    sys.path.insert(0, str(W / "src"))
    from wazan.corpus_core import oeffentlich
    korpus = oeffentlich(json.loads((W / "tajik_corpus/corpus/corpus.json").read_text(encoding="utf-8")))
    je = defaultdict(list)
    for p in korpus["poems"]:
        je[p["contributor"].get("source_filename") or "ohne Angabe"].append(p)
    abd = {r["band"]: r for r in tsv("abdeckung.tsv")}
    ver = {r["ordner"]: r for r in tsv("verzeichnis/uebersicht.tsv")}
    wort = {r["band"]: r for r in tsv("wortstichprobe_2026-12-19.tsv")}
    with open(D / "pruefart_2026-12-19.tsv", encoding="utf-8") as f:
        art = dict(z.rstrip("\n").split("\t")[:2] for z in f if "\t" in z)
    warte = Counter(r["werk"] for r in tsv("gegenkontrolle/warteschlange.tsv") if r["status"] == "offen")
    for band in sorted(je, key=lambda b: (korpus["works"][je[b][0]["work_id"]]["title"], b)):
        ps = je[band]
        werk = korpus["works"][ps[0]["work_id"]]
        st = Counter(p["features"].get("meter_status") for p in ps)
        pa = Counter(next((k for a, k in KURZ.items() if art.get(p["id"], "").startswith(a)), "ohne_vermerk") for p in ps)
        a, v, w = abd.get(band, {}), ver.get(band, {}), wort.get(band, {})
        yield {
            "band": band, "dichter": korpus["authors"][werk["author_id"]]["name"], "titel": werk["title"],
            "gruppe": werk.get("gruppe", ""), "gedichte": len(ps), "einzelverse": sum(p.get("form") == "einzelvers" for p in ps),
            "frei": st["free_verse"], "gebunden": st["identified"], "nicht_erkannt": st["detection_failed"],
            "verszeilen_gedruckt": a.get("verszeilen", ""), "ohne_gegenstueck": a.get("fehlend", ""), "anteil_im_korpus": a.get("anteil", ""),
            "verzeichnis_eintraege": v.get("eintraege", ""),
            **{k: pa[k] for k in ("nur_skript", "sonnet_gelesen", "staerkeres_modell", "nachgetragen_geteilt", "nachgetragen_am_bild", "ohne_vermerk")},
            "berichtigte_woerter": w.get("berichtigte_woerter", ""), "stichprobe_woerter": w.get("stichprobe_woerter", ""),
            "stichprobe_fehler": w.get("fehler", ""),
            "unsichere_stellen": sum(len(p.get("unsicherheiten") or []) for p in ps), "warteschlange": warte[band]}


if __name__ == "__main__":
    R = list(zeilen())
    with open(D / "bericht_je_band.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(R[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(R)
    for k in R[0]:
        if isinstance(R[0][k], int):
            print(k, sum(r[k] for r in R))
    print(len(R), "Bände ->", D / "bericht_je_band.tsv")
