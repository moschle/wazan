"""umschrift.py PARSTRANSLIT_CT2_TGFA MODELLORDNER [--eichung PAARE.json] -- zweiter Arm der persischen Gegenprüfung.

Die kyrillischen Verse gebundener Gedichte werden mit ParsTranslit (Merchant & Tang 2026, ctranslate2-Modell ct2_tgfa aus
github.com/merchantrayyan/ParsTranslit, MIT) in persische Schrift umgeschrieben und vom persischen Maßmodell gelesen
(Klasse je Gedicht wie in persisch_gegenpruefung.py: Mehrheit der Halbverse mit Sicherheit ≥ 0,5).
Auswahl: wazan liest das Gedicht gebunden in einem der 10 Maße des Modells; ohne verschlossenen Testanteil.
Die Umschrift entsteht aus dem tadschikischen Text, den auch wazan liest: unabhängig sind die Verfahren, nicht die Vorlage.
Deshalb getrennt von der echten Kontrollgruppe (data/validierung/persisch_umschrift.json) und nicht in deren Schwelle.
--eichung: Liste {verse: [[kyrillisch, persisch], ...]} echter Paare; vergleicht das Modellurteil über die Umschrift mit dem
über die gedruckte persische Fassung. Braucht ctranslate2, torch, transformers und den lokalen Korpus."""
import json
import logging
import os
import re
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

W = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(W / "src"), str(W / "scripts/pruefung"), str(Path(__file__).parent)]
logging.disable(logging.WARNING)
from daten import rein  # noqa: E402
import persisch_gegenpruefung as pg  # noqa: E402

KYR = re.compile(r"[а-яёӣӯҳқғҷ]")


def gedichtverse(p):
    v = [l for l in p["text"].split("\n") if KYR.search(l.lower()) and not re.fullmatch(r"[\d\s.*]+", l)]
    if p.get("title") and v and v[0].strip().upper() == p["title"].strip().upper():
        v = v[1:]
    return v


def umschreiben(zeilen, ct2):
    import ctranslate2
    tr = ctranslate2.Translator(str(ct2), inter_threads=8)
    def ein(z):
        z = re.sub(r"[^а-яёӣӯҳқғҷ\- ]", " ", z.lower().replace("ё", "е"))
        return list("_".join(f"@{x.strip('-')}$" for x in z.split() if x.strip("-"))) or ["@", "$"]
    einzig = sorted(set(zeilen), key=len); erg = {}
    for i in range(0, len(einzig), 512):
        teil = einzig[i:i + 512]
        for z, r in zip(teil, tr.translate_batch([ein(z) for z in teil], beam_size=3, max_batch_size=64)):
            erg[z] = "".join(r.hypotheses[0]).replace("@", "").replace("$", "").replace("_", " ").strip()
    return [erg[z] for z in zeilen]


def modell(zeilen, mdir):
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    tok = AutoTokenizer.from_pretrained(mdir); m = AutoModelForSequenceClassification.from_pretrained(mdir).eval()
    dev = "mps" if torch.backends.mps.is_available() else "cpu"; m.to(dev)
    z = [rein(x) for x in zeilen]; einzig = sorted(set(z), key=len); erg = {}
    with torch.no_grad():
        for i in range(0, len(einzig), 256):
            t = einzig[i:i + 256]
            pr = torch.softmax(m(**tok(t, padding=True, truncation=True, max_length=40, return_tensors="pt").to(dev)).logits, -1).cpu()
            for s, k, w in zip(t, pr.argmax(-1).tolist(), pr.max(-1).values.tolist()):
                erg[s] = (k, w)
    return [erg[x] for x in z]


def gedicht(zs):
    c = Counter(k for k, w in zs if w >= 0.5)
    top, n = c.most_common(1)[0] if c else (None, 0)
    return top, round(n / len(zs), 3)


def bericht(rs, a="wazan", b="modell_mass"):
    g = sum(r[a] == r[b] for r in rs)
    return {"gedichte": len(rs), "gleich": g, "anteil": round(g / len(rs), 3),
            "kappa": round(pg.kappa([str(r[a]) for r in rs], [str(r[b]) for r in rs]), 3)}


def json_pfad(arg):
    """Eine .json-Datei im Arbeitsordner, im Repository oder im persischen Arbeitsordner (WAZAN_PERSISCH_ORDNER)."""
    p = os.path.realpath(arg)
    basen = (os.getcwd(), W, os.environ.get("WAZAN_PERSISCH_ORDNER", os.path.expanduser("~/wazan_persisch")))
    for basis in map(os.path.realpath, basen):
        if p.startswith(basis + os.sep) and p.endswith(".json") and os.path.isfile(p):
            return p
    sys.exit(f"{arg}: nur .json-Dateien im Arbeitsordner, im Repository oder in WAZAN_PERSISCH_ORDNER")


def main():
    ct2, mdir = Path(sys.argv[1]), Path(sys.argv[2])
    liste = json.loads(pg.LISTE.read_text(encoding="utf-8"))
    if "--eichung" in sys.argv:
        paare = json.loads(Path(json_pfad(sys.argv[sys.argv.index("--eichung") + 1])).read_text(encoding="utf-8"))
        ky = [k for p in paare for k, _ in p["verse"]]; fa = [f for p in paare for _, f in p["verse"]]
        u, e = modell(umschreiben(ky, ct2), mdir), modell(fa, mdir)
        i, rs = 0, []
        for p in paare:
            n = len(p["verse"]); rs.append({"umschrift": gedicht(u[i:i + n])[0], "echt": gedicht(e[i:i + n])[0]}); i += n
        print("Eichung, Umschrift gegen echte Fassung:", bericht(rs, "umschrift", "echt"))
        return
    from wazan.analyzer import EnhancedTajikPoemAnalyzer
    from wazan.corpus_core import extract_features
    korpus = json.loads(pg.KORPUS.read_text(encoding="utf-8"))["poems"]
    gesperrt = set(json.loads((W / "data/validierung/testanteil_2026_12/schluessel.json").read_text())["ids"])
    an = EnhancedTajikPoemAnalyzer(enable_corpus=False); auswahl = []
    for p in korpus:
        if p["id"] in gesperrt or p["features"].get("meter_status") == "free_verse":
            continue
        f = extract_features(json.loads(json.dumps(asdict(an.analyze_poem(p["text"])), default=str)))
        k = pg.klasse(f.get("meter"), liste["klassen"])
        if f.get("meter_status") != "free_verse" and isinstance(k, int) and gedichtverse(p):
            auswahl.append((p, k))
    zeilen = [z for p, _ in auswahl for z in gedichtverse(p)]
    mz = modell(umschreiben(zeilen, ct2), mdir)
    i, rows = 0, []
    for p, k in auswahl:
        n = len(gedichtverse(p)); top, ant = gedicht(mz[i:i + n]); i += n
        m = re.search(r"_(\d{4})$", p.get("work_id") or "")
        rows.append({"id": p["id"], "autor": p["author_id"][2:], "jahr": int(m.group(1)) if m else None, "verse": n,
                     "wazan": k, "modell_mass": top, "modell_anteil": ant})
    print("Umschrift, wazan gegen Modell:", bericht(rows))


if __name__ == "__main__":
    main()
