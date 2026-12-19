"""Prüft jede Wortform des Korpus ohne Sprachmodell und zeigt, in welchen Bänden eine zweite Lesung am Seitenbild lohnt.

Verdächtig ist eine Form, auf die eines zutrifft (das erste zählt):
  zeichen       fremdes Zeichen im Wort (lateinisch, Altkodierung, Ziffer)
  verwechslung  im Korpus höchstens zweimal, und mit genau einem getauschten Buchstaben (х/ҳ, ч/ҷ, к/қ, г/ғ, и/ӣ/й, у/ӯ)
                eine Form, die mindestens zehnmal so oft und mindestens zehnmal vorkommt
  buchstabe     nur in einem Band, nicht im Lexikon, kein bekannter Stamm mit Endung, und genau ein Buchstabe trennt sie
                von einer Form mit mindestens zwanzig Vorkommen
  unbelegt      nur in einem Band, nicht im Lexikon, kein bekannter Stamm mit Endung
Belegt ist eine Form, die in zwei Bänden steht oder im Lexikon. Verdacht ist kein Fehler: Seltene Wörter, Namen und
Neubildungen fallen mit hinein. Umgekehrt bleibt ein Lesefehler unbemerkt, der ein anderes bekanntes Wort ergibt.

Aufruf: python3 scripts/import/wortpruefung.py  ->  data/import/wortpruefung.tsv (nur Zahlen je Band) und lokal
tajik_corpus/corpus/wortverdacht.tsv (Form, Klasse, Vorschlag, Gedicht, Zeile)"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verzeichnis_abgleich as A  # noqa: E402

TJ = "абвгғдеёжзиӣйкқлмнопрстуӯфхҳчҷшъэюяцщыь"
WORT = re.compile(r"[^\W_]+(?:[-’'][^\W_]+)*")
TAUSCH = {"х": "ҳ", "ҳ": "х", "ч": "ҷ", "ҷ": "ч", "к": "қ", "қ": "к", "г": "ғ", "ғ": "г", "и": "ӣй", "ӣ": "ий", "й": "иӣ",
          "у": "ӯ", "ӯ": "у"}
ENDE = ("ро", "и", "у", "ву", "ю", "ам", "ат", "аш", "амон", "атон", "ашон", "ем", "ед", "анд", "аст", "ҳо", "он", "гон",
        "ён", "ӣ", "гӣ", "е", "ае", "а", "да", "м", "т", "ш", "д", "ҳои", "ҳоям", "ҳоят", "ҳояш", "ҳоро", "они", "онро", "тар",
        "тарин", "ии", "ию", "иро", "ям", "ят", "яш", "яд", "янд", "ед", "ӣд", "й", "йи", "ак", "аке", "аки", "ҳову", "ону",
        "амро", "атро", "ашро", "аму", "ату", "ашу", "андо", "аю", "ои", "вор", "гар", "зор", "она", "ча", "сон")
VOR = ("ме", "на", "наме", "би", "бе", "бо", "но", "ба", "ҳаме", "ма", "дар", "бар", "ҳам", "пур", "бу", "к", "з", "н")


def stamm(w, gut, tiefe=2):
    """Lässt sich die Form aus einer belegten durch Vorsilbe, Endung oder Zusammensetzung bilden?"""
    if w in gut:
        return True
    if tiefe == 0:
        return False
    for e in ENDE:
        if w.endswith(e) and len(w) - len(e) >= 2 and stamm(w[:-len(e)], gut, tiefe - 1):
            return True
    for v in VOR:
        if w.startswith(v) and len(w) - len(v) >= 3 and stamm(w[len(v):], gut, tiefe - 1):
            return True
    return any(w[:i] in gut and w[i:] in gut for i in range(3, len(w) - 2))


def nachbarn(w):
    for i, c in enumerate(w):
        yield w[:i] + w[i + 1:]
        for x in TJ:
            if x != c:
                yield w[:i] + x + w[i + 1:]
            yield w[:i] + x + w[i:]


def textquelle(v):
    """'Textschicht', wenn alle Wörter den festen Wert 96 tragen (textschicht.py), sonst 'Texterkennung'."""
    b = next((b for b in A.BASEN if (A.W / "data" / b / v).is_dir()), None)
    if not b:
        return "eigene Datei"
    n = k = 0
    for f in sorted((A.W / "data" / b / v).rglob("p*.tsv"))[10:60:5]:
        for z in f.read_text(encoding="utf-8").split("\n"):
            q = z.split("\t")
            if len(q) > 11 and q[0] == "5" and q[11].strip():
                n += 1
                k += q[10] == "96"
    return "Textschicht" if n and k == n else "Texterkennung"


def main():
    K = json.loads((A.W / "tajik_corpus/corpus/corpus.json").read_text(encoding="utf-8"))["poems"]
    zahl, baende, fund = Counter(), defaultdict(set), defaultdict(list)
    for p in K:
        v = p["contributor"].get("source_filename")
        for i, z in enumerate(p["text"].split("\n"), 1):
            for w in WORT.findall(z):
                for t in re.split(r"[-’']", w.lower().replace("ў", "ӯ")):      # ў: im Druck alter Bände für ӯ, kein Lesefehler
                    if t and not t.isdigit():
                        zahl[t] += 1
                        baende[t].add(v)
                        fund[t].append((p["id"], i, v))
    lex = set()
    for f in ("tajik_lexicon.json", "vokallaengen.json"):
        d = json.loads((A.W / "data" / f).read_text(encoding="utf-8"))
        stapel = [d]
        while stapel:
            x = stapel.pop()
            if isinstance(x, dict):
                lex.update(k.lower() for k in x if re.fullmatch(f"[{TJ}]+", k.lower()))
                stapel += x.values()
            elif isinstance(x, list):
                lex.update(k.lower() for k in x if isinstance(k, str) and re.fullmatch(f"[{TJ}]+", k.lower()))
                stapel += [k for k in x if isinstance(k, (dict, list))]
    gut = {w for w in zahl if len(baende[w]) >= 2 and re.fullmatch(f"[{TJ}]+", w)} | lex
    verdacht = {}
    for w, n in zahl.items():
        if not re.fullmatch(f"[{TJ}]+", w):
            verdacht[w] = ("zeichen", "")
            continue
        if n <= 2 and len(w) >= 3 and w not in lex:
            t = max((w[:i] + x + w[i + 1:] for i, c in enumerate(w) for x in TAUSCH.get(c, "")), key=lambda y: zahl[y], default="")
            if zahl[t] >= 10 * n and zahl[t] >= 10:
                verdacht[w] = ("verwechslung", t)
                continue
        if w in gut or len(w) < 3 or stamm(w, gut):
            continue
        t = max(nachbarn(w), key=lambda y: zahl[y]) if len(w) >= 5 else ""
        verdacht[w] = ("buchstabe", t) if t and zahl[t] >= 20 else ("unbelegt", "")
    je = defaultdict(Counter)
    for w, n in zahl.items():
        for _, _, v in fund[w]:
            je[v]["woerter"] += 1
            if w in verdacht:
                je[v][verdacht[w][0]] += 1
    art = ("zeichen", "verwechslung", "buchstabe", "unbelegt")
    R = []
    for v, c in je.items():
        s = sum(c[a] for a in art)
        formen = sum(v in baende[w] for w in verdacht)
        R.append([v, textquelle(v), c["woerter"], formen, s, round(100 * s / c["woerter"], 2), *(c[a] for a in art)])
    R.sort(key=lambda r: -r[5])
    with open(A.W / "data/import/wortpruefung.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["band", "textquelle", "woerter", "verdaechtige_formen", "verdaechtige_vorkommen", "anteil_prozent", *art])
        w.writerows(R)
    with open(A.W / "tajik_corpus/corpus/wortverdacht.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["form", "klasse", "haeufige_nachbarform", "gedicht", "zeile", "band"])
        for x, (a, t) in sorted(verdacht.items(), key=lambda y: (art.index(y[1][0]), y[0])):
            w.writerows([x, a, t, *g] for g in fund[x])
    for q in ("Textschicht", "Texterkennung", "eigene Datei"):
        r = [x for x in R if x[1] == q]
        n = sum(x[2] for x in r)
        print(q, len(r), "Bände", n, "Wörter", *(f"{a} {sum(x[6 + i] for x in r)}" for i, a in enumerate(art)),
              f"zusammen {100 * sum(x[4] for x in r) / max(1, n):.2f} %")
    print(len(zahl), "Wortformen,", len(verdacht), "verdächtig")


if __name__ == "__main__":
    main()
