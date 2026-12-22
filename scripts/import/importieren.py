#!/usr/bin/python3
"""Analysiert die zerlegten Farzona-Gedichte und schreibt sie ins Korpus (corpus.json, gitignored).
Aufruf: importieren.py [--limit N] [ordner ...]
Volltexte bleiben lokal; oeffentlich wird nur knowledge_export.py features."""
import json, sys, time, logging
from dataclasses import asdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "src"))
logging.disable(logging.WARNING)
from wazan.analyzer import EnhancedTajikPoemAnalyzer
from wazan.abgleich import beleg_vergleichen, dichternamen
from wazan.corpus_core import Corpus

sys.path.insert(0, str(Path(__file__).resolve().parent))
import basis  # noqa: E402
DIR = basis.OUT / "gedichte"
# Impressum laut OCR der Titel- und Schlussseiten (Ort, Verlag, Jahr, Auflage)
BAENDE = {
    "ФАРЗОНА_ОЯТИ_ИШҚ": ("Ояти ишқ", 1994, "Душанбе", "Адиб", 5000),
    "ФАРЗОНА_ТО_БЕКАРОНАҲО": ("То бекаронаҳо", 1998, "Хуҷанд", "Нашриёти давлатии ба номи Раҳим Ҷалил", 400),
    "ФАРЗОНА_МЕЪРОҶИ_ШАБНАМ": ("Меъроҷи шабнам", 2000, "Душанбе", "Адиб", 1000),
    "ФАРЗОНА_МУНТАХАБИ_АШЪОР": ("Мунтахаби ашъор", 2001, "Хуҷанд", "Нашриёти давлатии ба номи Раҳим Ҷалил", 200),
    "ФАРЗОНА_ЯК_ҒУНЧА_РОЗ": ("Як ғунча роз", 2005, "Хуҷанд", "Ношир (Druckerei)", 200),
    "ФАРЗОНА_МӮҲРИ_ГУЛИ_МИНО": ("Муҳри гули мино", 2006, "Хуҷанд", "Ношир", 1000),
    "ФАРЗОНА_САД_БАРГИ_ҒАЗАЛ": ("Сад барги ғазал", 2008, "Хуҷанд", "Нури маърифат", 300),
    "ФАРЗОНА_САДУ_ЯК_ҒАЗАЛ": ("Саду як ғазал", 2011, "Душанбе", "Ирфон", 500),
    "ФАРЗОНА_СЕБАРГА": ("Себарга", 2011, "Хуҷанд", "Ношир", 200),
    "ФАРЗОНАИ_ХУҶАНДӢ_ДЕВОН_Панҷсад_ғазали_дилангез": ("Девон. Панҷсад ғазали дилангез", 2014, "Хуҷанд", "Хуросон", 1000),
    "ФАРЗОНА_НАЙСОН": ("Найсон", 2019, "Хуҷанд", "Хуросон", 1700),
    "ФАРЗОНА_НАЙШАКАР": ("Найшакар", 2019, "Душанбе", "Маориф", 10000),
    "ФАРЗОНА_АРҒУНУНИ_ОФТОБ": ("Арғунуни офтоб", 2020, "Душанбе", "Адиб", 1000),
}
# Zweibaendige Sammelausgabe (Мураттиб, Vorwort, ueberwiegend Nachdrucke): keine eigenstaendige Publikation.
# Nachdrucke darin zaehlen als Belege (Wiederveroeffentlichung); Gedichte, die in keinem vorliegenden Band stehen,
# gehen vorlaeufig mit Erstbeleg 2014 ein und sind als 'erstbeleg_sammelausgabe' markiert (Erstdruck unbekannt).
# Bei gleichem Jahr gehen eigenstaendige Baende vor.
SAMMELBAENDE = {
    # Auswahl in drei Bänden (Мунтахаби ашъор дар се муҷаллад); nur Band 1 liegt vor
    "ФАРЗОНА_ҚАТРАЕ_АЗ_МӮЛИЁН_Ҷ_1": ("Қатрае аз Мӯлиён. Ҷ. 1", 2003, "Хуҷанд", "Нури маърифат", 500),
    "ФАРЗОНА_ҲАМА_ГУЛ_ҲАМА_ТАРОНА_Ҷ_1": ("Ҳама гул, ҳама тарона. Ҷ. 1", 2014, "Хуҷанд", "Хуросон-Медиа", 1200),
    "ФАРЗОНА_ҲАМА_ГУЛ_ҲАМА_ТАРОНА_Ҷ_2": ("Ҳама гул, ҳама тарона. Ҷ. 2", 2014, "Хуҷанд", "Хуросон-Медиа", 1200),
}
AUTOREN = {}                                        # ordner -> (name, varianten); leer = Farzona
if not basis.IST_FARZONA:                           # andere Sammlung: alles aus deren baende.csv
    BAENDE, SAMMELBAENDE, AUTOREN = basis.bandliste()
ALLE = {**BAENDE, **SAMMELBAENDE}
FARZONA = ("Farzona", ["Фарзона", "Фарзонаи Хуҷандӣ"])


def autor(ordner):
    return AUTOREN.get(ordner, FARZONA)


def rang(ordner):
    return (ALLE[ordner][1], ordner in SAMMELBAENDE)


def main():
    args = sys.argv[1:]
    limit = None
    if "--limit" in args:
        i = args.index("--limit"); limit = int(args[i + 1]); del args[i:i + 2]
    vols = sorted(args or list(ALLE), key=rang)   # Erstdrucke zuerst, Sammelausgabe nach gleichem Jahr
    an = EnhancedTajikPoemAnalyzer(enable_corpus=False)
    c = Corpus(Path(__file__).resolve().parent.parent.parent / "tajik_corpus")
    erst = json.load(open(DIR.parent / "dubletten.json", encoding="utf-8"))
    df = DIR.parent / "datierung.json"            # Zeitraum fuer nur in der Sammelausgabe belegte Gedichte
    dat = json.load(open(df, encoding="utf-8")) if df.exists() else {}
    pid_of = {}                                   # ordner#nr -> poem id
    t0 = time.time(); done = fail = belege = uebers = 0
    for v in vols:
        title, year, city, pub, run = ALLE[v]
        art = "Sammelausgabe" if v in SAMMELBAENDE else "eigenstaendiger Band"
        poems = [json.loads(l) for l in open(DIR / f"{v}.jsonl", encoding="utf-8")]
        for pm in poems[:limit]:
            text = "\n".join(pm["lines"]).strip()
            k = f"{v}#{pm['nr']}"
            if pm.get("uebersetzung"):
                uebers += 1; continue             # Farzonas Uebersetzungen: nicht als eigene Lyrik
            e = erst.get(k)
            if e and e != k and e in pid_of:      # Nachdruck: Beleg am Erstdruck
                rec = next(p for p in c.data["poems"] if p["id"] == pid_of[e])
                wid = c.upsert_work(c.upsert_author(autor(v)[0]), title, source_type="printed",
                                    publication_year=year, city=city, publisher=pub,
                                    notes=f"{art}; Auflage {run}; OCR tgk")
                rec["attestations"].append({"work_id": wid, "title_as_given": pm["title"] or pm["lines"][0][:50],
                                            "page": pm["page"], "match": "fuzzy_incipit"})
                beleg_vergleichen(rec, rec["attestations"][-1], text, dichternamen(c.data, rec))
                pid_of[k] = rec["id"]; belege += 1; continue
            try:
                res = an.analyze_poem(text)
                analysis = json.loads(json.dumps(asdict(res), default=str))
            except Exception as e:
                analysis = {"error": str(e)[:200]}; fail += 1
            pid_of[k] = c.add_poem(
                title=pm["title"] or pm["lines"][0][:50], text=text, author=autor(v)[0],
                author_kw={"name_variants": autor(v)[1]},
                work_title=title,
                work_kw={"source_type": "printed", "publication_year": year, "city": city,
                         "publisher": pub, "notes": f"{art}; Auflage {run}; OCR tgk"},
                analysis=analysis,
                contributor={"anonymous": True, "source_filename": v, "batch_id": f"ocr_{v}", "page": pm["page"],
                             "erstbeleg_sammelausgabe": v in SAMMELBAENDE,
                             "datierung": dat.get(k)},
            )
            done += 1
            if done % 100 == 0:
                c.save(); print(f"{done} Gedichte, {time.time() - t0:.0f}s", flush=True)
    c.save()
    print(f"FERTIG {done} Gedichte ({fail} Analysefehler), {belege} Nachdrucke als Beleg, "
          f"{uebers} Uebersetzungen ausgelassen, {time.time() - t0:.0f}s; Korpus jetzt {len(c.data['poems'])}")

if __name__ == "__main__":
    main()
