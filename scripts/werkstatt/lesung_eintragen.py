"""lesung_eintragen.py RUNDE 'ID=label ID=label ...' -- Leseprüfung in data/validierung/review.jsonl
eintragen. Label: frei | geb | Familie (hazaj, ramal, rajaz, ...) | ? | ocr.
Jede Lesung bekommt über ihre Prüfsumme festen Anteil: 'test' (erstes Zeichen e/f, ~1/8,
wird für die Methodenentwicklung nicht angesehen) oder 'entwicklung'."""
import json, sys, datetime
from pathlib import Path
W = Path(__file__).resolve().parent.parent.parent
d = json.loads((W / "tajik_corpus/corpus/corpus.json").read_text(encoding="utf-8"))
S = {p["id"]: p["text_sha256"] for p in d["poems"]}
runde = int(sys.argv[1])
with open(W / "data/validierung/review.jsonl", "a", encoding="utf-8") as f:
    for paar in " ".join(sys.argv[2:]).split():
        i, lab = paar.split("=")
        sha = S[i]
        f.write(json.dumps({"id": i, "sha256": sha, "label": lab, "runde": runde,
                            "reviewer": "claude-opus-5.5", "geprueft_von_mensch": False,
                            "datum": datetime.date.today().isoformat(),
                            "anteil": "test" if sha[0] in "ef" else "entwicklung"},
                           ensure_ascii=False) + "\n")
print("eingetragen")
