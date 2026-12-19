"""validierung.py -- check the computed status against the readings, from public files only.

Joins tajik_corpus/exports/features_public.json with data/validierung/ by SHA-256, so it runs on
a fresh clone without poem texts. Uses meter_status_auto (the computation before any reading)
and reports agreement on free verse vs. bound verse:
  - per set: Farzona development sample (seed 2026) and Farzona held-out sample (seed 7), both
    scanned by a language model and not checked by a person; Dilorom hand count (Stille Stürme,
    appendix B; the only count by a person); readings by hand entered in the app
  - all human readings (without the Farzona samples), split into the development and the
    held-out share: held-out = hash of the text as first read beginning with e or f; rules are tuned on the
    development share only
  - LLM readings (review.jsonl and the Farzona samples, not checked by a person) against the human readings where both exist
Unclear labels ('?', 'ocr') are left out. A reading whose hash is missing from the export, or a poem
without meter_status_auto, stops the script with an error instead of being skipped."""
import sys
import json
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
V = W / "data" / "validierung"
sys.path.insert(0, str(W / "src"))
from wazan.testanteil import held_out  # noqa: E402
exp = json.loads((W / "tajik_corpus/exports/features_public.json").read_text(encoding="utf-8"))
auto = {p["text_sha256"]: p["features"].get("meter_status_auto") for p in exp["poems"]}
UNKLAR = {"?", "ocr"}

gold = json.loads((V / "farzona_metrum_gold.json").read_text(encoding="utf-8"))["stichproben"]
MASCHINE = ("farzona_entwicklung (seed 2026, read by a language model)",
            "farzona_test (seed 7, read by a language model)")
sets = {MASCHINE[0]: gold.get("2026", []),
        MASCHINE[1]: gold.get("7", []),
        "dilorom_handzaehlung": json.loads((V / "dilorom_handzaehlung.json").read_text(encoding="utf-8"))["labels"]}
llm, hand_app = {}, {}
for z in (V / "review.jsonl").read_text(encoding="utf-8").splitlines():
    if z.strip():
        d = json.loads(z)
        if d["label"] in UNKLAR:
            continue
        if d.get("geprueft_von_mensch"):
            hand_app[d["sha256"]] = {"sha256": d["sha256"], "label": d["label"]}  # the later one wins
        else:
            llm[d["sha256"]] = d["label"]
# readings by hand entered in the app (review page); same weight as the hand counts above
schon = {r["sha256"] for name, rows in sets.items() if name not in MASCHINE
         for r in rows if r["label"] not in UNKLAR}  # ?/ocr: the app reading counts
sets["readings by hand in the app (review.jsonl)"] = [r for k, r in hand_app.items() if k not in schon]


def zeile(name, paare):
    tp = sum(a and b for a, b in paare); fp = sum(a and not b for a, b in paare)
    fn = sum(b and not a for a, b in paare); n = len(paare)
    ok = sum(a == b for a, b in paare)
    pr = f"{tp / (tp + fp):.1%}" if tp + fp else "-"
    re_ = f"{tp / (tp + fn):.1%}" if tp + fn else "-"
    if not n:
        print(f"| {name} | 0 | - | - | - |")
        return
    print(f"| {name} | {n} | {ok} ({ok / n:.1%}) | {pr} | {re_} |")


print("| set | n | agreement | precision free verse | recall free verse |\n|---|---|---|---|---|")
fehlt = [r["sha256"] for rows in sets.values() for r in rows
         if r["label"] not in UNKLAR and auto.get(r["sha256"]) is None]
if fehlt:
    sys.exit(f"{len(fehlt)} readings have no computed status in features_public.json, e.g. {fehlt[0][:12]}")
alle, dev, test = [], [], []
for name, rows in sets.items():
    p = []
    for r in rows:
        if r["label"] in UNKLAR:
            continue
        paar = (auto[r["sha256"]] == "free_verse", r["label"] == "frei")
        p.append(paar)
        if name not in MASCHINE:
            (test if held_out(r["sha256"]) else dev).append(paar)
    if name not in MASCHINE:
        alle += p
    zeile(name, p)
zeile("all human readings", alle)
zeile("development share (all human readings)", dev)
zeile("held-out share (hash e/f)", test)
human = {r["sha256"]: r["label"] for name, rows in sets.items() if name not in MASCHINE
         for r in rows if r["label"] not in UNKLAR}
farzona = {r["sha256"]: r["label"] for name in MASCHINE for r in sets[name] if r["label"] not in UNKLAR}
maschine = {**llm, **farzona}  # as in reading_records: the sample is read after review.jsonl
both = [(maschine[k] == "frei", human[k] == "frei") for k in maschine if k in human]
if both:
    zeile("llm reading vs. human reading", both)
print(f"\nllm readings in total: {len(llm)} in review.jsonl and {len(set(farzona) - set(llm))} in the Farzona samples "
      "(not checked by a person)")
