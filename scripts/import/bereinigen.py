"""Bereinigt die getrennten Stücke einer Basis nach trennen.py, vor nachdrucke.py.

1. Leerzeichen vor Satzzeichen ("шавам ," -> "шавам,"), wie es die Textschicht einiger PDFs liefert.
2. Stücke, die Impressum oder Druckvermerk sind (ББК, ISBN, Andozai, Muharrir, Verlag mit Adresse), fallen weg.
   Weggefallene Stücke stehen mit Seite in <basis>/bereinigt_weg.json, damit man sie am Bild prüfen kann.
Aufruf: WAZAN_OCR_BASIS=<basis> python3 bereinigen.py"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import basis

IMPRESSUM = re.compile(r"ББК|ISBN|ЅВМ|УДК|Андозаи \d|Гарнитураи|Ба чоп .*имзо|Муҳаррир|Мураттиб|734\d{3}|"
                       r"Нашриёти «|Муассисаи нашриявӣ|Матбааи «|Хуҷанд\s*[–-]\s*\d{4}|Душанбе\s*[–:-]\s*\d{4}")
weg = []
for f in sorted((basis.OUT / "gedichte").glob("*.jsonl")):
    neu = []
    for pm in map(json.loads, open(f, encoding="utf-8")):
        pm["lines"] = [re.sub(r"\s+([,.!?;:])", r"\1", z) for z in pm["lines"]]
        verse = [z for z in pm["lines"] if z.strip()]
        if IMPRESSUM.search("\n".join(verse[:4])) and len(verse) <= 30:   # Vermerk am Anfang, nicht im Gedicht
            weg.append({"stueck": f"{f.stem}#{pm['nr']}", "seite": pm["page"], "anfang": verse[0][:60] if verse else ""})
            continue
        neu.append(pm)
    f.write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in neu), encoding="utf-8")
json.dump(weg, open(basis.OUT / "bereinigt_weg.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("Impressum-Stücke entfernt:", len(weg))
