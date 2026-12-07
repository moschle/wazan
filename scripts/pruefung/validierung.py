"""validierung.py -- check the computed status against the readings, from public files only.

Joins tajik_corpus/exports/features_public.json with data/validierung/ by SHA-256, so it runs on
a fresh clone without poem texts. Uses meter_status_auto (the computation before any reading)
and reports agreement on free verse vs. bound verse:
  - per human set: Farzona development sample (seed 2026), Farzona held-out sample (seed 7),
    Dilorom hand count ('Stille Stürme', appendix B)
  - LLM readings (review.jsonl, not checked by a person) against the human readings where both exist
Unclear labels ('?', 'ocr') are left out."""
import json
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
V = W / "data" / "validierung"
exp = json.loads((W / "tajik_corpus/exports/features_public.json").read_text(encoding="utf-8"))
auto = {p["text_sha256"]: p["features"].get("meter_status_auto") for p in exp["poems"]}
UNKLAR = {"?", "ocr"}

gold = json.loads((V / "farzona_metrum_gold.json").read_text(encoding="utf-8"))["stichproben"]
sets = {"farzona_entwicklung (seed 2026)": gold.get("2026", []),
        "farzona_test (seed 7)": gold.get("7", []),
        "dilorom_handzaehlung": json.loads((V / "dilorom_handzaehlung.json").read_text(encoding="utf-8"))["labels"]}
llm = {}
for z in (V / "review.jsonl").read_text(encoding="utf-8").splitlines():
    if z.strip():
        d = json.loads(z)
        if not d.get("geprueft_von_mensch") and d["label"] not in UNKLAR:
            llm[d["sha256"]] = d["label"]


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
alle = []
for name, rows in sets.items():
    p = [(auto[r["sha256"]] == "free_verse", r["label"] == "frei") for r in rows
         if r["label"] not in UNKLAR and r["sha256"] in auto]
    alle += p
    zeile(name, p)
zeile("all human readings", alle)
human = {r["sha256"]: r["label"] for rows in sets.values() for r in rows if r["label"] not in UNKLAR}
both = [(llm[k] == "frei", human[k] == "frei") for k in llm if k in human]
if both:
    zeile("llm reading vs. human reading", both)
print(f"\nllm readings in total: {len(llm)} (not checked by a person)")
