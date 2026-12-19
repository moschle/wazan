"""Hält jede gedruckte Verszeile jedes Bandes gegen das Korpus (ohne Sprachmodell).

Eine Zeile gilt als vorhanden, wenn ein einziges Korpusgedicht mindestens 70 % ihrer Fünf-Zeichen-Folgen enthält.
Nicht vorhandene Zeilen zählen nur als fehlende Verse, wenn mindestens drei auf einer Seite aufeinander folgen und der
Abschnitt wie Verse aussieht (großer Anfangsbuchstabe, kurze Zeilen, bekannte Wörter). Als Fehlstelle erscheinen deshalb
auch Textvarianten anderer Ausgaben, Motti und Impressum; umgekehrt entgehen der Zählung Prosagedichte, klein beginnende
Verse und schlecht gelesene Seiten. Nicht gezählt werden Inhaltsverzeichnis und Fremdteile (gattung.json).

Aufruf: python3 scripts/import/zeilen_abdeckung.py   ->  data/import/abdeckung.tsv (nur Positionen, kein Text)"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verzeichnis_abgleich as A  # noqa: E402

WORT = re.compile(r"[а-яёӣӯғқҳҷ]{3,}")
GROSS = re.compile(r"\W*[А-ЯЁӢӮҒҚҲҶІЇЎЌЊЉЂЃЋ]")


def f5(t):
    return {t[i:i + 5] for i in range(len(t) - 4)}


def fremdseiten(note):
    s = set()
    for f in (note or {}).get("fremdteile") or []:
        for a, b in re.findall(r"(\d+)(?:–(\d+))?", str(f.get("seiten") or "")):
            s.update(range(int(a), int(b or a) + 1))
    return s


def versartig(L, bekannt):
    w = WORT.findall(" ".join(L).lower())
    return (bool(w) and sum(x in bekannt for x in w) >= 0.6 * len(w) and sorted(map(len, L))[len(L) // 2] < 58
            and sum(bool(GROSS.match(x)) for x in L) >= 0.6 * len(L))


def main():
    D = json.loads((A.W / "tajik_corpus/corpus/corpus.json").read_text(encoding="utf-8"))
    K = D["poems"]
    noten = json.loads((A.W / "data/import/gattung.json").read_text(encoding="utf-8"))
    zahl, inv, baende = Counter(), defaultdict(list), Counter()
    for n, p in enumerate(K):
        zahl.update(set(WORT.findall(p["text"].lower())))
        bei = [b["zeile"] for b in p.get("beitext") or []] + [p.get("title") or "", p.get("motto") or ""]
        for t in f5(A.norm("\n".join([p["text"], *bei]))):
            inv[t].append(n)
        baende[p["contributor"].get("source_filename")] += 1
    bekannt = {w for w, n in zahl.items() if n >= 3}
    zeilen = []
    for v in sorted(x for x in baende if x):
        basis = next((b for b in A.BASEN if (A.W / "data" / b / v).is_dir()), None)
        if not basis:
            continue
        S = A.seiten(basis, v)
        aus = set(A.verzeichnisseiten(S)) | fremdseiten(noten.get(v))
        da, stellen = 0, []
        for s in sorted(set(S) - aus):
            lauf = []
            for x in [*S[s], None]:
                q = f5(A.norm(x)) if x is not None else None
                if q is not None and len(q) < 5:
                    continue
                c = Counter(n for t in q for n in inv.get(t, ())) if q else None
                if q and (not c or c.most_common(1)[0][1] < 0.7 * len(q)):
                    lauf.append(x.strip())
                    continue
                if len(lauf) >= 3 and versartig(lauf, bekannt):
                    stellen.append((s, len(lauf)))
                lauf = []
                da += x is not None
        fehlt = sum(n for _, n in stellen)
        zeilen.append([v, len(S), da + fehlt, da, fehlt, f"{100 * da / max(1, da + fehlt):.1f}",
                       " ".join(f"{s}:{n}" for s, n in stellen)])
        print(*zeilen[-1][:6], flush=True)
    with open(A.W / "data/import/abdeckung.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["band", "seiten", "verszeilen", "im_korpus", "fehlend", "anteil", "stellen_seite_zeilen"])
        w.writerows(zeilen)
    a, b = sum(z[2] for z in zeilen), sum(z[3] for z in zeilen)
    print(f"SUMME {len(zeilen)} Bände, {a} Verszeilen, {b} im Korpus ({100 * b / a:.2f} %), {a - b} fehlend")


if __name__ == "__main__":
    main()
