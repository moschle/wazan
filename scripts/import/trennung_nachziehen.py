#!/usr/bin/env python3
"""Trägt eine neue Trennung eines schon importierten Bandes ins Korpus nach, wenn Gedichte, die beim ersten
Import zusammengelaufen waren, jetzt getrennt sind (neue Korrekturen in korrekturen.json, trennen.py und
nachdrucke.py neu gelaufen).

Die alte Fassung (gedichte/<ordner>.jsonl und dubletten.json vor der neuen Trennung) liegt in --alt DIR.
Jedes alte Stück wird über seine Zeilen den neuen Stücken zugeordnet. Zerfällt ein Stück in mehrere:
- der erste Teil behält die Gedicht-ID (Text, Hash, Incipit, Analyse und Datierung neu),
- jeder weitere Teil, der Erstdruck ist, wird ein neues Gedicht mit neuer ID (Werk, Verfasser, Rechte vom
  ersten Teil, Analyse neu),
- ein weiterer Teil, der Nachdruck eines früheren Bandes ist (dubletten.json), wird Beleg beim Erstdruck.
Belege anderer Bände, die am zusammengelaufenen Eintrag hingen und zu einem abgetrennten Teil gehören,
wandern zu diesem Teil. Stand ein Nachdruck eines abgetrennten Teils bisher als eigenes Gedicht im Korpus (sein
Erstdruck war ja nicht zu finden), wird er Beleg beim neuen Gedicht und sein Eintrag entfällt
(wie nachdrucke_nachziehen.py). Ohne --ausfuehren wird nur berichtet. Vorher das Korpus sichern und IMPORT.lock nehmen.

Aufruf: WAZAN_OCR_BASIS=<basis> trennung_nachziehen.py ORDNER... --alt DIR [--korpus DIR] [--ausfuehren]"""
import json
import logging
import os
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import basis  # noqa: E402
from trennen import norm  # noqa: E402

sys.path.insert(0, str(basis.ROOT / "src"))
logging.disable(logging.WARNING)
from wazan.analyzer import EnhancedTajikPoemAnalyzer  # noqa: E402
from wazan.corpus_core import (Corpus, apply_reading_check, berichtigen, extract_features, regelstand,  # noqa: E402
                               software_version, text_hash, vermerk)


def wert(schalter, vorgabe=None):
    return sys.argv[sys.argv.index(schalter) + 1] if schalter in sys.argv else vorgabe


def ordner(arg):
    """Ein Ordner im Repository oder im Arbeitsordner; anderes wird abgelehnt."""
    p = os.path.realpath(str(arg))
    for b in (os.path.realpath(os.getcwd()), os.path.realpath(str(basis.ROOT))):
        if (p == b or p.startswith(b + os.sep)) and os.path.isdir(p):
            return Path(p)
    sys.exit(f"{arg}: nur Ordner im Repository oder im Arbeitsordner")


def bandname(arg):
    """Ein Bandkürzel ohne Pfadanteile."""
    if os.path.basename(arg) != arg or arg in ("", ".", ".."):
        sys.exit(f"{arg}: kein Bandkürzel")
    return arg


def roh(pm):
    return "\n".join(pm["lines"]).strip()


def datierung(pm):
    j = pm.get("datum")
    if isinstance(j, int):
        return {"von": j, "bis": j, "vor": None, "nach": None, "seite": pm["page"],
                "methode": "Jahreszahl beim Gedicht (Handkorrektur am Seitenbild)"}
    return None


def zuordnung(alt, neu):
    """alte nr -> [neue nr, ...]: jedes neue Stück gehört zu dem alten, in dem seine erste Verszeile steht."""
    strom = [(o["nr"], norm(x)) for o in alt for x in o["lines"] if norm(x)]
    zeiger, gruppen = 0, {}
    for n in neu:
        erste = next(norm(x) for x in n["lines"] if norm(x))
        i = next((i for i in range(zeiger, len(strom)) if strom[i][1] == erste), None)
        if i is None:
            sys.exit(f"Stück {n['nr']} (S. {n['page']}) nicht in der alten Trennung gefunden")
        zeiger = i + 1
        gruppen.setdefault(strom[i][0], []).append(n["nr"])
    return gruppen


def main():
    args, alt_dir = [], ordner(wert("--alt"))
    for i, a in enumerate(sys.argv[1:], 1):
        if not a.startswith("--") and sys.argv[i - 1] not in ("--alt", "--korpus"):
            args.append(bandname(a))
    ausfuehren = "--ausfuehren" in sys.argv
    c = Corpus(ordner(wert("--korpus", basis.ROOT / "tajik_corpus")))
    erst_neu = json.loads((basis.OUT / "dubletten.json").read_text(encoding="utf-8"))
    an = EnhancedTajikPoemAnalyzer(enable_corpus=False)
    nach_hash = {p["text_sha256"]: p for p in c.data["poems"]}
    nach_id = {p["id"]: p for p in c.data["poems"]}
    neu_stuecke = {}                       # "ordner#nr" -> Stück der neuen Trennung (alle Bände der Basis)
    for f in (basis.OUT / "gedichte").glob("*.jsonl"):
        for l in Path(f).read_text(encoding="utf-8").split("\n"):
            if not l.strip():
                continue
            pm = json.loads(l)
            neu_stuecke[f"{f.stem}#{pm['nr']}"] = pm
    vergeben = {}                          # "ordner#nr" -> Gedicht-ID für geteilte Stücke

    def eintrag(k):
        if k in vergeben:
            return nach_id[vergeben[k]]
        return nach_hash.get(text_hash(roh(neu_stuecke[k])))

    def werk_von(v):
        return next(p["work_id"] for p in c.data["poems"]
                    if (p.get("contributor") or {}).get("source_filename") == v)

    def analyse(text):
        try:
            return json.loads(json.dumps(asdict(an.analyze_poem(text)), default=str))
        except Exception as ex:
            return {"error": str(ex)[:200]}

    bericht = {"geteilt": [], "neu": [], "beleg": [], "verschoben": [], "zusammengefuehrt": [], "ohne_vers": []}
    for v in args:
        alt = [json.loads(l) for l in (alt_dir / f"{v}.jsonl").read_text(encoding="utf-8").split("\n") if l.strip()]
        neu = [json.loads(l) for l in (basis.OUT / "gedichte" / f"{v}.jsonl").read_text(encoding="utf-8").split("\n") if l.strip()]
        gruppen = zuordnung([o for o in alt if not o.get("uebersetzung")], [n for n in neu if not n.get("uebersetzung")])
        nr_neu = {n["nr"]: n for n in neu}
        for o in alt:
            teile = gruppen.get(o["nr"], [])
            if len(teile) < 2:
                continue
            alt_eintrag = nach_hash.get(text_hash(roh(o)))
            for j, nr in enumerate(teile):
                k, pm = f"{v}#{nr}", nr_neu[nr]
                e = erst_neu.get(k, k)
                if j == 0:
                    if alt_eintrag is None:            # war Nachdruck: Beleg bleibt beim Erstdruck
                        continue
                    if e != k:
                        sys.exit(f"{k}: erster Teil ist Nachdruck von {e}, das braucht Handarbeit")
                    text = roh(pm)
                    bericht["geteilt"].append((alt_eintrag["id"], v, o["page"], len(teile)))
                    vergeben[k] = alt_eintrag["id"]
                    if ausfuehren:
                        t, typo = berichtigen(text)
                        a = analyse(t)
                        alt_eintrag.update({"text": t, "text_sha256": text_hash(text), "incipit": c._incipit(t),
                                            "analysis": a, "features": extract_features(a),
                                            "analysed_with": software_version(), "analysed_rules": regelstand()["hash"]})
                        alt_eintrag["contributor"]["datierung"] = datierung(pm)
                        alt_eintrag.pop("typografie", None)
                        vermerk(alt_eintrag, typo)
                        alt_eintrag["getrennt"] = {"datum": "2026-12-18", "teile": len(teile),
                                                   "grund": "zusammengelaufen beim Import, getrennt nach Prüfung am Seitenbild"}
                        c._update_vocabulary(t)
                    continue
                if e != k:                             # Nachdruck eines früheren Drucks: Beleg dort
                    ziel = eintrag(e)
                    if ziel is None:
                        sys.exit(f"{k}: Erstdruck {e} nicht im Korpus")
                    bericht["beleg"].append((ziel["id"], k, pm["page"]))
                    if ausfuehren:
                        ziel.setdefault("attestations", []).append(
                            {"work_id": werk_von(v), "title_as_given": pm.get("title") or pm["lines"][0][:50],
                             "page": pm["page"], "match": "fuzzy_incipit"})
                    continue
                vorlage = alt_eintrag or eintrag(erst_neu.get(f"{v}#{o['nr']}"))
                text = roh(pm)
                if not ausfuehren:
                    bericht["neu"].append((None, k, pm["page"], pm.get("title")))
                    continue
                a = analyse(text)
                if "No valid lines" in a.get("error", ""):
                    bericht["ohne_vers"].append((k, pm["page"]))
                    continue
                w = c.data["works"][werk_von(v)]
                pid = c.add_poem(title=pm.get("title") or pm["lines"][0][:50], text=text,
                                 author=c.data["authors"][vorlage["author_id"]]["name"],
                                 work_title=w["title"],
                                 work_author=c.data["authors"][w["author_id"]]["name"]
                                 if w["author_id"] != vorlage["author_id"] else None,
                                 analysis=a,
                                 contributor={"anonymous": True, "source_filename": v, "batch_id": f"ocr_{v}",
                                              "page": pm["page"], "datierung": datierung(pm)})
                p = next(p for p in reversed(c.data["poems"]) if p["id"] == pid)
                if p["work_id"] != werk_von(v):
                    sys.exit(f"{k}: Werk {p['work_id']} statt {werk_von(v)}")
                if vorlage.get("rechte"):
                    p["rechte"] = vorlage["rechte"]
                if pm.get("teil_von"):
                    p["teil_von"] = pm["teil_von"]
                p["abgetrennt_von"] = vorlage["id"]
                nach_id[pid] = p
                vergeben[k] = pid
                bericht["neu"].append((pid, k, pm["page"], pm.get("title")))
    # Belege anderer Bände, die am zusammengelaufenen Eintrag hängen, aber einen abgetrennten Teil nachdrucken
    weg = set()
    for k, pid in vergeben.items():
        for r, e in erst_neu.items():
            if e != k or r == k:
                continue
            w, s = r.split("#")[0], neu_stuecke[r]["page"]
            try:
                wid = werk_von(w)
            except StopIteration:
                continue
            if any(a["work_id"] == wid and a.get("page") == s for a in nach_id[pid].get("attestations", [])):
                continue
            quelle = next((p for p in c.data["poems"] for a in p.get("attestations", [])
                           if a["work_id"] == wid and a.get("page") == s and p["id"] != pid
                           and norm(a.get("title_as_given") or "")[:12] == norm(neu_stuecke[r].get("title") or "")[:12]), None)
            doppelt = eintrag(r) if quelle is None else None   # Nachdruck stand bisher als eigenes Gedicht im Korpus
            if doppelt is not None and doppelt["id"] != pid:
                bericht["zusammengefuehrt"].append((doppelt["id"], r, pid))
                if ausfuehren:
                    nach_id[pid].setdefault("attestations", []).append(
                        {"work_id": wid, "title_as_given": doppelt["title"], "page": s, "match": "fuzzy_incipit"})
                    nach_id[pid]["attestations"] += [x for x in doppelt.get("attestations", []) if x["work_id"] != wid]
                    weg.add(doppelt["id"])
                continue
            bericht["verschoben"].append((r, quelle and quelle["id"], pid))
            if ausfuehren:
                if quelle:
                    a = next(a for a in quelle["attestations"] if a["work_id"] == wid and a.get("page") == s)
                    quelle["attestations"].remove(a)
                else:
                    a = {"work_id": wid, "title_as_given": neu_stuecke[r].get("title") or neu_stuecke[r]["lines"][0][:50],
                         "page": s, "match": "fuzzy_incipit"}
                nach_id[pid].setdefault("attestations", []).append(a)
    for art, zeilen in bericht.items():
        print(f"{art}: {len(zeilen)}")
        for z in zeilen[:200]:
            print("  ", *z)
    if ausfuehren:
        c.data["poems"] = [p for p in c.data["poems"] if p["id"] not in weg]
        apply_reading_check(c.data)
        c.save()
        print("gespeichert, Korpus", len(c.data["poems"]))


if __name__ == "__main__":
    main()
