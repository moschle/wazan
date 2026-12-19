"""Repairs wrong piece borders in the local corpus: a long poem that was cut at page breaks is joined again, and
several poems that were stored as one piece (rows of quatrains, titled poems) are separated.

Aufruf: stuecke_neu_ordnen.py LISTE [--ausfuehren]
LISTE: JSON-Datei in data/import/ mit {"ordnen": [{"aus": [ids], "vorher": [Texthashes], "grund": …,
"teile": [{"titel": [id, zeile] | null, "zeilen": [[id, von, bis], …]}, …]}]} (Zeilen ab 0, beide Enden eingeschlossen).
Statt [id, von, bis] geht auch [id, -1, -1] (der Titel ist in Wahrheit ein Vers), [id, "+", [z, …]] (ein im Druck
umbrochener Vers wird zusammengezogen) und ["S", Ordner, Seite, [z, …]] (Zeilen, die beim Einlesen verloren gingen, aus
der Seitendatei; "titel" nimmt diese Form auch).
Die Datei nennt nur Stellen, keinen Text. Zeilen, die kein Teil nennt, fallen weg. Ein Fall wird nur angewendet,
wenn alle Texte noch den geprüften Hash haben. Der erste Teil, der in einem alten Stück beginnt, behält dessen ID;
weitere Teile bekommen neue. Steht ein abgetrennter Teil schon als eigenes Gedicht desselben Dichters im Korpus,
wird er dort als Beleg eingetragen. Ohne --ausfuehren wird nur gezählt.
Vorher das Korpus sichern und die Sperre IMPORT.lock nehmen."""
import copy
import json
import logging
import os
import re
import sys
from datetime import datetime
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(W / "src"))
from wazan.analyzer import EnhancedTajikPoemAnalyzer  # noqa: E402
from wazan.corpus_core import Corpus, analyse_eintragen, apply_reading_check, reading_records, text_hash  # noqa: E402

IMPORT = W / "data" / "import"


def norm(s):
    return re.sub(r"[^а-яёғӣқӯҳҷ]", "", s.lower())


def seitenzeilen(ordner, seite, zeilen):
    """Lines of a page file, looked up in the bases the volumes were read from."""
    for basis in sorted((W / "data").iterdir()):
        for pfad in (basis / ordner / "ocr" / f"p{seite:04d}.txt", basis / ordner / f"p{seite:04d}.txt"):
            if pfad.exists():
                alle = pfad.read_text(encoding="utf-8", errors="ignore").split("\n")
                return [re.sub(r"\s+([,.!?:;])", r"\1", alle[z].strip(" |\t")) for z in zeilen]
    raise FileNotFoundError(f"{ordner} Seite {seite}")


def text_aus(zeilen, texte, titel=None):
    """Joins the given line ranges; ranges from the same piece that do not touch are parted by a blank line only if
    a blank line stood between them."""
    aus, vor = [], None
    for z in zeilen:
        if z[0] == "S":
            aus += seitenzeilen(*z[1:])
            continue
        pid, a, b = z
        if a == "+":
            aus.append(" ".join(texte[pid][n].strip() for n in b))
            vor = (pid, b[-1])
        elif a == -1:
            aus.append(titel[pid])
        else:
            if vor and vor[0] == pid and a > vor[1] + 1 and aus and aus[-1].strip() \
                    and any(not x.strip() for x in texte[pid][vor[1] + 1:a]):
                aus.append("")
            aus += texte[pid][a:b + 1]
            vor = (pid, b)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(aus)).strip("\n").rstrip()


def benutzt(fall, pid):
    """Line numbers of a piece that some part of the case keeps."""
    aus = set()
    for t in fall["teile"]:
        for z in t["zeilen"]:
            if z[0] == pid and z[1] != -1:
                aus |= set(z[2]) if z[1] == "+" else set(range(z[1], z[2] + 1))
    return aus


def ordne(fall, poems, naechste):
    """The new records of one case. naechste() hands out a free id; poems maps id -> record."""
    texte = {i: poems[i]["text"].split("\n") for i in fall["aus"]}
    neu, vergeben = [], set()
    for t in fall["teile"]:
        quellen = list(dict.fromkeys(z[0] for z in t["zeilen"] if z[0] != "S"))
        alt = poems[quellen[0]]
        text = text_aus(t["zeilen"], texte, {i: poems[i]["title"] for i in fall["aus"]})
        if not text:
            continue
        p = {k: copy.deepcopy(v) for k, v in alt.items() if k not in ("analysis", "features")}
        p["features"] = {}
        erstes = quellen[0] not in vergeben
        p["id"] = quellen[0] if erstes else naechste()
        vergeben.add(quellen[0])
        kopf = [z.strip() for z in text.split("\n") if z.strip()]
        fort = {norm(texte[quellen[0]][n])[:30] for n in range(len(texte[quellen[0]]))
                if n not in benutzt(fall, quellen[0])} - {"", norm(kopf[0])[:30]}
        titel = t.get("titel")
        if titel and titel[0] == "S":
            p["title"] = " ".join(seitenzeilen(*titel[1:]))
        elif titel:
            p["title"] = texte[titel[0]][titel[1]].strip()
        elif not erstes or t.get("ohne_titel") or norm(p.get("title") or "")[:30] in fort:
            p["title"] = kopf[0][:50]
        p["text"], p["text_sha256"], p["incipit"] = text, text_hash(text), Corpus._incipit(text)
        p["attestations"] = [a for a in p["attestations"] if erstes or a["work_id"] == p["work_id"]]
        for q in quellen[1:]:
            da = {a["work_id"] for a in p["attestations"]}
            p["attestations"] += [a for a in poems[q].get("attestations", []) if a["work_id"] not in da]
            vergeben.add(q)
        for a in p["attestations"]:
            if a["work_id"] == p["work_id"]:
                a["title_as_given"] = p["title"]
        if not erstes:
            p["added"] = datetime.now().isoformat(timespec="seconds")
        neu.append(p)
    return neu


def main():
    logging.disable(logging.WARNING)
    treffer = [e for e in os.listdir(IMPORT) if e == sys.argv[1] and e.endswith(".json")]
    if not treffer:
        sys.exit(f"{sys.argv[1]} gibt es in data/import nicht")
    faelle = json.loads((IMPORT / treffer[0]).read_text(encoding="utf-8"))["ordnen"]
    c = Corpus(W / "tajik_corpus")
    poems = {p["id"]: p for p in c.data["poems"]}
    gut = [f for f in faelle if all(i in poems and poems[i]["text_sha256"] == h for i, h in zip(f["aus"], f["vorher"]))]
    gelesen = reading_records()
    print("Fälle", len(gut), "von", len(faelle), "| Stücke vorher", sum(len(f["aus"]) for f in gut),
          "nachher", sum(len(f["teile"]) for f in gut),
          "| mit Handlesung", [i for f in gut for i in f["aus"] if poems[i]["text_sha256"] in gelesen])
    if "--ausfuehren" not in sys.argv:
        return
    zaehler = [max(int(i[1:]) for i in poems if i[:1] == "P" and i[1:].isdigit())]

    def naechste():
        zaehler[0] += 1
        return f"P{zaehler[0]:04d}"

    betroffen = {i for f in gut for i in f["aus"]}
    kopf = {}
    for p in c.data["poems"]:
        if p["id"] not in betroffen:
            kopf.setdefault((p["author_id"], norm(p["text"])[:45]), p)
    ersatz, belege, hinten = {}, 0, []
    for f in gut:
        for p in ordne(f, poems, naechste):
            k = (p["author_id"], norm(p["text"])[:45])
            da = kopf.get(k)
            if da is not None and len(f["teile"]) > 1 and abs(len(norm(da["text"])) - len(norm(p["text"]))) < 25:
                werke = {a["work_id"] for a in da["attestations"]}
                da["attestations"] += [{**a, "match": "fuzzy_incipit"} for a in p["attestations"] if a["work_id"] not in werke]
                belege += 1
                continue
            kopf[k] = p
            (ersatz.setdefault(p["id"], p) if p["id"] in poems else hinten.append(p))
    an = EnhancedTajikPoemAnalyzer(enable_corpus=False)
    c.data["poems"] = [ersatz.get(p["id"], p) for p in c.data["poems"] if p["id"] not in betroffen or p["id"] in ersatz] + hinten
    for p in [*ersatz.values(), *hinten]:
        analyse_eintragen(p, an)
    apply_reading_check(c.data)
    c.save()
    print("als Beleg bei vorhandenem Gedicht", belege, "| neue IDs", len(hinten), "| Korpus", len(c.data["poems"]))


if __name__ == "__main__":
    main()
