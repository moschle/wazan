"""Bereinigt die getrennten Stücke einer Basis nach trennen.py, vor nachdrucke.py.

1. Leerzeichen vor Satzzeichen ("шавам ," -> "шавам,"), wie es die Textschicht einiger PDFs liefert.
   Hinweiszeilen von Scanportalen (www.…, „барои мутолиаи бештар ба сомонаи …“) entfallen.
2. Stücke mit weniger als zwei Zeilen (oder weniger als zwei Zeilen mit mindestens zwei Wörtern) (Zwischentitel, Ländernamen unter Gedichten, Abschnittsköpfe) und
   Fußnoten am Seitenende („Wort – Erklärung“) und Stücke nur aus Fußnoten fallen weg, ebenso Ort und Verlag
   des Titelblatts am Kopf des ersten Gedichts.
   Stücke, die Impressum oder Druckvermerk sind (ББК, ISBN, Andozai, Muharrir, Verlag mit Adresse), fallen weg.
   Weggefallene Stücke stehen mit Seite in <basis>/bereinigt_weg.json, damit man sie am Bild prüfen kann.
3. Mit --wortluecken ORDNER [ORDNER ...]: Wörter, die die Textschicht mit einem Leerzeichen zerrissen hat
   ("ҳушё риям", "ду шмани"), werden zusammengefügt, wenn das zusammengefügte Wort im übrigen Korpus mindestens
   dreimal vorkommt und eines der beiden Stücke dort höchstens einmal (also kein eigenes Wort ist).
   Liste aller Zusammenfügungen: <basis>/wortluecken.json.
Aufruf: WAZAN_OCR_BASIS=<basis> python3 bereinigen.py [--wortluecken ORDNER ...]"""
import collections, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import basis

IMPRESSUM = re.compile(r"ББК|ISBN|ЅВМ|УДК|Андозаи \d|Гарнитураи|Ба чоп .*имзо|Муҳаррир|Мураттиб|734\d{3}|"
                       r"Нашриёти «|Муассисаи нашриявӣ|Матбааи «|Хуҷанд\s*[–-]\s*\d{4}|Душанбе\s*[–:-]\s*\d{4}|"
                       r"[–-] Душанбе[,:] «|\d+ саҳ\.|ба табъ расидааст|бо тамғаи нашриёти")
# a footnote line: one or two words, a dash, an explanation in lower case („Гузарнома – паспорт.“)
GLOSSE = re.compile(r"^[А-ЯЁҲҚҶӢҒӮ][\wӯӣ-]*( [\wӯӣ-]+)? – [а-яёҳқҷӣғӯ]")
# place and publisher of the title page, left at the head of the first poem
KOPF = re.compile(r"^(Душанбе|Хуҷанд|«[^»]{2,30}»|\d{4})$")
# Hinweiszeilen, die Scanportale auf jede Seite setzen („барои мутолиаи бештар ба сомонаи … муроҷиат намоед“, www.…)
WASSERZEICHEN = re.compile(r"(?i)барои мутолиаи бештар|www\.|https?:/|bikhon|kitobkhon|[a-zа-яѕ]{1,4}:/|/Љ|[НH]оп\.")
SATZZEICHEN = ",.!?;:"


def vor_satzzeichen(z):
    """Drops whitespace before punctuation (OCR puts a space before commas). Linear, no regex backtracking."""
    aus = []
    for ch in z:
        if ch in SATZZEICHEN:
            while aus and aus[-1].isspace():
                aus.pop()
        aus.append(ch)
    return "".join(aus)
WORT = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")


def wortschatz(ohne):
    """Wortzählung des Korpus ohne die Gedichte aus den Ordnern `ohne`."""
    d = json.loads((basis.ROOT / "tajik_corpus" / "corpus" / "corpus.json").read_text(encoding="utf-8"))
    voc = collections.Counter()
    for p in d["poems"]:
        if (p.get("contributor") or {}).get("source_filename") not in ohne:
            voc.update(w.lower() for w in WORT.findall(p["text"]))
    return voc


def luecken_schliessen(zeile, voc):
    toks, out, i, paare = zeile.split(" "), [], 0, []
    while i < len(toks):
        a = toks[i]
        if i + 1 < len(toks):
            am = re.fullmatch(r"[^\W\d_]+", a)
            bm = re.fullmatch(r"([^\W\d_]+)([,.!?;:…]*)", toks[i + 1])
            if am and bm:
                j = (a + bm.group(1)).lower()
                if voc[j] >= 3 and (voc[a.lower()] < 2 or voc[bm.group(1).lower()] < 2):
                    out.append(a + toks[i + 1]); paare.append(f"{a} {bm.group(1)}"); i += 2
                    continue
        out.append(a); i += 1
    return " ".join(out), paare


def main():
    luecken = sys.argv[sys.argv.index("--wortluecken") + 1:] if "--wortluecken" in sys.argv else []
    voc = wortschatz(set(luecken)) if luecken else None
    weg, gefuegt, gestutzt = [], {}, []
    for f in sorted((basis.OUT / "gedichte").glob("*.jsonl")):
        neu = []
        for pm in map(json.loads, Path(f).read_text(encoding="utf-8").splitlines()):
            pm["lines"] = [vor_satzzeichen(z) for z in pm["lines"] if not WASSERZEICHEN.search(z)]
            if f.stem in luecken:
                zs = []
                for z in pm["lines"]:
                    z, paare = luecken_schliessen(z, voc)
                    zs.append(z)
                    if paare:
                        gefuegt.setdefault(f"{f.stem}#{pm['nr']}", []).extend(paare)
                pm["lines"] = zs
            while pm["lines"] and KOPF.match(pm["lines"][0].strip()):
                pm["lines"] = pm["lines"][1:]
            # footnotes at the foot of the page: a last block, after an empty line, of footnote lines
            if "" in pm["lines"]:
                i = len(pm["lines"]) - pm["lines"][::-1].index("")
                block = [z for z in pm["lines"][i:] if z.strip()]
                if (block and i > 0 and len(block) <= 4 and GLOSSE.match(block[0].strip())
                        and all(GLOSSE.match(z.strip()) or z.strip()[:1].islower() for z in block)
                        and not any(z.rstrip().endswith((",", "!", "?")) for z in block)):   # a stanza is no footnote
                    gestutzt.append({"stueck": f"{f.stem}#{pm['nr']}", "seite": pm["page"], "fussnote": " / ".join(block)[:120]})
                    pm["lines"] = pm["lines"][:i - 1]
            verse = [z for z in pm["lines"] if z.strip()]
            # a piece made of footnotes only (a footnote line, or the end of one from the page before)
            if verse and len(verse) <= 4 and any(GLOSSE.match(z.strip()) for z in verse) and (
                    GLOSSE.match(verse[0].strip()) or verse[0].strip()[:1].islower()) and not any(
                    z.rstrip().endswith((",", "!", "?")) for z in verse):
                weg.append({"stueck": f"{f.stem}#{pm['nr']}", "seite": pm["page"], "anfang": verse[0][:60]})
                continue
            # at least two lines of two or more words: headings, captions and dates split off a page are no poem
            if sum(len(z.strip()) >= 3 for z in verse) < 2 or sum(len(WORT.findall(z)) >= 2 for z in verse) < 2:
                weg.append({"stueck": f"{f.stem}#{pm['nr']}", "seite": pm["page"], "anfang": verse[0][:60] if verse else ""})
                continue
            if IMPRESSUM.search("\n".join(verse[:4])) and len(verse) <= 30:   # Vermerk am Anfang, nicht im Gedicht
                weg.append({"stueck": f"{f.stem}#{pm['nr']}", "seite": pm["page"], "anfang": verse[0][:60] if verse else ""})
                continue
            neu.append(pm)
        f.write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in neu), encoding="utf-8")
    (basis.OUT / "bereinigt_weg.json").write_text(json.dumps(weg, ensure_ascii=False, indent=1), encoding="utf-8")
    (basis.OUT / "fussnoten_weg.json").write_text(json.dumps(gestutzt, ensure_ascii=False, indent=1), encoding="utf-8")
    if luecken:
        (basis.OUT / "wortluecken.json").write_text(json.dumps(gefuegt, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Impressum-Stücke entfernt:", len(weg), "| Fußnoten abgetrennt:", len(gestutzt), "| Wortlücken geschlossen:", sum(map(len, gefuegt.values())))


if __name__ == "__main__":
    main()
