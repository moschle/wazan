#!/usr/bin/python3
"""Prueftabelle zur Gedichttrennung eines Bandes (nach trennen.py).

Aufruf: WAZAN_OCR_BASIS=<basis> python3 pruefliste.py ORDNER
Ausgabe: <basis>/pruefung/<ordner>.md  (Nr., Titel, Inhaltsverzeichnis, PDF-Seiten, Verse, Jahr,
Auffaelligkeiten, Incipit). Gedacht zum Abgleich mit dem PDF; Korrekturen gehen in korrekturen.json."""
import json
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from basis import OUT, eingabe  # noqa: E402
from trennen import norm  # noqa: E402

FREMD = re.compile(r"[A-Za-zІіЅѕЇїЉљЊњЌќЃѓЎў]")


def toc_titel(ordner):
    hand = eingabe(f"toc_hand/{ordner}.txt")
    if hand.exists():
        return [l.split("|", 1)[1] for l in hand.read_text(encoding="utf-8").splitlines() if "|" in l]
    tf = OUT / "toc" / f"{ordner}.json"
    if tf.exists():
        return [e["titel"] for e in json.load(open(tf, encoding="utf-8"))["eintraege"] if not e.get("sektion")]
    return []


def main():
    ordner = sys.argv[1]
    poems = [json.loads(l) for l in open(OUT / "gedichte" / f"{ordner}.jsonl", encoding="utf-8")]
    toc = toc_titel(ordner)
    eigen = [p for p in poems if not p.get("uebersetzung")]
    ueb = [p for p in poems if p.get("uebersetzung")]
    korr = json.load(open(eingabe("korrekturen.json"), encoding="utf-8")).get(ordner, []) \
        if eingabe("korrekturen.json").exists() else []
    z = [f"# Pruefung der Gedichttrennung: {ordner}", "",
         f"{len(eigen)} eigene Gedichte, {len(ueb)} Abschnitte im Uebersetzungsteil (werden nicht importiert), "
         f"{len(toc)} Eintraege im Inhaltsverzeichnis, {len(korr)} Korrekturen schon eingetragen.", "",
         "Spalten: **Seiten** = PDF-Seiten; **Verse** ohne Leerzeilen; **Jahr** = Jahreszahl unter dem Gedicht, "
         "falls erkannt; **Hinweis**: kein Anker = Anfang nicht im Inhaltsverzeichnis gefunden, "
         "Titel ≠ Inhaltsverz. = OCR-Lesart weicht ab, kurz/lang = moegliche falsche Trennung.", "",
         "| Nr. | Titel (OCR) | Inhaltsverzeichnis | Seiten | Verse | Jahr | Hinweis | Incipit |",
         "|---|---|---|---|---|---|---|---|"]
    for p in eigen:
        v = [x for x in p["lines"] if x]
        t = p.get("title") or ""
        best, bt = 0.0, ""
        for e in toc:
            r = SequenceMatcher(None, norm(t or v[0]), norm(e)).ratio()
            if r > best:
                best, bt = r, e
        h = []
        if not p.get("anker"):
            h.append("kein Anker")
        if t and best < 0.95:
            h.append("Titel ≠ Inhaltsverz." if best >= 0.6 else "Titel nicht im Inhaltsverz.")
        if len(v) < 6:
            h.append("kurz")
        if len(v) > 100:
            h.append("lang")
        if v and v[-1][:1].islower():
            h.append("endet klein")
        if sum(bool(FREMD.search(x)) for x in v) >= 2:
            h.append(f"OCR-Fremdzeichen in {sum(bool(FREMD.search(x)) for x in v)} Versen")
        if v and v[0].startswith("("):
            h.append("Widmung/Untertitel als Vers 1")
        seiten = f"{min(p['lpages'])}–{max(p['lpages'])}" if min(p["lpages"]) != max(p["lpages"]) else str(p["page"])
        z.append(f"| {p['nr']} | {t or '–'} | {bt if best >= 0.6 else '–'} | {seiten} | {len(v)} | "
                 f"{p.get('datum') or ''} | {', '.join(h)} | {v[0][:45] if v else ''} |")
    if ueb:
        z += ["", f"Uebersetzungsteil ab PDF-Seite {min(p['page'] for p in ueb)}: "
              + "; ".join(sorted({p.get('title') or '–' for p in ueb if p.get('title')}))]
    if korr:
        z += ["", "## Eingetragene Korrekturen", ""]
        z += [f"- S. {c['s']}: {c['a']}" + (f" „{c['z']}“" if c.get('z') else "")
              + (f" → Titel „{c['titel']}“" if c.get('titel') else "") + (f" ({c['grund']})" if c.get('grund') else "")
              for c in korr]
    (OUT / "pruefung").mkdir(exist_ok=True)
    out = OUT / "pruefung" / f"{ordner}.md"
    out.write_text("\n".join(z) + "\n", encoding="utf-8")
    print(out, len(eigen), "Gedichte")


if __name__ == "__main__":
    main()
