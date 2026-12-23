#!/usr/bin/env python3
"""seiten_lesen.py -- Bonsai liest jede Seite der gescannten Bände einmal; ein Skript hält die Lesung gegen das Korpus.

Aufruf: seiten_lesen.py lauf     alle Seiten, setzt nach Abbruch fort; wartet, solange Bonsai nicht antwortet
        seiten_lesen.py stand    eine Zeile: Seiten fertig, Tempo, voraussichtliches Ende, Funde
        seiten_lesen.py liste    Verszeilen ohne Gegenstück im Korpus (lokal, mit Text); mit --alle auch Beitext und
                                 Wiederholungen, jede Zeile mit ihrer Art; mit --persisch die Seiten in persischer Schrift
        seiten_lesen.py schrift  Schrift der Seiten mit Funden bestimmen, die noch keine haben (Tesseract, lokal)

Das Modell schreibt jede Seite ab (wazan.ki.seite_lesen). Jede gelesene Zeile wird im Korpus gesucht: in den Gedichten
der Seite (auch Titel, Widmung, Motto) und, für Nachdrucke, im ganzen Korpus. Was nirgends steht, ist ein Fund: eine
fehlende Verszeile, aber auch Vorwort, Fußnote oder ein Lesefehler des Modells. Funde sind Vorschläge; eingetragen wird
nur, was am Seitenbild bestätigt ist. Das Korpus wird nie geändert.

Reihenfolge: zuerst Seiten, die die zweite Texterkennung nicht ganz erklären konnte, dann alle übrigen.
Ergebnis nur lokal: tajik_corpus/corpus/bonsai_seiten.jsonl (je Seite Band, PDF-Seite, Zahl der Zeilen, Funde mit Text,
Prüfart). Nichts davon geht ins Repository.

Eine Seite, deren Antwort an der Längengrenze abbricht, wird einmal mit doppelter Länge gelesen; bricht auch das ab,
steht sie als „abgeschnitten“ im Ergebnis und gilt als nicht zu Ende gelesen. Eine Seite, die sich nicht lesen lässt
(kein Bild, keine Antwort), hält den Lauf nicht auf; sie bleibt offen und ist beim nächsten Start wieder dran."""
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

W = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(W / "src"), str(W / "scripts" / "import")]
import gegenkontrolle as G  # noqa: E402
import verzeichnis_abgleich as A  # noqa: E402
import zweitlesung as Z  # noqa: E402
from wazan import ki  # noqa: E402

AUS = G.KORPUS / "bonsai_seiten.jsonl"
MINDESTLAENGE = 8          # kürzere Lesungen (Seitenzahlen, Reste) zählen nicht als Fund
LAENGE = 1800              # Token je Antwort; bei Abbruch einmal das Doppelte
STEMPEL = re.compile(r"(?i)мутолиаи бештар|сомонаи|https?:|www\.|kitobkhon|китобхон")   # Stempel der Bibliothek
# Fußnote: mit Zeichen am Anfang, oder Nummer, Stichwort, Gedankenstrich. Für sich allein ist „ein bis vier Wörter, dann
# Gedankenstrich“ (Worterklärung) zu schwach, denn auch ein Vers fängt so an („Ватан — модар …“): Das gilt nur, wenn die
# Seite mindestens zwei solche Zeilen hat (Fußnotenblock, Wörterverzeichnis).
FUSSNOTE_ZEICHEN = re.compile(r"^[¹²³⁴⁵⁶⁷⁸⁹*]")
FUSSNOTE_NUMMER = re.compile(r"^\d{1,2}[.)]?\s+[^\s–—-][^–—-]{0,40}\s[–—-]\s")
WORTERKLAERUNG = re.compile(r"^[^\s–—]+(?:\s[^\s–—]+){0,3}\s?[–—]\s")
VERZEICHNIS = re.compile(r"(?:(?:\.\s?){4,}|…{2,}|\.{3}\s*\d)|(?:\s\d{1,3}$)")   # Punktleiste oder Seitenzahl am Ende
# Widmung: eine Zeile ganz in Klammern, ein Wort der Widmung, oder kurz „Ба/Барои“ mit einem Namen und ohne Satzzeichen
# eines Verses am Ende. Ein Vers, der mit „Ба“ anfängt, bleibt ein Fund.
WIDMUNG_KLAMMER = re.compile(r"^\(")                       # auch wenn die Klammer erst in der nächsten Zeile schließt
WIDMUNG_WORT = re.compile(r"(?i)^(?:бахшида|тақдим|эҳдо|(?:ба|барои)\s(?:ёди|хотири|муносибати))\b")
WIDMUNG_BA = re.compile(r"(?i)^(?:ба|барои)\s")
# Ort und Jahr unter einem Gedicht: „Чолпон-Ота. 1993“, „Душанбе. Москва.“, „Сиэтл. (Амрико)“, „Охири тобистони соли 1997.“
# Ein einzelnes großgeschriebenes Wort mit Punkt („Люксембург.“, aber auch der Vers „Саросема.“) bleibt ein Fund.
ORT = r"[А-ЯЁҲҚҒӮҶӢ][^\W\d_]+"
ORTSZEILE = re.compile(rf"^{ORT}(?:\s?[-–]\s?[^\W\d_]+)*\.?(?:\s{ORT}(?:\s?[-–]\s?[^\W\d_]+)*\.?)*"
                       rf"(?:\s?\([^)]*\))?\.?(?:\s?(?:19|20)\d\d\.?)?\*?$")
JAHR = re.compile(r"\b(?:19|20)\d\d\b")
SCHRIFT = G.KORPUS / "bonsai_schrift.json"     # Schrift je Seite (Tesseract), für Seiten, die vor dem 23.12. gelesen sind


def fertig():
    E = {}
    if AUS.exists():
        for z in AUS.read_text(encoding="utf-8").splitlines():
            try:
                x = json.loads(z)
                E[x["band"], x["seite"]] = x
            except (json.JSONDecodeError, KeyError, TypeError):
                continue                          # beim Abbruch halb geschriebene Zeile: die Seite wird neu gelesen
    return E


def sperre():
    """Nur ein Lauf auf einmal, sonst stünde jede Seite doppelt im Ergebnis. Die Sperre endet mit dem Prozess."""
    f = open(G.KORPUS / "bonsai_seiten.lock", "w")  # noqa: SIM115  (bleibt offen, solange der Lauf lebt)
    try:
        import fcntl
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except ImportError:
        pass                                      # kein fcntl (Windows): ohne Sperre weiter
    except OSError:
        sys.exit("Die Seiten werden schon in einem anderen Fenster gelesen.")
    return f


def seitenbild(band, seite, ordner):
    subprocess.run(["pdftoppm", "-f", str(seite), "-l", str(seite), "-r", "150", "-gray", "-png", "-singlefile",
                    G.pdf(band), ordner + "/s"], check=True, capture_output=True)
    return ordner + "/s.png"


def schrift_bestimmen(bild):
    """Schrift einer Seite nach Tesseract (Erkennung der Ausrichtung und Schrift), etwa „Cyrillic“ oder „Arabic“;
    None ohne Tesseract oder ohne Urteil. Gulnoz' „Парвози дунё“ druckt jedes Gedicht auch in persischer Schrift; das
    Modell schreibt solche Seiten in eine erfundene kyrillische Umschrift um, deren Zeilen nirgends im Korpus stehen."""
    try:
        r = subprocess.run(["tesseract", bild, "-", "--psm", "0"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"Script: (\w+)\s+Script confidence: ([\d.]+)", r.stdout + r.stderr)
    return m.group(1) if m and float(m.group(2)) >= 2 else None       # 0,00: durchscheinende Rückseite (Deḥotī S. 224)


def lesen(band, seite):
    """Antwort des Modells für eine Seite; wartet, wenn der Server zwischendurch wegbleibt."""
    from PIL import Image
    with tempfile.TemporaryDirectory() as d:
        pfad = seitenbild(band, seite, d)
        bild = Image.open(pfad)
        bild.load()
        schrift = schrift_bestimmen(pfad)
    laenge, fehlversuche, strafe = LAENGE, 0, False
    while True:
        try:
            r = ki.seite_lesen(bild, laenge=laenge, strafe=strafe)
        except ki.KiNichtErreichbar:
            fehlversuche += 1
            if fehlversuche >= 3:                 # der Server antwortet, aber nicht auf diese Seite: sie bleibt offen
                raise OSError("dreimal keine Antwort in der Wartezeit") from None
            time.sleep(10)
            warten_auf_bonsai()
            continue
        if r.get("abgeschnitten") and laenge == LAENGE and not strafe:
            laenge = 2 * LAENGE
            continue
        if not strafe and haengt(r.get("zeilen")):
            strafe = True                         # das Modell hängt in einer Schleife: einmal mit Strafe neu lesen
            continue
        if strafe:
            r["wiederholung"] = True
        r["schrift"] = schrift
        return r


def haengt(zeilen):
    """Dieselbe Zeile viermal oder öfter auf einer Seite: so schreibt das Modell, wenn es in einer Schleife hängt
    (erste Nacht: zwei Seiten mit 169 und 75 Wiederholungen). Kehrreime stehen selten so oft auf einer Seite."""
    from collections import Counter
    return bool(zeilen) and max(Counter(A.norm(z) for z in zeilen if len(A.norm(z)) >= MINDESTLAENGE).values(), default=0) >= 4


def aufgaben():
    """Alle Seiten der Bände (wie zweitlesung.py), die unerklärten zuerst."""
    with open(G.KORPUS / "corpus.json", encoding="utf-8") as f:
        baende = sorted({p["contributor"].get("source_filename") for p in json.load(f)["poems"]} - {None})
    Q = Z.ganze_baende(baende)
    zweit = Z.ergebnisse()
    zuerst = [k for k in Q if zweit.get(k, {}).get("status") != "geklärt"]
    return [(k, Q[k]) for k in zuerst] + [(k, Q[k]) for k in Q if k not in set(zuerst)]


APP = Path.home() / "Applications" / "Bonsai.app"


def warten_auf_bonsai():
    """Wartet, bis ein Server antwortet. Antwortet drei Minuten lang keiner, öffnet der Lauf die Bonsai-App (macOS),
    danach höchstens einmal je Viertelstunde; eine laufende App öffnet das nicht ein zweites Mal."""
    seit = None
    while not ki.erreichbar():
        if seit is None:
            seit = time.time()
            print(time.strftime("%H:%M"), "Bonsai antwortet nicht; ich warte.", flush=True)
        if APP.exists() and 180 <= (time.time() - seit) % 900 < 240:
            subprocess.run(["open", str(APP)], capture_output=True)
        time.sleep(60)
    if seit is not None:
        print(time.strftime("%H:%M"), "Bonsai antwortet wieder.", flush=True)


def schreibweise(n):
    """Genormte Zeile; ältere Drucke setzen й für ӣ."""
    return n.replace("й", "и")


def lesart(korpus, n):
    """Steht die Zeile mit anderen Wörtern in einem Gedicht des Korpus (andere Ausgabe, Nachdruck)? Kandidaten über die
    Fünf-Zeichen-Folgen, dann Ähnlichkeit der ganzen Zeile mindestens 0,7."""
    from collections import Counter
    from difflib import SequenceMatcher
    q = Z.f5(n)
    c = Counter(g for t in q for g in korpus.inv.get(t, ()))
    for g, _ in c.most_common(20):
        for z in korpus.zeilen[g]:
            if abs(len(z) - len(n)) <= .4 * len(n) and SequenceMatcher(None, n, z, autojunk=False).ratio() >= .7:
                return True
    return False


def pruefen(korpus, band, seite, gedichte, zeilen):
    """(im Korpus, Funde, Lesarten). Lesart: die Zeile steht mit anderen Wörtern in einem Gedicht des Korpus, oder sie
    steht zwischen Zeilen (davor und danach), die das Korpus nur aus einer anderen Ausgabe hat (der Dichter hat das Gedicht für eine
    Ausgabe umgearbeitet; das Korpus führt jedes Gedicht nur einmal)."""
    auf_seite = {korpus.nr[g] for g in gedichte if g in korpus.nr}
    verse = {z for g in auf_seite for z in korpus.zeilen[g]}
    kopf = korpus.kolumnentitel(band)
    im, wo = 0, []                                # je Zeile: "eigen", "fremd" (andere Ausgabe), None (kein Gegenstück)
    for z in zeilen:
        n = A.norm(z)
        if len(n) < MINDESTLAENGE or n in kopf:
            wo.append("-")
            continue
        g = korpus.gedicht(n)
        if g is None and schreibweise(n) != n:
            g = korpus.gedicht(schreibweise(n))
        if Z.aehnlich(n, verse) or Z.aehnlich(schreibweise(n), {schreibweise(v) for v in verse}):
            wo.append("eigen")
        elif g is not None:
            wo.append("eigen" if korpus.K[g]["contributor"].get("source_filename") == band else "fremd")
        else:
            wo.append(None)
        im += wo[-1] in ("eigen", "fremd")
    funde, lesarten = [], []
    for i, z in enumerate(zeilen):
        if wo[i] is not None:
            continue
        zwischen = "fremd" in wo[max(0, i - 2):i] and "fremd" in wo[i + 1:i + 3]    # davor und danach der Nachdruck
        if art(z) == "Vers" and (zwischen or lesart(korpus, A.norm(z))):
            lesarten.append(z)
        else:
            funde.append(z)
    return im, funde, lesarten


def lauf():
    schloss = sperre()
    schon = fertig()
    alle = aufgaben()
    (G.KORPUS / "bonsai_seiten_gesamt.txt").write_text(str(len(alle)))
    offen = [x for x in alle if x[0] not in schon]
    print(time.strftime("%H:%M"), len(offen), "Seiten offen,", len(schon), "fertig", flush=True)
    korpus = Z.Korpus()
    ungelesen = 0
    halb = AUS.exists() and not AUS.read_bytes().endswith(b"\n") and AUS.stat().st_size > 0
    with open(AUS, "a", encoding="utf-8") as f:
        if halb:
            f.write("\n")                         # nach einer halb geschriebenen Zeile in einer neuen beginnen
        for (band, seite), gedichte in offen:
            warten_auf_bonsai()
            t = time.time()
            try:
                r = lesen(band, seite)
            except (OSError, subprocess.SubprocessError, ValueError) as e:
                print(time.strftime("%H:%M"), f"nicht gelesen: {band} S. {seite}: {e}", flush=True)
                ungelesen += 1
                continue
            if r["zeilen"] is None:
                print(time.strftime("%H:%M"), f"keine Antwort: {band} S. {seite}", flush=True)
                ungelesen += 1
                continue
            im, funde, lesarten = pruefen(korpus, band, seite, gedichte, r["zeilen"])
            x = {"band": band, "seite": seite, "gelesen": len(r["zeilen"]), "im_korpus": im, "funde": funde,
                 "lesarten": lesarten, "wiederholung": bool(r.get("wiederholung")),
                 "pruefart": r["pruefart"], "sekunden": round(time.time() - t, 1), "zeit": int(time.time())}
            if r.get("abgeschnitten"):
                x["abgeschnitten"] = True
            if r.get("schrift"):
                x["schrift"] = r["schrift"]
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
            f.flush()
    print(time.strftime("%H:%M"), "fertig" if not ungelesen else
          f"Durchgang beendet, {ungelesen} Seiten nicht gelesen; ein neuer Start versucht sie noch einmal", flush=True)
    schloss.close()


def stand():
    F = fertig()
    kopf, nach = kopfzeilen(F), schriften()
    E = sorted(F.values(), key=lambda x: x["zeit"])
    alle = zahl_aufgaben()
    n = len(E)
    je_std = sum(x["zeit"] > time.time() - 3600 for x in E)
    takt = sorted(b["zeit"] - a["zeit"] for a, b in zip(E[-51:], E[-50:]))      # Abstand zweier Seiten, ohne Pausen
    sek = takt[len(takt) // 2] if takt else 0
    rest = (alle - n) * sek / 3600 if sek and E[-1]["zeit"] > time.time() - 600 else None
    print(f"{time.strftime('%H:%M')} Uhr: Bonsai {n} von {alle} Seiten, letzte Stunde {je_std} Seiten"
          + (f", {sek} Sekunden je Seite, fertig in etwa {rest:.0f} Stunden" if rest else ", seit zehn Minuten keine Seite")
          + f", Seiten mit Funden {sum(bool(funde(x, kopf.get(x['band'], ()), nach)) for x in E)}"
          + f", nicht zu Ende gelesen {sum(bool(x.get('abgeschnitten')) for x in E)}"
          + f", Seiten als Prosa eingestuft {sum(prosaseite(x) for x in E)} (Liste: liste --prosa)"
          + f", Seiten in persischer Schrift {sum(persisch(x, nach) for x in E)} (Liste: liste --persisch)")


def zahl_aufgaben():
    f = G.KORPUS / "bonsai_seiten_gesamt.txt"
    if not f.exists():
        f.write_text(str(len(aufgaben())))
    return int(f.read_text())


def widmung_ba(z):
    w = z.split()
    return bool(WIDMUNG_BA.match(z)) and len(w) <= 5 and z[-1:] not in ",.!?;:…" and any(x[:1].isupper() for x in w[1:])


def ortszeile(z):
    """Ort oder Jahr unter einem Gedicht: höchstens sechs Wörter ohne Komma, mit Jahreszahl, oder Ortsnamen mit
    Bindestrich, Klammer oder zu zweit mit Punkt dazwischen („Душанбе. Москва.“; „Модари Ансор.“ bleibt Vers). Gemessen an der Nacht 22./23.12.2026."""
    w = z.split()
    if len(w) > 6 or "," in z or "!" in z or "?" in z:
        return False
    if JAHR.search(z) and z.rstrip("*").rstrip(".")[-4:].isdigit():
        return True
    if not ORTSZEILE.match(z):
        return False
    return bool(re.search(r"[-–(]", z)) or bool(re.search(rf"{ORT}\.\s+{ORT}", z)) or bool(JAHR.search(z))


def art(z, schon=0, glossen=0):
    """Art eines Fundes ohne Korpus und ohne Modell. Nur „Vers“ ist ein Kandidat für eine fehlende Zeile; die übrigen
    Arten sind Beitext der Seite (Stempel, Fußnote, Verzeichnis, Überschrift, Widmung, Prosa) oder ein Fehler des
    Modells (dieselbe Zeile noch einmal: das Modell hängt in einer Schleife). schon: wie oft die Zeile auf der Seite
    vorher schon stand; glossen: wie viele Funde der Seite wie eine Worterklärung aussehen. Bewertet an 932 Seiten der
    ersten Nacht (22.12.2026), nachgeschärft an einer Stichprobe von 166 aussortierten Zeilen am Seitenbild."""
    roh = z.strip()
    buch = [c for c in roh if c.isalpha()]
    if STEMPEL.search(roh):
        return "Stempel"
    if schon:
        return "Wiederholung"
    if FUSSNOTE_ZEICHEN.match(roh) or FUSSNOTE_NUMMER.match(roh) or (glossen >= 2 and WORTERKLAERUNG.match(roh)):
        return "Fußnote"
    if VERZEICHNIS.search(roh):
        return "Verzeichnis"
    if buch and sum(c.isupper() for c in buch) > .8 * len(buch):
        return "Überschrift"
    if WIDMUNG_KLAMMER.match(roh) or WIDMUNG_WORT.match(roh) or widmung_ba(roh):
        return "Widmung"
    if ortszeile(roh):
        return "Ort und Jahr"
    if len(roh.split()) > 12 or roh.endswith("-"):
        return "Prosa"
    return "Vers"


def trugbild(funde):
    """Funde, die vielen anderen Funden der Seite sehr ähnlich sind, ohne gleich zu sein: So schreibt das Modell, wenn es
    durchscheinende Schrift der Rückseite zu Zeilen ergänzt (Dehoti S. 224: 18 erfundene Abwandlungen von „дӯстони
    миллати аҷнабӣ“). Mindestens fünf solche Zeilen und die Hälfte der Funde; echte Verse mit Kehrreim oder Radif
    stehen meist im Korpus und sind dann keine Funde. In der ersten Nacht trifft das 4 von 1.256 Seiten, alle mit
    erfundenen Zeilen; Bozor Sobir S. 47 (echte Verse mit Radif, 4 ähnliche) bleibt Vers."""
    from difflib import SequenceMatcher
    n = {z: " ".join(z.lower().split()) for z in funde}
    lang = [z for z in dict.fromkeys(funde) if len(n[z]) >= MINDESTLAENGE]
    aehnlich = {a for a in lang for b in lang if n[a] != n[b] and abs(len(n[a]) - len(n[b])) <= .3 * len(n[a])
                and SequenceMatcher(None, n[a], n[b], autojunk=False).ratio() >= .75}
    return aehnlich if len(aehnlich) >= 5 and len(aehnlich) >= .5 * len(lang) else set()


def reimanteil(zeilen):
    """Anteil der Zeilen, die mit einer Nachbarzeile (bis zwei weiter) auf dieselben zwei Buchstaben enden."""
    e = ["".join(c for c in z.lower() if c.isalpha())[-2:] for z in zeilen]
    return sum(any(e[i] == e[j] for j in range(max(0, i - 2), min(len(e), i + 3)) if j != i) for i in range(len(e))) / len(e)


def prosaseite(x):
    """Eine Prosaseite: viele Funde, fast nichts davon im Korpus, lang wie Prosazeilen, ohne Reime und mit
    ungleich langen Zeilen (Absatzenden). Eine ganz fehlende Gedichtseite mit langen Zeilen bleibt Vers: Sie reimt
    oder hat gleich lange Zeilen. Gemessen an Sonnets Lesung von 300 Seiten (22.12.2026): Von 11 Seiten mit langen
    Zeilen waren 4 Prosa (Reimanteil höchstens 0,27, Streuung der Länge mindestens 0,25) und 7 Vers (Reimanteil
    mindestens 0,56, Streuung höchstens 0,15); die Regel trennt alle 11 richtig."""
    f = [z.strip() for z in x["funde"] if z.strip()]
    if len(f) < 8 or x.get("im_korpus", 0) > .2 * max(x.get("gelesen", 0), 1):
        return False
    w = sorted(len(z.split()) for z in f)
    laenge = [len(z) for z in f]
    mittel = sum(laenge) / len(laenge)
    streuung = (sum((n - mittel) ** 2 for n in laenge) / len(laenge)) ** .5 / mittel
    return w[len(w) // 2] >= 8 and reimanteil(f) < .4 and streuung > .2


def kopfnorm(z):
    return " ".join(re.sub(r"[^\w\s]", " ", z.lower()).split())


def kopfzeilen(E):
    """Je Band die Funde, die auf mindestens drei Seiten stehen: Kolumnentitel (Buchtitel, Name des Dichters), die
    korpus.kolumnentitel nicht kennt, weil die zweite Texterkennung sie anders gelesen hat (Gulnoz, „Аз нигоҳ то шеър“:
    31 Seiten). Eine fehlende Verszeile steht nicht auf drei Seiten."""
    from collections import Counter, defaultdict
    c = defaultdict(Counter)
    for x in E.values():
        c[x["band"]].update({kopfnorm(z) for z in x["funde"] if 0 < len(z.split()) <= 6})
    return {b: {z for z, n in k.items() if n >= 3 and z} for b, k in c.items()}


def schriften():
    """Nachgetragene Schrift je Seite (seiten_lesen.py schrift): {(band, seite): Schrift}."""
    if not SCHRIFT.exists():
        return {}
    return {(b, int(s)): v for b, je in json.loads(SCHRIFT.read_text(encoding="utf-8")).items() for s, v in je.items()}


def persisch(x, nachtrag=None):
    """Steht die Seite in persischer Schrift? Nur bei mindestens fünf gelesenen Zeilen: Auf fast leeren Seiten (ein
    Abschnittstitel, Deḥotī S. 166 und 306) rät Tesseract die Schrift."""
    if x.get("gelesen", 0) < 5:
        return False
    if x.get("schrift") or not nachtrag:
        return x.get("schrift") == "Arabic"
    return nachtrag.get((x.get("band"), x.get("seite"))) == "Arabic"


def arten(x, kopf=frozenset(), nachtrag=None):
    """[(Fund, Art)] einer Seite. Eine klein beginnende Zeile nach einer Fußnote setzt die Fußnote fort. kopf: die
    Kolumnentitel des Bandes (kopfzeilen); nachtrag: Schrift der Seiten (schriften). Auf einer Seite in persischer
    Schrift ist jeder Fund „Persische Schrift“: gezählt und gelistet, nie stillschweigend verworfen."""
    if persisch(x, nachtrag):
        return [(z, "Persische Schrift") for z in x["funde"]]
    gesehen, aus = {}, []
    glossen = sum(bool(WORTERKLAERUNG.match(z.strip())) for z in x["funde"])
    trug = trugbild(x["funde"])
    prosa, fussnote = prosaseite(x), False
    for z in x["funde"]:
        a = art(z, gesehen.get(z, 0), glossen)
        if a == "Vers" and kopfnorm(z) in kopf:
            a = "Kopfzeile"
        if a == "Fußnote":
            fussnote = True
        elif a == "Vers" and fussnote and z.strip()[:1].islower():
            a = "Fußnote"
        elif a == "Vers" and prosa:
            a = "Prosa"
        aus.append((z, "Trugbild" if z in trug and a in ("Vers", "Prosa") else a))
        gesehen[z] = gesehen.get(z, 0) + 1
    return aus


def funde(x, kopf=frozenset(), nachtrag=None):
    """Funde, die eine fehlende Verszeile sein können: ohne Stempel, Beitext und Wiederholungen des Modells."""
    return [z for z, a in arten(x, kopf, nachtrag) if a == "Vers"]


def liste():
    alle = "--alle" in sys.argv
    if "--prosa" in sys.argv:                       # Seiten als Prosa eingestuft: zum Durchsehen, nie stillschweigend
        for x in fertig().values():
            if prosaseite(x):
                print(x["band"], x["seite"], "Seite als Prosa eingestuft", len(x["funde"]), sep="\t")
        return
    F = fertig()
    kopf, nach = kopfzeilen(F), schriften()
    if "--persisch" in sys.argv:                    # Seiten in persischer Schrift: gelistet, nie stillschweigend
        for x in F.values():
            if persisch(x, nach):
                print(x["band"], x["seite"], "Seite in persischer Schrift", len(x["funde"]), sep="\t")
        return
    for x in F.values():
        for z, a in arten(x, kopf.get(x["band"], ()), nach):
            if alle or a == "Vers":
                print(x["band"], x["seite"], a, z, sep="\t")
        if x.get("abgeschnitten"):
            print(x["band"], x["seite"], "(nicht zu Ende gelesen)", sep="\t")


def schrift():
    """Trägt die Schrift der schon gelesenen Seiten mit Funden nach (bonsai_schrift.json), eine Seite nach der anderen."""
    nach = json.loads(SCHRIFT.read_text(encoding="utf-8")) if SCHRIFT.exists() else {}
    offen = [x for x in fertig().values() if x["funde"] and not x.get("schrift")
             and str(x["seite"]) not in nach.get(x["band"], {})]
    for x in offen:
        with tempfile.TemporaryDirectory() as d:
            try:
                v = schrift_bestimmen(seitenbild(x["band"], x["seite"], d))
            except (OSError, subprocess.SubprocessError, StopIteration, TypeError):
                v = None
        nach.setdefault(x["band"], {})[str(x["seite"])] = v
        SCHRIFT.write_text(json.dumps(nach, ensure_ascii=False, indent=0), encoding="utf-8")
    print(len(offen), "Seiten bestimmt,", sum(v == "Arabic" for je in nach.values() for v in je.values()),
          "in persischer Schrift")


if __name__ == "__main__":
    {"lauf": lauf, "stand": stand, "liste": liste, "schrift": schrift}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: sys.exit(__doc__))()
