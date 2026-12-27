"""Reading every page with the local model: findings, cut-off answers, pages that fail, resuming."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

W = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(W / "scripts" / "ki"), str(W / "scripts" / "import")]
pytest.importorskip("PIL")
import seiten_lesen as L  # noqa: E402

VERSE = ["Баҳор омад ба боғу гул шукуфт имрӯз", "Насими субҳ бӯи ёр меорад ба мо",
         "Дили ман аз ғами даврон раҳо гардад", "Ҳама олам пур аз нуру сафо бошад"]
FREMD = "Шаби торик гузашту офтоб омад"


@pytest.fixture
def lauf(tmp_path, monkeypatch):
    korpus = tmp_path / "corpus"
    korpus.mkdir()
    (korpus / "corpus.json").write_text(json.dumps({"poems": [
        {"id": "P1", "title": "", "text": "\n".join(VERSE), "contributor": {"source_filename": "band", "page": 1}}]}),
        encoding="utf-8")
    monkeypatch.setattr(L.G, "KORPUS", korpus)
    monkeypatch.setattr(L, "AUS", korpus / "bonsai_seiten.jsonl")
    monkeypatch.setattr(L, "aufgaben", lambda: [(("band", s), {"P1"}) for s in (1, 2, 3, 4)])
    monkeypatch.setattr(L.Z.Korpus, "kolumnentitel", lambda self, band: set())
    monkeypatch.setattr(L.ki, "erreichbar", lambda url=None: "probe")

    def bild(band, seite, ordner):
        if seite == 3:
            raise subprocess.CalledProcessError(1, "pdftoppm")
        from PIL import Image
        Image.new("L", (10, 10)).save(ordner + "/s.png")
        return ordner + "/s.png"

    monkeypatch.setattr(L, "seitenbild", bild)
    gefragt = []

    def lesen(bild, url=None, kante=1400, laenge=1800, strafe=False):
        gefragt.append(laenge)
        n = sum(1 for x in gefragt if x == 1800)
        zeilen = {1: VERSE, 2: [*VERSE, FREMD], 3: VERSE}.get(n, VERSE[:2])
        return {"zeilen": zeilen, "pruefart": "probe", "tokens": 1, "abgeschnitten": n == 3}

    monkeypatch.setattr(L.ki, "seite_lesen", lesen)
    return korpus, gefragt


def test_funde_abbruch_und_fortsetzen(lauf):
    korpus, gefragt = lauf
    L.lauf()
    E = L.fertig()
    assert sorted(E) == [("band", 1), ("band", 2), ("band", 4)]          # page 3 has no image and stays open
    assert E["band", 1]["funde"] == [] and E["band", 2]["funde"] == [FREMD]
    assert E["band", 4]["abgeschnitten"] and gefragt == [1800, 1800, 1800, 3600]
    with open(korpus / "bonsai_seiten.jsonl", "a", encoding="utf-8") as f:
        f.write('{"band": "band", "sei')                                   # a line cut off by closing the window
    assert len(L.fertig()) == 3
    L.lauf()
    assert len(gefragt) == 4                                                 # nothing is read twice
    L.AUS.write_text(L.AUS.read_text(encoding="utf-8").split("\n", 1)[1], encoding="utf-8")
    L.lauf()                                                                 # page 1 is read again, on a line of its own
    assert len(gefragt) == 5 and len(L.fertig()) == 3


def test_seite_ohne_antwort_bleibt_offen(lauf, monkeypatch):
    korpus, gefragt = lauf
    monkeypatch.setattr(L.time, "sleep", lambda s: None)

    def stumm(bild, url=None, kante=1400, laenge=1800, strafe=False):
        gefragt.append(laenge)
        raise L.ki.KiNichtErreichbar("Zeit abgelaufen")

    monkeypatch.setattr(L.ki, "seite_lesen", stumm)
    L.lauf()                                                                 # ends instead of asking one page for ever
    assert L.fertig() == {} and len(gefragt) == 9                            # three pages with an image, three tries each


@pytest.mark.usefixtures("lauf")
def test_schleife_wird_mit_strafe_neu_gelesen(monkeypatch):
    strafen = []

    def lesen(bild, url=None, kante=1400, laenge=1800, strafe=False):
        strafen.append(strafe)
        zeilen = VERSE if strafe else [*VERSE, *[FREMD] * 6]                  # without penalty the model runs in a loop
        return {"zeilen": zeilen, "pruefart": "probe", "tokens": 1, "abgeschnitten": False}

    monkeypatch.setattr(L.ki, "seite_lesen", lesen)
    monkeypatch.setattr(L, "aufgaben", lambda: [(("band", 1), {"P1"})])
    L.lauf()
    x = L.fertig()["band", 1]
    assert strafen == [False, True] and x["funde"] == [] and x["wiederholung"]


def test_arten_der_funde():
    assert L.art("барои мутолиаи бештар ба сомонаи https://kitobkhon.net") == "Stempel"
    assert L.art(FREMD, schon=1) == "Wiederholung"
    assert L.art("². Дурҷ – сандукча, ҷойи зеварҳои занона.") == "Fußnote"
    assert L.art("Ғориб – ғурубкунанда, дуршаванда.", glossen=2) == "Fußnote"      # Fußnotenblock, Wörterverzeichnis
    assert L.art("Ватан — модар, ватан — ҷон аст,") == "Vers"                         # allein auf der Seite: ein Vers
    assert L.art("ЗАБОНИ ТОҶИКӢ") == "Überschrift"
    assert L.art("(Ба Боқӣ Раҳимзода)") == "Widmung" and L.art("Ба Боқӣ Раҳимзода") == "Widmung"
    assert L.art("Ба чӯби хушк гуфтам рози ту,") == "Vers" and L.art("Ба арши ҷовидон барад.") == "Vers"
    assert L.art("Ба муносибати биступанҷсолагии") == "Widmung" and L.art("(Ба сохтмони каналҳои нави") == "Widmung"
    assert L.art("Баъди ман акнун кӣ бошад чорагар?!...”") == "Vers"
    assert L.art("Баҳор омад ...................... 23") == "Verzeichnis"
    assert L.art("Агар бихоҳем барои шиносонидани Шайх Шаҳобиддин чизе бинависем, маснавӣ ҳафтод ман қоғаз шавад") == "Prosa"
    assert L.art(FREMD) == "Vers" and L.art("Иззатталабӣ гувоҳи баднафсист.") == "Vers"
    x = {"funde": [FREMD, FREMD, "ЗАБОНИ ТОҶИКӢ"]}
    assert L.funde(x) == [FREMD]


def test_zeile_einer_anderen_ausgabe_ist_lesart(tmp_path, monkeypatch):
    anders = ["Кош, умрам кунад вафову мадад,", "Ки кашам бори дигар оғӯшат.",
              "Бишнавӣ, набзи дашту ҳомунро,", "Ки фалаксайру ишқоҳанг аст.", "Медиҳем авҷи ишқ гардунро,"]
    korpus = tmp_path / "corpus"
    korpus.mkdir()
    (korpus / "corpus.json").write_text(json.dumps({"poems": [
        {"id": "P1", "title": "", "text": "\n".join(VERSE), "contributor": {"source_filename": "band", "page": 1}},
        {"id": "P2", "title": "", "text": "\n".join(anders), "contributor": {"source_filename": "nachdruck", "page": 9}}]}),
        encoding="utf-8")
    monkeypatch.setattr(L.G, "KORPUS", korpus)
    monkeypatch.setattr(L.Z.Korpus, "kolumnentitel", lambda self, band: set())
    K = L.Z.Korpus()
    seite = [anders[2], "Ки фаро рафта ишқоҳанг аст.", anders[4], FREMD, "Чашмаҳои куҳистон зи ман шаванд оғоз,"]
    im, funde, lesarten = L.pruefen(K, "band", 1, {"P1"}, seite)
    assert lesarten == ["Ки фаро рафта ишқоҳанг аст."]                    # between lines the corpus has from a reprint
    assert funde == [FREMD, "Чашмаҳои куҳистон зи ман шаванд оғоз,"] and im == 2


def test_zeile_aus_der_fassung_eines_belegs_ist_kein_fund(tmp_path, monkeypatch):
    """Nacht 26./27.12.2026: Die meisten Vers-Funde standen im Wortlaut einer anderen Ausgabe, den das Korpus beim
    Beleg führt (attestations[].text), nicht im Gedichttext selbst."""
    schluss = ["Сабза аз нав дамиду лола шукуфт,", "Боз дар дашт бӯи гул пайдост."]
    korpus = tmp_path / "corpus"
    korpus.mkdir()
    (korpus / "corpus.json").write_text(json.dumps({"poems": [
        {"id": "P1", "title": "", "text": "\n".join(VERSE), "contributor": {"source_filename": "alt", "page": 3},
         "attestations": [{"work_id": "W_neu", "page": 1, "text": "\n".join(VERSE + schluss)}]}]}), encoding="utf-8")
    monkeypatch.setattr(L.G, "KORPUS", korpus)
    monkeypatch.setattr(L.Z.Korpus, "kolumnentitel", lambda self, band: set())
    K = L.Z.Korpus()
    im, funde, lesarten = L.pruefen(K, "neu", 1, set(), [*VERSE[2:], *schluss, FREMD])
    assert funde == [FREMD] and im == 4


def test_trugbild_viele_aehnliche_erfundene_zeilen():
    """Durchscheinende Rückseite: das Modell schreibt viele Abwandlungen einer Zeile (Dehoti S. 224)."""
    kern = "дӯстони миллати аҷнабӣ"
    erfunden = [f"{w}, {kern}." for w in ("Миллати мо", "Роҳи мо", "Пешниҳоди мо", "Дӯстони мо", "Аммо", "Насрибон")]
    x = {"funde": erfunden + ["Ба чӯби хушк гуфтам рози ту,"]}
    assert [a for _, a in L.arten(x)] == ["Trugbild"] * 6 + ["Vers"]
    radif = ["Аз раг-раги ҷӯй ҷаста мерафт,", "Чун шиша ҳубоб баста мерафт,", "Лабташнагиат шикаста мерафт.",
             "Яъне, дили хушкат об мехӯрд,", "Яъне, гили хушкат об мехӯрд."]
    assert L.funde({"funde": radif}) == radif                                     # echte Verse mit Radif bleiben Vers


def test_prosaseite_und_fortgesetzte_fussnote():
    """Abgleich mit Sonnet (22.12.2026): Prosa und Fußnotenreste waren die häufigsten falschen Funde."""
    prosa = ["Ин шарҳе буд, ки дар бораи ҳаёти шоир навишта шуд", "Вале иддае аз адибон ва суханварон низ ба он диққат доданд",
             "Муаррифии онон ба василаи ҷавонони донишвар анҷом ёфт", "Зиндагонии онҳоро ба мо нишон медиҳад ва ҳамин тавр",
             "Китоби аввалини ӯ дар соли ҳазору нӯҳсаду бист чоп шуд", "Мунаққидон гуфтаанд, ки забони ашъораш содаву равон аст",
             "Баъд аз ҷанг вай ба Душанбе омада, дар рӯзнома кор кард", "Дар ин мақола танҳо чанд нуктаи муҳимро ёдовар мешавем",
             "Хонандагон метавонанд маълумоти бештарро аз манбаъҳо гиранд",
             "аст.", "мебошад.", "навишта буд."]                                         # Absatzenden
    assert L.funde({"funde": prosa, "gelesen": 30, "im_korpus": 0}) == []
    assert L.funde({"funde": prosa, "gelesen": 30, "im_korpus": 20}) == prosa       # Seite steht sonst im Korpus
    verse = ["Истода ту дар муқобили тӯфон", "Як деҳаи муштипар дар оғӯшат.", "Эй Пири муроди банда, Лозуркӯҳ,",
             "Ҳошо, ки даме кунам фаромӯшат.", "Селоб ба рӯи синаат канда", "Аз қарн ба қарн дарраҳои жарф.",
             "Гаҳ ҷомаи сабзи хусравон дорӣ,", "Гаҳ хирқаи сӯфи сӯфиён аз барф."]                # kurze Zeilen bleiben Vers
    assert L.funde({"funde": verse, "gelesen": 10, "im_korpus": 0}) == verse
    # eine ganz fehlende Gedichtseite mit langen gereimten Zeilen (Bayt auf einer Zeile) bleibt Vers
    beyt = ["Ватан аз ранҷбару коргарон обод аст, на зи ашхоси тавонгар",
            "Ғаллаву ҷинс чу аз зореъу коргар аст, ба чӣ ҳақ анбор",
            "Он касоне, ки зи ранҷи дигарон нон бихуранд, мардумхор",
            "Бар сари роҳ нишастему ба ҳар сӯ дидем, гулзор",
            "Дили мо аз ғами дунё нашавад озурда, ёри ғамхор",
            "Шаб гузашту саҳар омад ба тамошои ҷаҳон, аз гулзор",
            "Ҳар кӣ дар роҳи ватан ҷони азизашро дод, бисёр",
            "Хуш бувад суҳбати ёрон ба канори дарё, ҳамвор"]
    assert L.funde({"funde": beyt, "gelesen": 8, "im_korpus": 0}) == beyt
    x = {"funde": ["* Обе, ки бо он дегу косаро мешӯянд,", "дар деҳот истифода мешуд.", "Пас биомад хунчакон бар пойи ӯ,"]}
    assert [a for _, a in L.arten(x)] == ["Fußnote", "Fußnote", "Vers"]


def test_ort_und_jahr_unter_dem_gedicht():
    """Nacht 22./23.12.2026: Orts- und Datumszeilen unter Safievas Gedichten waren falsche Funde; einzelne Wörter mit
    Punkt bleiben Vers, denn so endet auch ein Vers („Саросема.“), und ein Name mit Punkt ebenso („Модари Ансор.“)."""
    ort = ["Чолпон-Ота. 1993", "Чолпон- Ота.", "Чолпон – Ота", "Душанбе. Москва.", "Сиэтл. (Амрико)",
           "Бразавил. (Конго)", "Люксембург. 1995", "Охири тобистони соли 1997.", "Москва. Пуштаҳои Крилатск.*"]
    assert {a for _, a in L.arten({"funde": ort})} == {"Ort und Jahr"}
    vers = ["Люксембург.", "Саросема.", "Якбора", "Содиқона!", "Модари Ансор.", "Чак-чак чакад об", "Сазои ман,",
            "Тирамоҳи соли 1990 яздони меҳрбон оқибат"]
    assert L.funde({"funde": vers}) == vers


def test_kolumnentitel_auf_drei_seiten():
    """Ein Fund, der auf mindestens drei Seiten eines Bandes steht, ist ein Kolumnentitel (Gulnoz, „Аз нигоҳ то шеър“)."""
    E = {("b", s): {"band": "b", "seite": s, "funde": ["'Аз нигоҳ то шеър'" if s % 2 else "Аз нигоҳ то шеър"]
                    + (["Дар сари турбати Ҳофиз чу дилам дил мезад,"] if s == 1 else [])} for s in (1, 2, 3)}
    kopf = L.kopfzeilen(E)
    assert L.funde(E["b", 1], kopf["b"]) == ["Дар сари турбати Ҳофиз чу дилам дил мезад,"]
    assert L.funde(E["b", 2]) == ["Аз нигоҳ то шеър"]                              # ohne Kenntnis des Bandes: Vers


def test_seite_in_persischer_schrift_wird_gezaehlt_nicht_verworfen(monkeypatch, tmp_path):
    """Gulnoz, „Парвози дунё“: das Modell schreibt persische Seiten in erfundene Umschrift um. Jeder Fund einer solchen
    Seite bekommt die Art „Persische Schrift“; die Schrift steht beim Lesen in der Seite oder kommt nachgetragen."""
    x = {"band": "b", "seite": 5, "gelesen": 20, "funde": ["ҳнз мшмшм ан ра,", "бе еққ сраб афтиад."]}
    assert L.funde(x) == x["funde"]
    assert {a for _, a in L.arten(x | {"schrift": "Arabic"})} == {"Persische Schrift"}
    assert L.funde(x, nachtrag={("b", 5): "Arabic"}) == []
    assert L.funde(x | {"schrift": "Cyrillic"}, nachtrag={("b", 5): "Arabic"}) == x["funde"]     # beim Lesen bestimmt
    assert L.funde(x | {"schrift": "Arabic", "gelesen": 2}) == x["funde"]          # fast leere Seite: Schrift geraten
    monkeypatch.setattr(L.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(
        a, 0, "Script: Arabic\nScript confidence: 6.67\n", ""))
    assert L.schrift_bestimmen("s.png") == "Arabic"
    monkeypatch.setattr(L.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(
        a, 0, "Script: Arabic\nScript confidence: 0.00\n", ""))
    assert L.schrift_bestimmen("s.png") is None                                        # ohne Zuversicht kein Urteil
    monkeypatch.setattr(L.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError()))
    assert L.schrift_bestimmen("s.png") is None                                        # ohne Tesseract: keine Wirkung
