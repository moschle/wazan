"""Zieht eine Grenzstichprobe zum blinden Lesen durch geschulte Leser:innen (Vorbereitung einer
neuen Formeinteilung: klassisch / nimāʾī / silbenzählend / ohne Maß; Reim als eigene Achse).

Schichten (ohne den verschlossenen Testanteil, ohne schon von Hand gelesene Gedichte, höchstens ein
Stück je Doston oder Reihe):
  A  20 Gedichte mit Fußanteil 40-70 % (foot_share): an der Grenze zwischen Nimāʾī und Vers ohne Maß
  B  20 Gedichte mit Fußanteil 70-85 %: knapp über der Nimāʾī-Schwelle
  C  25 gleichsilbige Gedichte ohne klassisches Maß (Silbenvarianz <= 1, mindestens 4 Zeilen):
     Kandidaten für silbenzählenden Vers (ҳиҷоӣ)
In jeder Schicht reihum nach Dichter:in gezogen, damit alle vertreten sind. Ausgabe:
  data/validierung/grenzstichprobe_2026_12/schluessel.json  IDs, Seed, Verfahren (versioniert)
  data/validierung/grenzstichprobe_2026_12/leseblatt.md     Text, Band, Seite, Ankreuzfelder, ohne Rechnung (lokal)
  data/validierung/grenzstichprobe_2026_12/aufloesung.json  Schicht und Rechnung je ID (lokal, erst nach der Lesung öffnen)
Aufruf: python scripts/pruefung/grenzstichprobe_ziehen.py [SEED]
"""
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
ZIEL = W / "data/validierung/grenzstichprobe_2026_12"
SCHICHTEN = {"A": 20, "B": 20, "C": 25}


def schicht(f):
    fs, var = f.get("foot_share") or 0, f.get("syllables_variance")
    if f.get("meter_status") != "identified" and var is not None and var <= 1.0 and (f.get("lines") or 0) >= 4:
        return "C"
    if f.get("meter_status") == "identified":
        return None
    if 0.4 <= fs < 0.7:
        return "A"
    if 0.7 <= fs < 0.85:
        return "B"
    return None


def main(seed=20261218):
    d = json.loads((W / "tajik_corpus/corpus/corpus.json").read_text(encoding="utf-8"))
    zu = set(json.loads((W / "data/validierung/testanteil_2026_12/schluessel.json").read_text(encoding="utf-8"))["ids"])
    werke, autoren = d["works"], d["authors"]
    rng = random.Random(seed)
    gruppen = {s: defaultdict(list) for s in SCHICHTEN}
    for p in sorted(d["poems"], key=lambda p: p["id"]):
        f = p["features"]
        s = schicht(f)
        if s is None or p["id"] in zu or f.get("meter_status_source") == "human":
            continue
        gruppen[s][p["author_id"]].append(p)
    gezogen, reihen = [], set()
    for s, n in SCHICHTEN.items():
        toepfe = {a: rng.sample(v, len(v)) for a, v in sorted(gruppen[s].items())}
        k = 0
        while k < n and any(toepfe.values()):
            for a in sorted(toepfe):
                if k == n or not toepfe[a]:
                    continue
                p = toepfe[a].pop()
                if p.get("teil_von") and p["teil_von"] in reihen:
                    continue
                reihen.add(p.get("teil_von"))
                gezogen.append((s, p))
                k += 1
    rng.shuffle(gezogen)          # Reihenfolge auf dem Blatt ohne Rückschluss auf die Schicht
    ZIEL.mkdir(parents=True, exist_ok=True)
    (ZIEL / "schluessel.json").write_text(json.dumps({
        "seed": seed, "gezogen_am": "2026-12-18", "n": len(gezogen),
        "verfahren": ("Schichten A Fußanteil 40-70 %, B 70-85 % (ohne klassisches Maß), C gleichsilbig ohne "
                      "klassisches Maß (Silbenvarianz <= 1, >= 4 Zeilen); reihum nach Dichter:in; ohne "
                      "verschlossenen Testanteil und ohne Handlesungen; scripts/pruefung/grenzstichprobe_ziehen.py"),
        "blind": "Das Leseblatt zeigt keine Rechnung; Schicht und Rechnung stehen nur in der lokalen aufloesung.json.",
        "schichten": SCHICHTEN, "ids": [p["id"] for _, p in gezogen]}, ensure_ascii=False, indent=1), encoding="utf-8")
    (ZIEL / "aufloesung.json").write_text(json.dumps({p["id"]: {
        "schicht": s, "meter_status": p["features"].get("meter_status"), "meter": p["features"].get("meter"),
        "foot_base": p["features"].get("foot_base"), "foot_share": p["features"].get("foot_share"),
        "syllables_variance": p["features"].get("syllables_variance"), "end_rhyme": p["features"].get("end_rhyme"),
        "dichter": autoren.get(p["author_id"], {}).get("name")} for s, p in gezogen},
        ensure_ascii=False, indent=1), encoding="utf-8")
    zeilen = ["# Grenzstichprobe 2026-12: Leseblatt", "",
              "Bitte je Gedicht ankreuzen. Die Rechnung des Programms ist absichtlich nicht angegeben.", "",
              "- Form: [ ] klassisch (ʿarūż), Maß: ______  [ ] nimāʾī, Fuß: ______  [ ] silbenzählend (ҳиҷоӣ), "
              "Silben je Zeile: ____  [ ] ohne Maß  [ ] unsicher",
              "- Endreim: [ ] durchgehend  [ ] teilweise  [ ] keiner", ""]
    for i, (_, p) in enumerate(gezogen, 1):
        w = werke.get(p["work_id"], {})
        zeilen += [f"## {i}. {p['title']}  ({p['id']})", "",
                   f"{autoren.get(p['author_id'], {}).get('name', '?')}: {w.get('title', '?')} "
                   f"({w.get('publication_year', '?')}), Seite {(p.get('contributor') or {}).get('page', '?')}", "",
                   "Form: [ ] klassisch, Maß ______ [ ] nimāʾī, Fuß ______ [ ] silbenzählend, Silben ____ "
                   "[ ] ohne Maß [ ] unsicher", "",
                   "Endreim: [ ] durchgehend [ ] teilweise [ ] keiner", "",
                   "Bemerkung: ______", "", "```", p["text"].strip(), "```", ""]
    (ZIEL / "leseblatt.md").write_text("\n".join(zeilen), encoding="utf-8")
    from collections import Counter
    print(len(gezogen), Counter(s for s, _ in gezogen),
          Counter(autoren[p["author_id"]]["name"] for _, p in gezogen).most_common())


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 20261218)
