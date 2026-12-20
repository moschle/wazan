"""Trägt geprüfte Textkorrekturen, Ergänzungen und Vermerke aus einer lokalen Plandatei in das lokale Korpus ein.

Aufruf: korrekturen_eintragen.py PLAN.json [--ausfuehren]      (ohne --ausfuehren nur Prüfung und Zählung)

Die Plandatei enthält Verstext und liegt in tajik_corpus/corpus/; angegeben wird nur ihr Name. Teile, in dieser Reihenfolge ausgeführt:
  zeilen     [{id, zeile, alt, neu, worte, beleg}]   alt muss genau dastehen; neu = null streicht die Zeile; neu mit
                                                     Umbruch ergänzt Zeilen (art "Zeilen ergänzt", worte = ihre Zahl)
  worte      [{id, zeile, alt, neu, beleg}]          Ersetzung innerhalb der (schon korrigierten) Zeile
  vermerke   [{id, zeile, wort, art}]                unsichere Stellen, gezählt am Text vor der Korrektur
  texte      [{id, art, anker, zeilen, beleg}]       ganze Zeilen ergänzen: vorn, ende, alles, nach (Anker),
                                                     ersetzt_ab (Anker), danach_ersetzen (Anker bleibt); wahlweise titel und
                                                     vermerke [{zeile, wort, art}], gezählt an den neuen Zeilen
  beitext    [{id, zeile, art}]                      Widmung, Motto oder Fußnote: zum Gedicht vermerkt, kein Vers
  streichen  [{id, ersetzt_durch}]                   Bruchstück, dessen Text jetzt in einem anderen Gedicht steht
  neu        [{band, seite, titel, text, form}]      fehlende Gedichte
Ins Repo kommt nur data/import/textkorrekturen_DATUM.tsv: Band, Gedicht, Zeile, Art, Wortzahl, Beleg, kein Verstext."""
import csv
import json
import logging
import sys
from collections import Counter
from dataclasses import asdict
from datetime import date
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(W / "src"))
from wazan import unsicherheiten as U  # noqa: E402

logging.disable(logging.WARNING)


def ergaenzen(zeilen, e):
    """The [old number, text] lines of a poem with the lines of one entry added.

    The anchor is the beginning of a line and must be unique. Lines added carry the number None, or a negative
    one counted within the entry if the entry has remarks of its own."""
    dazu = [[-n if e.get("vermerke") else None, z] for n, z in enumerate(e["zeilen"], 1)]
    if e["art"] == "vorn":
        return dazu + zeilen
    if e["art"] == "ende":
        return zeilen + dazu
    if e["art"] == "alles":
        return dazu
    n = [i for i, (_, z) in enumerate(zeilen) if z.strip().startswith(e["anker"])]
    if len(n) != 1:
        raise ValueError(f"{e['id']}: Anker {len(n)}-mal gefunden")
    return {"nach": zeilen[:n[0] + 1] + dazu + zeilen[n[0] + 1:], "ersetzt_ab": zeilen[:n[0]] + dazu,
            "danach_ersetzen": zeilen[:n[0] + 1] + dazu}[e["art"]]


def plandatei(name):
    """The plan of this name from tajik_corpus/corpus/; nothing else is read."""
    for p in (W / "tajik_corpus" / "corpus").glob("*.json"):
        if p.name == name:
            return p
    sys.exit("PLAN.json ist der Name einer Datei in tajik_corpus/corpus/")


def eintragen(c, plan, tag):
    """Changes the corpus object; returns (rows of the log, problems)."""
    from wazan.corpus_core import text_hash
    ps = {p["id"]: p for p in c.data["poems"]}
    band = lambda p: p["contributor"].get("source_filename")  # noqa: E731
    log, fehler, weg = [], [], {}
    zeilen = {i: [[n, z] for n, z in enumerate(ps[i]["text"].split("\n"), 1)]
              for i in {e["id"] for k in ("zeilen", "worte", "vermerke", "texte") for e in plan.get(k, [])}}
    for e in plan.get("zeilen", []):
        z = zeilen[e["id"]]
        if e["zeile"] > len(z) or z[e["zeile"] - 1][1] != e["alt"]:
            fehler.append(("Zeile steht nicht so da", e))
            continue
        if e["neu"] is None:
            weg.setdefault(e["id"], set()).add(e["zeile"])
        else:
            z[e["zeile"] - 1][1] = e["neu"]
        log.append([band(ps[e["id"]]), e["id"], e["zeile"], "Zeile gestrichen" if e["neu"] is None else e.get("art", "Wort"),
                    e.get("worte", 1), e["beleg"]])
    for e in plan.get("worte", []):
        z = zeilen[e["id"]][e["zeile"] - 1]
        if z[1].count(e["alt"]) != 1:
            if e["neu"] not in z[1]:
                fehler.append(("Wort nicht eindeutig", e))
            continue
        z[1] = z[1].replace(e["alt"], e["neu"])
        log.append([band(ps[e["id"]]), e["id"], e["zeile"], "Wort", 1, e["beleg"]])
    for e in plan.get("vermerke", []):
        U.vermerken(ps[e["id"]], U.eintrag(e["zeile"], e["art"], tag, wort=e.get("wort")))
        log.append([band(ps[e["id"]]), e["id"], e["zeile"] or "", "Vermerk: " + e["art"], "", ""])
    for i, n in weg.items():
        zeilen[i] = [z for z in zeilen[i] if z[0] not in n]
    for e in plan.get("texte", []):
        zeilen[e["id"]] = ergaenzen(zeilen[e["id"]], e)
        for v in e.get("vermerke", []):
            U.vermerken(ps[e["id"]], U.eintrag(-v["zeile"], v["art"], tag, wort=v.get("wort")))
            log.append([band(ps[e["id"]]), e["id"], "", "Vermerk: " + v["art"], "", ""])
        log.append([band(ps[e["id"]]), e["id"], "", "Zeilen ergänzt", sum(bool(x.strip()) for x in e["zeilen"]), e["beleg"]])
    titel = {e["id"]: e["titel"] for e in plan.get("texte", []) if e.get("titel")}
    for i, z in zeilen.items():
        p = ps[i]
        erste = next(x for x in p["text"].split("\n") if x.strip()).strip()
        z = [[n if k == 0 else None, x] for n, y in z for k, x in enumerate(y.split("\n"))]   # eine Zeile kann zu mehreren werden
        while z and not z[-1][1].strip():
            z.pop()
        while z and not z[0][1].strip():
            z.pop(0)
        nr = {alt: n for n, (alt, _) in enumerate(z, 1) if alt}
        # Der Vermerk zu einer ersetzten oder gestrichenen Zeile entfällt, sie steht jetzt geprüft da oder gar nicht mehr.
        p[U.FELD] = [x | {"zeile": nr[x["zeile"]]} if x["zeile"] else x for x in p.get(U.FELD) or [] if not x["zeile"] or x["zeile"] in nr]
        if not p[U.FELD]:
            del p[U.FELD]
        p["text"] = "\n".join(x for _, x in z)
        t = (p.get("title") or "").strip()
        if i in titel:
            p["title"] = titel[i]
        elif len(t) > 12 and erste.startswith(t):           # ohne eigenen Titel: Anfang der ersten Zeile
            neu_erste = next(x for _, x in z if x.strip()).strip()
            p["title"] = neu_erste if t == erste else neu_erste[:len(t)]
        p["incipit"] = c._incipit(p["text"])
        p["text_sha256"] = text_hash(p["text"])
    for e in plan.get("beitext", []):
        ps[e["id"]].setdefault("beitext", []).append({"art": e["art"], "zeile": e["zeile"]})
        log.append([band(ps[e["id"]]), e["id"], "", "Beitext: " + e["art"], "", ""])
    for e in plan.get("streichen", []):
        p, ziel = ps[e["id"]], ps[e["ersetzt_durch"]]
        hat = {a["work_id"] for a in ziel["attestations"]}
        ziel["attestations"] += [a for a in p["attestations"] if a["work_id"] not in hat]
        c.data["poems"].remove(p)
        log.append([band(p), p["id"], "", f"Bruchstück, jetzt in {ziel['id']}", "", ""])
    einfuegen(c, plan.get("neu", []), tag, log, fehler)
    return log, fehler


def einfuegen(c, stuecke, tag, log, fehler):
    from wazan.analyzer import EnhancedTajikPoemAnalyzer
    an = EnhancedTajikPoemAnalyzer(enable_corpus=False)
    werke = c.data["works"]
    for e in stuecke:
        vorbild = next(p for p in c.data["poems"] if p["contributor"].get("source_filename") == e["band"])
        n = len(c.data["poems"])
        pid = c.add_poem(title=e["titel"] or e["text"].split("\n")[0][:50], text=e["text"],
                         author=c.data["authors"][vorbild["author_id"]]["name"], work_title=werke[vorbild["work_id"]]["title"],
                         analysis=json.loads(json.dumps(asdict(an.analyze_poem(e["text"])), default=str)),
                         contributor={"anonymous": True, "source_filename": e["band"], "batch_id": f"ocr_{e['band']}",
                                      "page": e["seite"], "nachtrag": tag})
        p = next(p for p in reversed(c.data["poems"]) if p["id"] == pid)
        if len(c.data["poems"]) == n or p["work_id"] != vorbild["work_id"]:
            fehler.append(("nicht neu oder falsches Werk", {"id": pid, "band": e["band"]}))
            continue
        p["attestations"][0]["page"] = e["seite"]
        if e.get("form"):
            p["form"] = e["form"]
        for v in e.get("vermerke", []):
            U.vermerken(p, U.eintrag(v["zeile"], v["art"], tag, wort=v.get("wort")))
        log.append([e["band"], pid, "", "Gedicht ergänzt", sum(bool(z.strip()) for z in e["text"].split("\n")), f"Seite {e['seite']}"])


def main():
    from wazan.corpus_core import Corpus
    plan = json.loads(plandatei(sys.argv[1]).read_text(encoding="utf-8"))
    tag = plan.get("datum") or date.today().isoformat()
    c = Corpus(W / "tajik_corpus")
    log, fehler = eintragen(c, plan, tag)
    for k, n in Counter(x[3] if not x[3].startswith("Bruch") else "Bruchstück gestrichen" for x in log).most_common():
        print(f"{n:6} {k}", sum(int(x[4] or 0) for x in log if x[3] == k) or "")
    print(len(fehler), "nicht eingetragen")
    for g, e in fehler[:30]:
        print("  ", g, {k: e[k] for k in e if k in ("id", "zeile", "alt", "neu", "band")})
    if "--ausfuehren" in sys.argv:
        c.save()
        ziel = W / f"data/import/textkorrekturen_{tag}.tsv"
        neu = not ziel.exists()
        with open(ziel, "a", encoding="utf-8", newline="") as f:      # ein zweiter Lauf am selben Tag hängt an
            s = csv.writer(f, delimiter="\t", lineterminator="\n")
            if neu:
                s.writerow(["band", "gedicht", "zeile", "art", "anzahl", "beleg"])
            s.writerows(sorted(log, key=lambda x: (x[0], x[1], x[2] or 0, x[3])))


if __name__ == "__main__":
    main()
