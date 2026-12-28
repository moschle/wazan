"""Gebräuchliche Metren der persischen (und tadschikischen) klassischen Lyrik als Halbversmuster.

Die Muster folgen der üblichen Darstellung (Elwell-Sutton, The Persian Metres, 1976; Thiesen,
A Manual of Classical Persian Prosody, 1982): L = lang, S = kurz; die letzte Silbe ist frei
(anceps). Varianten mit SS statt L am Versanfang (Ramal/Khafif/Mujtathth makhbun) sind eigene
Einträge.
"""

# name, Muster je Halbvers (Fuesse durch Leerzeichen getrennt, nur zur Lesbarkeit)
METREN = [
    ("ramal musamman makhbūn maḥdhūf", "LSLL SSLL SSLL SSL"),
    ("ramal musamman makhbūn maḥdhūf", "SSLL SSLL SSLL SSL"),
    ("ramal musamman maḥdhūf", "LSLL LSLL LSLL LSL"),
    ("ramal musaddas maḥdhūf", "LSLL LSLL LSL"),
    ("ramal musaddas makhbūn maḥdhūf", "LSLL SSLL SSL"),
    ("ramal musaddas makhbūn maḥdhūf", "SSLL SSLL SSL"),
    ("ramal musamman mashkūl", "SSLS LSLL SSLS LSLL"),
    ("hazaj musamman sālim", "SLLL SLLL SLLL SLLL"),
    ("hazaj musaddas maḥdhūf", "SLLL SLLL SLL"),
    ("hazaj musamman akhrab makfūf maḥdhūf", "LLS SLLS SLLS SLL"),
    ("hazaj musamman akhrab", "LLS SLLL LLS SLLL"),
    ("hazaj musaddas akhrab maqbūḍ maḥdhūf", "LLS SLSL SLL"),
    ("hazaj musaddas akhrab makfūf maḥdhūf", "LLS SLLS SLL"),
    ("muḍāriʿ musamman akhrab makfūf maḥdhūf", "LLS LSLS SLLS LSL"),
    ("muḍāriʿ musamman akhrab", "LLS LSLL LLS LSLL"),
    ("mujtathth musamman makhbūn maḥdhūf", "SLSL SSLL SLSL SSL"),
    ("mujtathth musamman makhbūn", "SLSL SSLL SLSL SSLL"),
    ("mutaqārib musamman maḥdhūf", "SLL SLL SLL SL"),
    ("mutaqārib musamman sālim", "SLL SLL SLL SLL"),
    ("khafīf musaddas makhbūn maḥdhūf", "LSLL SLSL SSL"),
    ("khafīf musaddas makhbūn maḥdhūf", "SSLL SLSL SSL"),
    ("rajaz musamman sālim", "LLSL LLSL LLSL LLSL"),
    ("rajaz musamman maṭwī makhbūn", "LSSL SLSL LSSL SLSL"),
    ("munsariḥ musamman maṭwī makshūf", "LSSL LSLS LSSL LSL"),
    ("munsariḥ musamman maṭwī makshūf", "LSSL LSL LSSL LSL"),
    ("sarīʿ musaddas maṭwī makshūf", "LSSL LSSL LSL"),
    ("muqtaḍab musamman maṭwī", "LSLS LSSL LSLS LSSL"),
    ("kāmil musamman sālim", "SSLSL SSLSL SSLSL SSLSL"),
    ("rubāʿī (akhrab)", "LLS SLLS SLLS SL"),
    ("rubāʿī (akhram)", "LLL LLS SLLS SL"),
]

METREN += [
    ("ramal musamman makhbūn aṣlam", "LSLL SSLL SSLL LL"),
    ("ramal musamman makhbūn aṣlam", "SSLL SSLL SSLL LL"),
    ("ramal musaddas makhbūn aṣlam", "SSLL SSLL LL"),
    ("mujtathth musamman makhbūn aṣlam", "SLSL SSLL SLSL LL"),
    ("khafīf musaddas makhbūn aṣlam", "LSLL SLSL LL"),
    ("khafīf musaddas makhbūn aṣlam", "SSLL SLSL LL"),
    ("muḍāriʿ murabbaʿ akhrab", "LLS LSLL"),
    ("hazaj murabbaʿ sālim", "SLLL SLLL"),
    ("ramal murabbaʿ sālim", "LSLL LSLL"),
    ("hazaj musamman maḥdhūf", "SLLL SLLL SLLL SLL"),
    ("hazaj musaddas sālim", "SLLL SLLL SLLL"),
    ("rajaz murabbaʿ sālim", "LLSL LLSL"),
    ("rajaz musaddas sālim", "LLSL LLSL LLSL"),
    ("hazaj musamman ashtar", "LSL SLLL LSL SLLL"),
    ("hazaj murabbaʿ ashtar", "LSL SLLL"),
    ("ramal musamman sālim", "LSLL LSLL LSLL LSLL"),
    ("ramal musaddas sālim", "LSLL LSLL LSLL"),
    ("ramal musamman makhbūn", "LSLL SSLL SSLL SSLL"),
    ("ramal musamman makhbūn", "SSLL SSLL SSLL SSLL"),
    ("rajaz musamman makhbūn", "SLSL SLSL SLSL SLSL"),
    ("rajaz musaddas makhbūn", "SLSL SLSL SLSL"),
    ("rajaz murabbaʿ makhbūn", "SLSL SLSL"),
    ("rajaz musamman maṭwī", "LSSL LSSL LSSL LSSL"),
    ("muḍāriʿ murabbaʿ akhrab maḥdhūf", "LLS LSL"),
    ("hazaj murabbaʿ akhrab", "LLS SLLL"),
    ("ramal murabbaʿ maḥdhūf", "LSLL LSL"),
]


# Erweiterung 05.12.2026 nach dem Abgleich mit P3R (Shahrestani & Haghir Chehreghani 2025,
# 1,34 Mio. Verspaare aus Ganjoor, CC BY 4.0): Das Verzeichnis oben deckte 97,8 % der Verspaare ab.
# Ergaenzt sind die haeufigsten fehlenden Masse, deren Familie eindeutig ist; Fussfolge in Klammern.
METREN += [
    ("munsariḥ musamman maṭwī manḥūr (muftaʿilun fāʿilātu muftaʿilun faʿ)", "LSSL LSLS LSSL L"),
    ("hazaj musaddas akhrab maqbūḍ (mafʿūlu mafāʿilun mafāʿīlun)", "LLS SLSL SLLL"),
    ("muḍāriʿ musaddas akhrab (mafʿūlu fāʿilātu mafāʿīlun)", "LLS LSLS SLLL"),
    ("qarīb musaddas akhrab makfūf (mafʿūlu mafāʿīlu fāʿilātun)", "LLS SLLS LSLL"),
    ("ramal musamman makhbūn (faʿilātun ×3 faʿ)", "SSLL SSLL SSLL L"),
    ("basīṭ musamman makhbūn (mustafʿilun faʿilun ×2)", "LLSL SSL LLSL SSL"),
]


# Erweiterung 18.12.2026 nach der großen Prüfmenge (ParsTranslit + P3R, Entwicklungshälfte): fehlende
# Maße, deren Familie Ganjoor nennt oder die in der Literatur eindeutig sind. Voreingestellt seit dem
# klassischen Silbengewicht (TPA_MASSE_1812=0 schaltet sie ab): Goldmenge 85,7 → 87,0 %, Gedichte
# 94,0 → 94,8 %; Prosa-Pseudogedichte unverändert, Nullmodell 42,8 → 43,5 % (main vorher 44,4 %).
# faʿlun faʿūlun ×2 (mutaqārib athlam, bei Ganjoor mustafʿilun faʿ ×2) ist ein eigenes Grundmaß: unter
# »mutaqārib musamman« erbte es dessen hohes Vorwissen (Šāhnāma) und gewann jede Wahl. Als eigenes Maß
# benennt es in der Korpusstichprobe 14 von 2.000 Gedichten um, die bisher mafʿūlu mafāʿilun faʿūlun
# hießen und Zeile für Zeile LLSLL LLSLL sind (Loiq »Рӯд аст коҳил, хуршед хаста«). TPA_ATHLAM=0: ohne.
if __import__("os").environ.get("TPA_MASSE_1812") != "0":
    METREN += [
        ("hazaj musamman makfūf maḥdhūf (mafāʿīlu ×3 faʿūlun)", "SLLS SLLS SLLS SLL"),
        ("muḍāriʿ musamman akhrab makfūf majbūb (mafʿūlu fāʿilātu mafāʿīlu faʿ)", "LLS LSLS SLLS L"),
        ("madīd musamman sālim (fāʿilātun fāʿilun ×2)", "LSLL LSL LSLL LSL"),
    ]
if __import__("os").environ.get("TPA_ATHLAM") != "0":
    METREN += [("mutaqārib musamman athlam (faʿlun faʿūlun ×2)", "LL SLL LL SLL")]
# Drei weitere Maße aus der Entwicklungshälfte, die Ganjoor nach Füßen nennt (die Fußfolge in Klammern
# ist die Angabe, der Name davor die übliche Zuordnung). TPA_MASSE_KLASSIK=0 schaltet sie ab.
# Goldmenge 90,3 → 91,3 %, Prosa-Pseudogedichte unverändert, Nullmodell 43,9 → 44,0 %; in der
# Korpusstichprobe ändert sich ein Name (Farzona »Завлона ба по пар-пар бизанам«, LLSSL LLSSL).
if __import__("os").environ.get("TPA_MASSE_KLASSIK") != "0":
    METREN += [
        ("mutadārik musamman maqṭūʿ makhbūn (faʿlun faʿilun ×2)", "LL SSL LL SSL"),
        ("munsariḥ musamman maṭwī manḥūr dawrī (muftaʿilun faʿ ×2)", "LSSL L LSSL L"),
        ("mujtathth musamman makhbūn dawrī (faʿilātun mafāʿilun ×2)", "SSLL SLSL SSLL SLSL"),
    ]


# fāʿilātun ×3 faʿ (jaḥf: der letzte Fuß behält nur eine Länge). In der klassischen Dichtung sehr selten
# (sicher eine Qitʿa von Sūzanī Samarqandī; die Musammaṭ Manūčihrīs, die Ganjoor so führt, steht im
# makhbūn), bei den tadschikischen Dichter:innen des 20./21. Jahrhunderts ein übliches Ghaselmaß
# (Surush »Як саҳар хандиданатро дӯст медорам«, Farzona, Gulnazar Keldi, Gulruxsor). Name nach Thackston
# (»ramal … majḥūf« für den Schluss faʿ). Korpus 23.12.2026: 61 Gedichte neu gebunden, 3 davon falsch.
# Preis: 1 % mehr Prosastücke mit einem Zufallsmaß. TPA_MAJHUF=0 schaltet das Muster ab.
if __import__("os").environ.get("TPA_MAJHUF") != "0":
    METREN += [("ramal musamman majḥūf (fāʿilātun ×3 faʿ)", "LSLL LSLL LSLL L")]


# Strophenmaße der neueren Dichtung (čahārpāra), die im klassischen Verzeichnis fehlen. Gefunden am 27.12.2026 an
# Forugh Farrochzāds frühen Bänden in kyrillischem Druck (»Куллиёти ашъор«, Душанбе 2020): 22 von 88 Gedichten aus
# »Асир«, »Девор« und »Исён« bekamen kein Maß, obwohl sie Zeile für Zeile regelmäßig sind (»Рӯзи аввал пеши худ
# гуфтам / Дигараш ҳаргиз нахоҳам дид«, »Донам акнун аз он хонаи дур«). Mit den fünf Mustern sind es 15; von den
# 41 nimāʾīschen und freien Gedichten der späten Bände wird keines gebunden. Preis: Prosastücke mit einem
# Zufallsmaß 66,8 → 67,7 %, Prosa-Pseudogedichte unverändert, Goldmenge 94,3 → 94,2 %.
# Am Korpus (28.611 Gedichte, 27.12.2026) trägt Muster a fast allein: 41 nicht erkannte Gedichte bekommen ihr Maß,
# 40 wechseln von frei zu gebunden; Goldmenge, Halteteil und Prosa bleiben gleich. b und c bringen 4 Gedichte,
# d 3, e keines. Voreingestellt ist darum nur a. TPA_MASSE_STROPHEN=1 schaltet alle ein, eine Buchstabenfolge
# (z. B. "ad") einzelne, 0 alle ab.
_STROPHEN = {"a": ("ramal musaddas majḥūf (fāʿilātun ×2 faʿ)", "LSLL LSLL L"),
             "b": ("ramal musaddas makhbūn majḥūf (faʿilātun ×2 faʿ)", "SSLL SSLL L"),
             "c": ("ramal musaddas makhbūn majḥūf (faʿilātun ×2 faʿ)", "LSLL SSLL L"),
             "d": ("mutadārik musamman aḥadhdh (fāʿilun ×3 faʿ)", "LSL LSL LSL L"),
             "e": ("ramal musamman makfūf majḥūf (fāʿilātu ×3 faʿ)", "LSLS LSLS LSLS L")}
_wahl = __import__("os").environ.get("TPA_MASSE_STROPHEN", "a")
METREN += [v for k, v in _STROPHEN.items() if _wahl == "1" or k in _wahl]


# Rajaz-Reihen mit verkürztem Schlussfuß und zwei weitere Reihen, die im klassischen Verzeichnis fehlen. Gefunden am
# 28.12.2026 an den 669 Korpusgedichten ohne erkanntes Maß: 156 davon passen zu mindestens 80 % ihrer Verse auf
# eine regelmäßige Fußreihe außerhalb des Verzeichnisses, bei freien Gedichten nur 4 von 557. Am häufigsten
# mustafʿilun ×3 faʿlun (49 Gedichte, vor allem Surush, »Шеъри ман – ширин«). Die Benennung der Schlussfüße folgt
# dem Muster der übrigen Einträge und ist von niemandem mit Fachkenntnis geprüft. TPA_MASSE_RAJAZ nimmt eine
# Buchstabenfolge, 1 schaltet alle ein, 0 alle ab.
_RAJAZ = {"f": ("rajaz musamman aḥadhdh (mustafʿilun ×3 faʿlun)", "LLSL LLSL LLSL LL"),
          "g": ("rajaz musamman majḥūf (mustafʿilun ×3 faʿ)", "LLSL LLSL LLSL L"),
          "h": ("rajaz musaddas aḥadhdh (mustafʿilun ×2 faʿlun)", "LLSL LLSL LL"),
          "i": ("rajaz muʿashshar aḥadhdh (mustafʿilun ×4 faʿlun)", "LLSL LLSL LLSL LLSL LL"),
          "j": ("rajaz sechsfüßig aḥadhdh (mustafʿilun ×5 faʿlun)", "LLSL LLSL LLSL LLSL LLSL LL"),
          "k": ("ramal muʿashshar majḥūf (fāʿilātun ×4 faʿ)", "LSLL LSLL LSLL LSLL L"),
          "l": ("mutadārik musaddas sālim (fāʿilun ×3)", "LSL LSL LSL")}
_wahl = __import__("os").environ.get("TPA_MASSE_RAJAZ", "0")
METREN += [v for k, v in _RAJAZ.items() if _wahl == "1" or k in _wahl]
# Als Rückfall (TPA_MASSE_RUECKFALL, Buchstabenfolge oder 1) gelten dieselben Reihen nur für Gedichte, die mit dem
# übrigen Verzeichnis kein Maß bekommen oder frei gerechnet werden. Am Korpus (28.12.2026) nahmen sie, voll
# eingeschaltet, 20 richtig gebundenen Gedichten ihr Maß (muḍāriʿ und hazaj wurden rajaz) und 6 die Bindung.
_wahl = __import__("os").environ.get("TPA_MASSE_RUECKFALL", "0")
_RUECKFALL = [v for k, v in _RAJAZ.items() if (_wahl == "1" or k in _wahl) and v not in METREN]


# Die häufigsten Maße der offenen Ganjoor-Ausgabe (2,2 Mio. Halbverse), die im Verzeichnis noch fehlten,
# ausgezählt am 27.12.2026: mafāʿilun faʿ ×4 (586 Halbverse, vor allem Bēdil), dessen Hälfte (208) und
# mafʿūlu fāʿilun ×2 (240). Bei Farzona sind sie belegt (»Шаб, эй шаб, эй шаб, шаби лаболаб«, »Эй дӯст, аз
# ҷаҳон бо худ чӣ мебарӣ«); wazan gab diesen Ghaselen bisher ein falsches Maß. TPA_MASSE_2712=0: ohne.
if __import__("os").environ.get("TPA_MASSE_2712") != "0":
    METREN += [
        ("mutaqārib musamman maqbūḍ athlam (faʿūlu faʿlun ×2)", "SLS LL SLS LL"),
        ("mutaqārib muḍāʿaf maqbūḍ athlam (faʿūlu faʿlun ×4)", "SLS LL SLS LL SLS LL SLS LL"),
        ("muḍāriʿ musamman akhrab maḥdhūf (mafʿūlu fāʿilun ×2)", "LLS LSL LLS LSL"),
    ]


def _rubai():
    """Die 24 Rubai-Varianten als Schema: LL SS LL SS LL SS L; jedes SS darf zu L werden,
    das mittlere LSS (mafaʿilu) darf als SLS (mafaʿilun) stehen."""
    return sorted({"LL" + a + m + "LL" + c + "L"
                   for a in ("SS", "L") for m in ("LLSS", "LLL", "LSLS") for c in ("SS", "L")})


METREN = [m for m in METREN if not m[0].startswith("rubāʿī")] + \
    [("rubāʿī", r) for r in _rubai()]
MUSTER = [(n, m.replace(" ", "")) for n, m in METREN]
RUECKFALL = [(n, m.replace(" ", "")) for n, m in _RUECKFALL]


class mit_rueckfall:
    """Für die Dauer des Blocks gehören die Rückfallreihen zum Verzeichnis."""

    def __enter__(self):
        MUSTER.extend(RUECKFALL)

    def __exit__(self, *a):
        if RUECKFALL:
            del MUSTER[-len(RUECKFALL):]
import os as _os
BAYT = _os.environ.get("TPA_OHNE_BAYT") != "1"


A_LANG = float(_os.environ.get("TPA_A_LANG", "0.5"))


def _treffer(s, soll, letzte=False):
    """Score of symbol s on a metre position soll ('L'/'S'): 1 for a hit, 0.9 for an open i/u ('u'),
    for 'a' (mostly short, may be long: word-final -а) 1 on a short and A_LANG on a long position."""
    if letzte or s == "X" or s == soll:
        return 1.0
    if s == "u":
        return 0.9
    if s == "a":
        return 1.0 if soll == "S" else A_LANG
    return 0.0


ZAESUR = _os.environ.get("TPA_OHNE_ZAESUR") != "1"


def zaesur(m):
    """Position of the caesura in a doubled (dawrī) metre, else 0: two equal halves of six positions or
    more that are not themselves a repeated foot (mafʿūlu fāʿilātun ×2, not mafāʿīlun ×4). Each half ends
    like a line, so an overlong syllable there keeps its extra short outside the metre
    (… асбоб | хам рехт …). TPA_OHNE_ZAESUR=1 switches it off."""
    k = len(m)
    if not ZAESUR or k < 12 or k % 2 or m[:k // 2] != m[k // 2:]:
        return 0
    h = m[:k // 2]
    if any(len(h) % d == 0 and h == h[:d] * (len(h) // d) for d in range(1, len(h))):
        return 0
    return k // 2


def _passung(silben, m):
    """Beste Summe der Positionstreffer; 'o' = optionale Kurzsilbe (fehlt oder S)."""
    from functools import lru_cache
    n, k = len(silben), len(m)
    z = zaesur(m)

    @lru_cache(maxsize=None)
    def f(i, j):
        if j == k:
            return 0.0 if all(x == "o" for x in silben[i:]) else None
        if i == n:
            return None
        s = silben[i]
        best = None
        if s == "o" or (z and j == z and s == "S" and i and silben[i - 1] == "L"):
            r = f(i + 1, j)
            best = r
            s = "S"
        sc = _treffer(s, m[j], j == k - 1)
        r = f(i + 1, j + 1)
        if r is not None and (best is None or r + sc > best):
            best = r + sc
        return best
    return f(0, 0)


def aufloesen(silben, m, mit_soll=False):
    """Reading of a line under the metre pattern m (as in Tiryaki 2026: the scansion is the best path
    under the chosen metre): per input symbol 'L', 'S' or 'X', or '' for an optional short syllable
    that the metre leaves out. 'u' (i/u open) takes the value the metre asks for. None if no fit."""
    from functools import lru_cache
    silben, n, k = tuple(silben), len(silben), len(m)
    z = zaesur(m)

    @lru_cache(maxsize=None)
    def f(i, j):
        if j == k:
            return (0.0, ()) if all(x == "o" for x in silben[i:]) else None
        if i == n:
            return None
        s, best = silben[i], None
        if s == "o" or (z and j == z and s == "S" and i and silben[i - 1] == "L"):
            r = f(i + 1, j)
            if r is not None:
                best = (r[0], (("", ""),) + r[1])
            s = "S"
        sc = _treffer(s, m[j], j == k - 1)
        r = f(i + 1, j + 1)
        if r is not None and (best is None or r[0] + sc > best[0]):
            wert = "X" if j == k - 1 else (m[j] if s in ("u", "a", "X") else s)
            best = (r[0] + sc, ((wert, m[j]),) + r[1])
        return best
    r = f(0, 0)
    if not r:
        return None
    return list(r[1]) if mit_soll else [w for w, _ in r[1]]


def muster_von(name, silben):
    """The pattern of metre `name` that fits the symbols best (a name can have several patterns)."""
    beste, wert = None, -1.0
    for nm, m in MUSTER:
        if nm == name:
            r = _passung(tuple(silben), m)
            if r is not None and r / len(m) > wert:
                beste, wert = m, r / len(m)
    return beste


def bestes_metrum(silben):
    """silben: Folge aus 'L', 'S', 'u' (offene Silbe mit i/u: kurz oder lang), 'X' (frei),
    'o' (moegliche Ueberlaenge nach geschlossenem i/u: Kurzsilbe optional).

    Rueckgabe (name, genauigkeit) des besten Musters oder (None, 0.0).
    """
    silben = tuple(silben)
    fest = sum(1 for x in silben if x != "o")
    opt = len(silben) - fest
    best, acc = None, 0.0
    for name, m in MUSTER:
        if not fest - (1 if zaesur(m) else 0) <= len(m) <= fest + opt:
            continue
        r = _passung(silben, m)
        if r is None:
            continue
        a = r / len(m)
        if a > acc:
            best, acc = name, a
    if BAYT and acc < 0.85 and len(silben) >= 16:
        # ganzer Bayt in einer Zeile (zwei Halbverse im selben Mass)
        for name, m in MUSTER:
            a = _bayt(silben, m)
            if a is not None and a > acc:
                best, acc = name, a
    return best, acc



def _bayt(silben, m):
    """Zeile als ganzer Bayt: zwei Halbverse im selben Muster m. Beste Teilung oder None."""
    n = len(silben)
    if n < 2 * len(m) - 2:
        return None
    best = None
    for i in range(len(m) - 1, min(n - len(m) + 2, len(m) + 4)):
        r1, r2 = _passung(silben[:i], m), _passung(silben[i:], m)
        if r1 is not None and r2 is not None:
            a = (r1 + r2) / (2 * len(m))
            best = a if best is None else max(best, a)
    return best


def alle_metren(silben, schwelle=0.85):
    """Alle Muster mit Genauigkeit >= schwelle als [(name, genauigkeit)], absteigend."""
    silben = tuple(silben)
    fest = sum(1 for x in silben if x != "o")
    opt = len(silben) - fest
    out = {}
    for name, m in MUSTER:
        if not fest - (1 if zaesur(m) else 0) <= len(m) <= fest + opt:
            continue
        r = _passung(silben, m)
        if r is not None and r / len(m) >= schwelle:
            out[name] = max(out.get(name, 0.0), r / len(m))
    if BAYT and not out and len(silben) >= 16:
        for name, m in MUSTER:
            a = _bayt(silben, m)
            if a is not None and a >= schwelle:
                out[name] = max(out.get(name, 0.0), a)
    return sorted(out.items(), key=lambda x: -x[1])


def grundmass(name):
    """Grundmass = Familie + Fusszahl ('ramal musaddas'); Varianten des ersten und letzten Fusses
    (makhbun/salim, mahdhuf/aslam) sowie Rubai zaehlen zusammen. Akhrab-Formen des Hazaj bleiben
    eigenes Mass, ebenso Ashtar."""
    w = str(name).split()
    if not w:
        return ""
    if w[0].startswith("rub"):
        return "rubāʿī"
    basis = " ".join(w[:2])
    for k in ("akhrab", "ashtar", "mashkūl", "athlam"):
        if k in w:
            basis += " " + k
    return basis


# Nimāʾī verse keeps a foot and frees the number of feet per line (Nīmā Yūšīj; Akhavan-Sales). A printed
# line fits a foot if it is n repetitions of it (n >= 1) with a shortened last foot, the first foot
# may take its usual variant (faʿilātun for fāʿilātun, mafʿūlu for mafāʿīlun is not allowed here).
FUESSE = {
    "fāʿilātun": ("LSLL", ("SSLL",)),
    "mafāʿīlun": ("SLLL", ()),
    "mustafʿilun": ("LLSL", ("SLSL",)),
    "mufāʿilun": ("SLSL", ()),
    "faʿūlun": ("SLL", ()),
    "fāʿilun": ("LSL", ("SSL",)),
    "mutafāʿilun": ("SSLSL", ()),
}


def fuss_der_zeile(silben, schwelle=0.85):
    """Best foot for one line as (name, accuracy, number of feet) or None. Lines under 4 positions: None."""
    silben = tuple(silben)
    fest = sum(1 for x in silben if x != "o")
    opt = len(silben) - fest
    if fest < 4:
        return None
    best = None
    for name, (fuss, varianten) in FUESSE.items():
        for anfang in (fuss, *varianten):
            for k in range(1, 9):
                for rest in range(len(fuss)):
                    m = anfang + fuss * (k - 1) + fuss[:rest]
                    if not fest - (1 if zaesur(m) else 0) <= len(m) <= fest + opt:
                        continue
                    r = _passung(silben, m)
                    if r is not None and (best is None or r / len(m) > best[1]):
                        best = (name, r / len(m), k + (rest > 0) * 0.5)
    return best if best and best[1] >= schwelle else None


def fussbasis(zeilen):
    """Foot shared by most lines of a poem and the share of lines (of 4 positions and more) that fit it.
    (None, 0.0) without such a foot. Describes a possible Nimāʾī basis; it does not decide the status."""
    from collections import Counter
    treffer, n = Counter(), 0
    for z in zeilen:
        if sum(1 for x in z if x != "o") < 4:
            continue
        n += 1
        f = fuss_der_zeile(z)
        if f:
            treffer[f[0]] += 1
    if not treffer:
        return None, 0.0
    name, k = treffer.most_common(1)[0]
    return name, round(k / n, 3)
