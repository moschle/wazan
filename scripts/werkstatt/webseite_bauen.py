"""webseite_bauen.py -- docs/daten.json for the public page (docs/index.html) from the public
feature export. Only derived data: first line, work, year, metre, status, source. No poem texts."""
import json
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
d = json.loads((W / "tajik_corpus/exports/features_public.json").read_text(encoding="utf-8"))
WK, AU = d["works"], d["authors"]
gedichte = []
for p in d["poems"]:
    w, f = WK.get(p["work_id"], {}), p.get("features", {})
    gedichte.append({
        "id": p["id"], "i": p.get("incipit", ""), "a": AU.get(p["author_id"], {}).get("name", ""),
        "w": w.get("title", ""), "j": w.get("composition_year") or w.get("publication_year"),
        "s": f.get("meter_status"), "q": f.get("meter_status_source"),
        "m": f.get("meter") if f.get("meter") not in (None, "unknown") else "",
        "v": f.get("lines"), "r": f.get("radif_text") or "",
    })
out = {"stand": d["metadata"].get("export_date", "")[:10], "gedichte": gedichte}
(W / "docs").mkdir(exist_ok=True)
(W / "docs/daten.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(len(gedichte), "gedichte ->", W / "docs/daten.json")
