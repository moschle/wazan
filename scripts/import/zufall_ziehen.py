"""Aufruf: zufall_ziehen.py KATALOG.jsonl corpus.json ziehung.tsv

KATALOG.jsonl: Angaben zu den Bänden der Rubrik Назм auf kitobkhon.net (lokal, nicht im Repository).
Draws the random comparison group: up to 5 poetry volumes per decade, one per author, authors not in the corpus."""
import json, random, re, sys, unicodedata
import os
W = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def im_projekt(p):
    """Command-line paths must lie inside the project (data folders linked into it count): no '..' out of it."""
    a = os.path.abspath(p)
    if os.path.commonpath([a, W]) != W:
        sys.exit(f"Pfad außerhalb des Projekts: {p}")
    return a


KAT, KORPUS, AUS = (im_projekt(a) for a in sys.argv[1:4])
SEED = 20261219
WEG = {"Адабиёти классикӣ", "Адабиёти бачагона", "Барои кӯдакон", "Барои наврасон", "Адабиёти ҷаҳон", "Илмӣ",
       "дастури таълимӣ", "Тазкира", "Исломӣ", "Зиндагинома", "рисола", "Мақола", "Китобхонаи мактаб", "афсонаҳо", "Саду як ғазал"}
TITEL_WEG = re.compile(r"(?i)тарҷума|антология|бачагон|кӯдак|шарҳ|рисола|баргузидаи шеъри|ашъори шоирони|фолклор|очерк")
# poets outside Tajikistan's literature (Iran, Afghanistan, Uzbekistan, Pakistan) and classics, set by hand
FREMD = {"Шаҳриёр", "Фурӯғи Фаррухзод", "Муҳаммад Юсуф", "Муҳаммад Иқбол", "Қайсар Аминпур", "Халилуллоҳ Халилӣ",
         "Ҳофизи Шерозӣ", "Абдулқодири Бедил", "Аҳмади Шомлу", "Сӯҳроби Сипеҳрӣ", "Мавлоно", "Саъдӣ", "Ҷомӣ", "Балхӣ", "Шоҳин", "Бедил", "Ҳофиз", "Хайём", "Рӯдакӣ", "Фирдавсӣ", "Носири Хусрав"}
def norm(s):
    s = unicodedata.normalize("NFC", s.lower()).replace("ӣ", "и").replace("ӯ", "у").replace("ё", "е")
    return re.sub(r"[^а-яҳқғҷa-z ]", "", s)
k = json.load(open(KORPUS))
namen = set()
for a in k["authors"].values():
    for n in [a["name"]] + (a.get("name_variants") or []):
        t = norm(n).split()
        if t: namen.add(" ".join(t))
        namen.update(x for x in t if len(x) > 4)          # surname or single name alone
def im_korpus(name):
    t = norm(name).split()
    return " ".join(t) in namen or any(x in namen for x in t if len(x) > 4)
K = [json.loads(l) for l in open(KAT)]
gut, grund = [], {}
for b in K:
    y = re.search(r"\d{4}", b.get("year") or "")
    why = ("Sprache" if b.get("lang") != "Тоҷикӣ" else "kein Jahr" if not y else
           "mehrere/keine Verfasser" if len(b.get("authors") or []) != 1 else
           "Kategorie" if WEG & set(b.get("cats", [])) else
           "nicht tadschikisch/Klassiker" if any(x in b["authors"][0][1] for x in FREMD) else "Titel" if TITEL_WEG.search(b["title"]) else
           "kein Gedichtband" if "Назм" not in b.get("cats", []) and "Шеър" not in b.get("cats", []) else
           "zu dünn" if (b.get("pages") or "0").isdigit() and int(b["pages"] or 0) < 24 else
           "Dichter:in im Korpus" if im_korpus(b["authors"][0][1]) else None)
    if why: grund[why] = grund.get(why, 0) + 1; continue
    b["jahr"] = int(y.group()); b["jahrzehnt"] = b["jahr"] // 10 * 10; gut.append(b)
rng = random.Random(SEED)
gut.sort(key=lambda b: b["s"]); rng.shuffle(gut)
autoren, zeilen = set(), []
for d in sorted({b["jahrzehnt"] for b in gut}):
    rang = 0
    for b in gut:
        if b["jahrzehnt"] != d or b["authors"][0][0] in autoren: continue
        rang += 1
        rolle = "gezogen" if rang <= 5 else "ersatz" if rang <= 8 else None
        if not rolle: break
        autoren.add(b["authors"][0][0])
        zeilen.append([str(d), rolle, str(rang), b["s"], b["authors"][0][0], b["authors"][0][1], b["title"], str(b["jahr"]), b.get("pages", ""), b.get("pub", "")])
with open(AUS, "w") as f:
    f.write(f"# Zufallsvergleich kitobkhon.net, Seed {SEED}, gezogen 2026-12-18 aus {len(K)} Bänden der Rubrik Назм; {len(gut)} geeignet; ausgeschlossen: {json.dumps(grund, ensure_ascii=False)}\n")
    f.write("jahrzehnt\trolle\trang\tslug\tautor_slug\tautor\ttitel\tjahr\tseiten\tverlag\n")
    for z in zeilen: f.write("\t".join(z) + "\n")
print(len(gut), grund)
for z in zeilen: print(z[0], z[1], z[2], z[5], "|", z[6][:50], z[7], z[8])
