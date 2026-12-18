"""Datensatz Persian-Poetry-Rhythm-Detection (kasraSMD, MIT): Halbverse mit Maßklasse 0-9, Teilung nach Gedicht."""
import csv, os, random, re, unicodedata
from pathlib import Path
# Arbeitsordner außerhalb des Repositorys: dl/VersesRhythm_DataFrame.csv hinein, modell/ entsteht dort
ARBEIT = Path(os.environ.get("WAZAN_PERSISCH_ORDNER", Path.home() / "wazan_persisch"))
DL = ARBEIT / "dl"
KLASSEN = {
    0: "ramal musamman maḥdhūf", 1: "ramal musaddas maḥdhūf", 2: "ramal musamman makhbūn maḥdhūf",
    3: "khafīf musaddas makhbūn maḥdhūf", 4: "mutaqārib musamman maḥdhūf", 5: "mujtathth musamman makhbūn maḥdhūf",
    6: "hazaj musaddas maḥdhūf", 7: "hazaj musamman sālim", 8: "muḍāriʿ musamman akhrab makfūf maḥdhūf",
    9: "hazaj musamman akhrab makfūf maḥdhūf"}


def rein(s):
    s = unicodedata.normalize("NFC", s).replace("ك", "ک").replace("ي", "ی").replace("‌", " ")
    s = re.sub(r"[ً-ْٰ]", "", s)            # Harakat
    s = re.sub(r"[^؀-ۿ ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def laden(seed=1):
    rows = list(csv.DictReader(open(DL / "VersesRhythm_DataFrame.csv", encoding="utf-8")))
    gruppen = sorted({(r["poet"], r["book_name"], r["title"]) for r in rows})
    random.Random(seed).shuffle(gruppen)
    test = set(gruppen[: len(gruppen) // 10])
    tr, te = [], []
    for r in rows:
        y = int(r["Rhythm_Encoder"])
        for h in r["verses"].split("/"):
            h = rein(h)
            if len(h.split()) >= 3:
                ((te if (r["poet"], r["book_name"], r["title"]) in test else tr)).append((h, y))
    return tr, te
