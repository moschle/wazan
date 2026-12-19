"""Trägt Gedichte nach, die der zeilenweise Abgleich (zeilen_abdeckung.py) als fehlend gezeigt hat (19.12.2026).

Die Stellen stehen unten nur als Band, Seite und Zeilennummer; der Text kommt aus den Seiten des Bandes. Stücke, die
schon im Korpus stehen, werden nur als Fundstelle eingetragen. Ohne --ausfuehren wird nur gezeigt, was geschähe.
Mit --salom nur die Einzelverse („муфрадот“) aus dem „Салом“ von Рустами Ваҳҳоб; sie bekommen das Feld form = einzelvers."""
import json
import logging
import re
import sys
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verzeichnis_abgleich as A  # noqa: E402

sys.path.insert(0, str(A.W / "src"))
logging.disable(logging.WARNING)
B = "аӣяюеёиоуӯэ"
KOPF = re.compile(r"^(\W*\d{1,3}\W*|Куллиёти ашъор|Лоиқ Шералӣ|Бозор Собир|Ҷовидона|Гулрухсор|Дубайтиҳо)$", re.I)
JOV, SHOKH = "gulrukhsor-safieva__jovidona", "bozor-sobir__shokhi-kalam"
LOIQ, YAK = "loik-sherali__kulliyot-ustod-loik", "mumin-kanoat__yak-chaman-sukhan"
OINA, KARIM = "mumin-kanoat__oinai-beghubori-man", "karim-devona__satrhoi-otashin"
BEIWERK = re.compile(r"^(\(.*\)|\W*(19|20)\d\d(\W*(19|20)\d\d)?\W*|\W+|\*\s*\w.*|\d\s*\.\s*\w.*)$")
SALOM = "rustami-vahhob__salom"
STERN = re.compile(r"^\W*\*[\s*]*$")


def zeilen(v):
    basis = next(b for b in A.BASEN if (A.W / "data" / b / v).is_dir())
    return {s: [z.strip() for z in ls if z.strip()] for s, ls in A.seiten(basis, v).items()}


def gross(z):
    b = [c for c in z if c.isalpha()]
    return len(b) >= 3 and sum(c.isupper() for c in b) > 0.85 * len(b)


def reim(a, b):
    """Grober Gleichklang am Versende: die letzten zwei Buchstaben stimmen überein."""
    return A.norm(a)[-2:] == A.norm(b)[-2:]


def gruppen(S, seiten, n, reihe):
    """Reihe ohne Sternchen in Stücke zu n Zeilen teilen, so dass möglichst viele Reime an der richtigen Stelle stehen.

    Eine klein beginnende Zeile setzt die vorige fort (umbrochener Langvers); Zeilen, die keine Verse sind, fallen heraus."""
    L = []
    for s in seiten:
        for z in S[s]:
            if KOPF.match(z) or gross(z) or STERN.match(z):
                continue
            if L and z[0].islower():
                L[-1] = (L[-1][0] + " " + z, L[-1][1])
            else:
                L.append((z, s))
    best = [(0.0, 0)] + [(1e9, 0)] * len(L)
    for i in range(1, len(L) + 1):
        w = [(best[i - 1][0] + 3, 1)]
        if i >= n:
            t = [L[k][0] for k in range(i - n, i)]
            w.append((best[i - n][0] + (0 if reim(t[0], t[1]) else 0.5 if reim(t[1], t[-1]) and n == 4 else 1), n))
        best[i] = min(w)
    out, i = [], len(L)
    while i:
        k = best[i][1]
        if k == n:
            out.append({"titel": None, "reihe": reihe, "seite": L[i - k][1], "zeilen": [z for z, _ in L[i - k:i]]})
        i -= k
    return out[::-1]


def jovidona(S):
    """S. 87–170: Titel in Großbuchstaben, Vierzeiler, Zweizeiler und Bayt durch Sternchen; die zwei Langgedichte ganz."""
    out, akt, reihe, lang = [], None, None, None
    klammer = False
    for s in range(87, 171):
        for z in S.get(s, []) if s != 107 else []:                   # S. 107 ist ein Trennblatt
            if STERN.match(z):
                pass
            elif klammer or z.startswith("(") and ")" not in z and not lang:     # Widmung über mehrere Zeilen
                klammer = ")" not in z
                continue
            if not STERN.match(z) and (KOPF.match(z) or BEIWERK.match(z)):
                continue
            if s in (143, 161) and lang != s:
                lang, reihe = s, "МАНЗУМАҲО"
                akt = {"titel": z, "reihe": reihe, "seite": s, "zeilen": []}
                out.append(akt)
                kopf = True                                          # Widmungen bis zur Überschrift ОҒОЗ sind Beiwerk
                continue
            if lang:
                if kopf:
                    kopf = z != "ОҒОЗ"
                elif not STERN.match(z) and not gross(z):
                    akt["zeilen"].append(z)
                continue
            if gross(z):
                if z.strip() in ("РУБОИЁТ", "ДУБАЙТӢ", "БАЙТ"):
                    reihe, akt = z, None
                elif akt and not akt["zeilen"] and akt["titel"]:
                    akt["titel"] += " " + z
                else:
                    reihe = None if s < 107 else reihe
                    akt = {"titel": z, "reihe": reihe, "seite": s, "zeilen": []}
                    out.append(akt)
                continue
            if STERN.match(z):
                if reihe:
                    akt = None
                continue
            if akt is None:
                akt = {"titel": None, "reihe": reihe, "seite": s, "zeilen": []}
                out.append(akt)
            akt["zeilen"].append(z)
    return out


def stueck(S, titel, von, bis, reihe=None):
    """Gedicht von (Seite, Zeile) bis (Seite, Zeile), beide einschließlich, Zeilen ab 0 gezählt."""
    z = [x for s in range(von[0], bis[0] + 1) for i, x in enumerate(S[s])
         if (s, i) >= von and (s, i) <= bis and not KOPF.match(x)]
    return {"titel": titel, "reihe": reihe, "seite": von[0], "zeilen": z}


def plan():
    P = {JOV: jovidona(zeilen(JOV))}
    S = zeilen(SHOKH)
    P[SHOKH] = gruppen(S, range(279, 287), 4, "ЧОРПОРА") + gruppen(S, range(287, 291), 4, "ГУЛҶӮШ")
    S = zeilen(LOIQ)
    P[LOIQ] = gruppen(S, range(462, 513), 4, "ДУБАЙТӢ") + gruppen(S, range(513, 530), 2, "БАЙТ")
    S, T = zeilen(YAK), "ТОҶИКИСТОН – ИСМИ МАН"
    P[YAK] = [stueck(S, f"{T}: {n}", a, b, T) for n, a, b in (
        ("Нақши аввал", (47, 25), (49, 21)), ("Нақши сонӣ", (49, 23), (51, 99)), ("Нақши сеюм", (52, 1), (54, 19)),
        ("Нақши чорум", (54, 21), (57, 15)), ("Нақши панҷум", (57, 17), (58, 30)))]
    P[OINA] = [stueck(zeilen(OINA), "ЁД", (27, 0), (27, 28))]
    S = zeilen(KARIM)
    P[KARIM] = [stueck(S, "БА ДӮСТ", (13, 1), (14, 5)), stueck(S, "ТАҚДИРИ МАН", (14, 7), (14, 22))]
    return P


def salom():
    """S. 226–249: je zwei Zeilen ein Einzelvers; nur die ersten vier Zeilen gehören durch Sinn und Reim zusammen."""
    S, out = zeilen(SALOM), []
    for s in range(226, 250):
        L = []
        for z in S[s]:
            if KOPF.match(z) or "(Сохтаи муаллиф)" in z or s == 226 and (gross(z) or z.startswith(("«", "("))):
                continue
            if L and z[0].islower():
                L[-1] += " " + z
            else:
                L.append(z)
        if len(L) % 2:
            print("ungerade Zeilenzahl, S.", s, len(L))
        out += [{"titel": None, "reihe": "ҲАЗОР БАДЕҲА", "seite": s, "zeilen": L[i:i + 2]} for i in range(0, len(L), 2)]
    out[0]["zeilen"] += out.pop(1)["zeilen"]
    return {SALOM: out}


def abgleich(K, P):
    """Zu jedem Stück das ähnlichste Gedicht im Korpus und der Anteil gemeinsamer Fünf-Zeichen-Folgen."""
    f5 = lambda t: {t[i:i + 5] for i in range(len(t) - 4)}  # noqa: E731
    inv = defaultdict(set)
    for n, p in enumerate(K):
        for t in f5(A.norm(p["text"])):
            inv[t].add(n)
    for x in P.values():
        for g in x:
            q = f5(A.norm(" ".join(g["zeilen"])))
            c = Counter(n for t in q for n in inv.get(t, ()))
            n, k = c.most_common(1)[0] if c else (0, 0)
            g["nah"], g["anteil"] = K[n]["id"], k / max(1, len(q))


def verlaengern(p):
    """P11502 hatte nur die ersten acht Verse."""
    from wazan.corpus_core import text_hash
    z = [re.sub(r"\s+([,.!?;:])", r"\1", t) for t in stueck(zeilen("loik-sherali__kulliyoti-ashor"), "", (270, 0), (272, 19))["zeilen"]]
    print("P11502:", len(p["text"].split("\n")), "->", len(z))
    if len(z) > len(p["text"].split("\n")):
        p["text"] = "\n".join(z)
        p["text_sha256"] = text_hash(p["text"])


def main():
    from wazan.analyzer import EnhancedTajikPoemAnalyzer
    from wazan.corpus_core import Corpus
    c = Corpus(A.W / "tajik_corpus")
    K = c.data["poems"]
    nur_salom = "--salom" in sys.argv
    P = salom() if nur_salom else plan()
    abgleich(K, P)
    werk = {}
    for p in K:
        werk.setdefault(p["contributor"].get("source_filename"), p["work_id"])
    nach = {p["id"]: p for p in K}
    an = EnhancedTajikPoemAnalyzer(enable_corpus=False)
    bericht, spur = Counter(), []
    for v, x in P.items():
        w = next(y for y in c.data["works"].values() if y["id"] == werk[v]) if isinstance(c.data["works"], dict) \
            else next(y for y in c.data["works"] if y["id"] == werk[v])
        dichter = next(p["author_id"] for p in K if p["contributor"].get("source_filename") == v)
        for g in x:
            if not g["zeilen"]:
                continue
            titel = g["titel"] or g["zeilen"][0][:50]
            if g["anteil"] >= 0.6:
                p = nach[g["nah"]]
                if any(a["work_id"] == werk[v] for a in p["attestations"]):
                    bericht[v, "schon belegt"] += 1
                else:
                    p["attestations"].append({"work_id": werk[v], "title_as_given": titel, "page": g["seite"],
                                              "match": "zeilenabgleich"})
                    bericht[v, "Fundstelle ergänzt"] += 1
                continue
            text = "\n".join(g["zeilen"])
            n = len(K)
            try:
                an.analyze_poem(text)
            except ValueError:                                   # ein Einzelvers, dessen erste Zeile als Titel gilt
                bericht[v, "ausgelassen, nicht analysierbar"] += 1
                print("ausgelassen: S.", g["seite"])
                continue
            pid = c.add_poem(title=titel, text=text, author=c.data["authors"][dichter]["name"], work_title=w["title"],
                             analysis=json.loads(json.dumps(asdict(an.analyze_poem(text)), default=str)),
                             contributor={"anonymous": True, "source_filename": v, "batch_id": f"ocr_{v}", "page": g["seite"],
                                          "nachtrag": "2026-12-19"})
            q = next(p for p in reversed(K) if p["id"] == pid)
            q["attestations"][0]["page"] = g["seite"]
            if g["reihe"]:
                q["teil_von"] = g["reihe"]
            if len(g["zeilen"]) == 2:
                q["form"] = "einzelvers"
            assert q["work_id"] == werk[v], (v, q["work_id"])
            bericht[v, "neu" if len(K) > n else "gleicher Text"] += 1
            spur.append({"id": pid, "band": v, "seite": g["seite"], "zeilen": len(g["zeilen"]), "reihe": g["reihe"]})
    if not nur_salom:
        verlaengern(nach["P11502"])
    for k, n in sorted(bericht.items()):
        print(*k, n)
    if "--ausfuehren" in sys.argv:
        c.save()
        name, lang = ("nachtrag_2026-12-19_salom.json", []) if nur_salom else ("nachtrag_2026-12-19.json", ["P11502"])
        (A.W / "data/import" / name).write_text(
            json.dumps({"quelle": "scripts/import/nachtrag_luecken.py", "verlaengert": lang, "neu": spur},
                       ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
