"""Research access: key, application, encrypted store, fetch on request, own scans, reports."""
import datetime as dt
import json
import os
from pathlib import Path

import pytest

pytest.importorskip("pyrage")

from wazan import forschungszugang as fz  # noqa: E402
from wazan import zugangsverwaltung as zv  # noqa: E402

HEUTE = dt.date(2026, 12, 19)


@pytest.fixture
def umgebung(tmp_path, monkeypatch):
    """Own folders, no keychain (secrets in files, see conftest.py), and a 'server' that is a local folder."""
    monkeypatch.setenv("WAZAN_ZUGANG_BELEGE", str(tmp_path / "belege"))
    server = tmp_path / "server"
    server.mkdir()

    def holen(url, zeit=30):
        f = server / url.removeprefix("https://test/").replace("%20", " ")
        return f.read_bytes() if f.exists() else None

    monkeypatch.setattr(fz, "_holen", holen)
    monkeypatch.setenv("WAZAN_FORSCHUNG_SERVER", "https://test/")
    monkeypatch.setenv("WAZAN_FORSCHUNG_HOSTS", "test")
    return tmp_path, server


def als(monkeypatch, tmp_path, wer):
    """Switch to the installation (secrets folder) of one person."""
    monkeypatch.setenv("WAZAN_FORSCHUNG", str(tmp_path / wer))


def felder(**k):
    f = {"name": "Ahrory", "institution": "Univ. Chudschand", "stellung": "Mitarbeiter", "email": "a@uni.tj",
         "nachweis": "https://uni.tj/staff", "vorhaben": "Skansion", "bezug": "Lesungen prüfen",
         "bis": "2027-12-31", "land": "TJ", "nicht_kommerziell": True, "vereinbarung": True,
         "unterschrift": "ahrory "}
    f.update(k)
    return f


def korpus(tmp_path):
    k = {"authors": {"A_alt": {"name": "Alt", "death_year": 1950}, "A_neu": {"name": "Neu", "death_year": None}},
         "works": {"W_alt": {"title": "Alt", "author_id": "A_alt"}, "W_neu": {"title": "Neu", "author_id": "A_neu"}},
         "poems": [
             {"id": "P0001", "title": "Eins", "text": "a\nb", "author_id": "A_alt", "work_id": "W_alt",
              "attestations": [{"work_id": "W_alt", "seiten": {"pdf_von": 3, "pdf_bis": 4}}]},
             {"id": "P0002", "title": "Zwei", "text": "c\nd", "author_id": "A_neu", "work_id": "W_neu",
              "attestations": [{"work_id": "W_neu"}], "contributor": {"page": 7}},
             {"id": "P0003", "title": "Drei", "text": "e", "author_id": "A_neu", "work_id": "W_neu",
              "attestations": [{"work_id": "W_neu"}], "contributor": {"page": 9}}]}
    f = tmp_path / "korpus.json"
    f.write_text(json.dumps(k, ensure_ascii=False), encoding="utf-8")
    scans = tmp_path / "scans"
    for w, n in (("W_alt", 3), ("W_alt", 4), ("W_neu", 7), ("W_neu", 9), ("W_neu", 10)):
        (scans / w).mkdir(parents=True, exist_ok=True)
        (scans / w / f"{n:04d}.jpg").write_bytes(f"{w}-{n}".encode())
    return f, scans


def antrag_von(monkeypatch, tmp_path, wer, **k):
    als(monkeypatch, tmp_path, wer)
    a = fz.antrag(felder(name=wer, unterschrift=wer, **k), heute=HEUTE)
    d = tmp_path / f"{wer}.json"
    d.write_text(json.dumps(a), encoding="utf-8")
    u = tmp_path / f"{wer}.pdf"
    u.write_bytes(fz.antrag_pdf(a))
    return a, d, u


def test_kennung_bleibt_und_ist_geheim(umgebung, monkeypatch):
    tmp, _ = umgebung
    als(monkeypatch, tmp, "a")
    assert fz.kennung(anlegen=False) is None
    k = fz.kennung()
    assert k.startswith("age1") and fz.kennung() == k
    geheim = tmp / "a" / ".kennung"
    assert geheim.exists()
    if os.name != "nt":  # Windows has no POSIX modes; the file lies in the user's own profile there
        assert oct(geheim.stat().st_mode & 0o777) == "0o600"
    als(monkeypatch, tmp, "b")
    assert fz.kennung() != k  # another installation, another key


def test_antrag_prueft_und_pdf(umgebung, monkeypatch):
    tmp, _ = umgebung
    als(monkeypatch, tmp, "a")
    with pytest.raises(ValueError, match="vereinbarung"):
        fz.antrag(felder(vereinbarung=False), heute=HEUTE)
    with pytest.raises(ValueError, match="bis"):
        fz.antrag(felder(bis="2026-01-01"), heute=HEUTE)
    a = fz.antrag(felder(), heute=HEUTE)
    assert a["fingerabdruck"] == fz.fingerabdruck(a["kennung"]) and a["form"] == fz.FORMULAR
    assert fz.antrag_pdf(a).startswith(b"%PDF")
    assert fz.antrag_pdf(a, "en").startswith(b"%PDF")


def test_abruf_je_umfang(umgebung, monkeypatch):
    tmp, server = umgebung
    kf, scans = korpus(tmp)
    a_voll, d1, u1 = antrag_von(monkeypatch, tmp, "voll")
    a_pd, d2, u2 = antrag_von(monkeypatch, tmp, "pd")
    a_aus, d3, u3 = antrag_von(monkeypatch, tmp, "aus")
    zv.aufnehmen(d1, "voll", "Personalseite geprüft", u1, heute=HEUTE)
    zv.aufnehmen(d2, "gemeinfrei", "Betreuung bestätigt", u2, heute=HEUTE)
    zv.aufnehmen(d3, "auszug", "Personalseite", u3, gedichte=["P0002"], heute=HEUTE)
    assert len(zv.aktiv(HEUTE)) == 3
    i = zv.ablage_bauen(kf, scans, server, heute=HEUTE)
    assert i["texte"] == 3 and set(i["mitglieder"]) == {a_voll["fingerabdruck"], a_pd["fingerabdruck"], a_aus["fingerabdruck"]}
    # nothing on the server is readable without a key
    assert b"Eins" not in (server / "texte" / "P0001.json.age").read_bytes()

    als(monkeypatch, tmp, "voll")
    assert fz.zulassung(heute=HEUTE)["umfang"] == "voll"
    assert fz.gedicht("P0003")["text"] == "e"
    assert fz.seitenbild("W_neu", 10).read_bytes() == b"W_neu-10"  # every page, also without a poem

    als(monkeypatch, tmp, "pd")
    assert fz.gedicht("P0001")["seiten"] == [["W_alt", 3], ["W_alt", 4]]
    assert fz.gedicht("P0002") is None and fz.seitenbild("W_neu", 7) is None

    als(monkeypatch, tmp, "aus")
    assert fz.gedicht("P0002")["title"] == "Zwei" and fz.gedicht("P0003") is None
    assert fz.seitenbild("W_neu", 7).read_bytes() == b"W_neu-7"
    assert fz.seitenbild("W_neu", 9) is None

    als(monkeypatch, tmp, "fremd")  # a copied app without the admitted key
    fz.kennung()
    assert fz.zulassung(heute=HEUTE) is None and fz.gedicht("P0001") is None


def test_abruf_mit_allen_fassungen(umgebung, monkeypatch):
    """A member gets the wording of every printing that differs from the text of the poem."""
    tmp, server = umgebung
    kf, scans = korpus(tmp)
    k = json.loads(kf.read_text(encoding="utf-8"))
    k["works"]["W_neu"]["publication_year"] = 1990
    k["poems"][0]["attestations"] += [{"work_id": "W_neu", "text": "a\nc", "beziehung": "ueberarbeitung", "geaendert": 0.5},
                                      {"work_id": "W_neu", "text": "a\nb", "beziehung": "wiederabdruck"}]
    kf.write_text(json.dumps(k), encoding="utf-8")
    _, d, u = antrag_von(monkeypatch, tmp, "voll")
    zv.aufnehmen(d, "voll", "geprüft", u, heute=HEUTE)
    zv.ablage_bauen(kf, scans, server, heute=HEUTE)
    selbst, andere, gleich = fz.gedicht("P0001")["attestations"]
    assert andere["text"] == "a\nc" and andere["work"] == "Neu" and andere["year"] == 1990 and andere["geaendert"] == 0.5
    assert "text" not in selbst and "text" not in gleich


def test_widerruf_sperre_und_aufraeumen(umgebung, monkeypatch):
    tmp, server = umgebung
    kf, scans = korpus(tmp)
    a, d, u = antrag_von(monkeypatch, tmp, "voll")
    zv.aufnehmen(d, "voll", "geprüft", u, heute=HEUTE)
    zv.ablage_bauen(kf, scans, server, heute=HEUTE)
    assert fz.seitenbild("W_neu", 7) is not None
    zv.sperren("seiten/W_neu", "Hinweis der Erben")
    i = zv.ablage_bauen(kf, scans, server, heute=HEUTE)
    assert not (server / "seiten" / "W_neu").exists() and i["gesperrt"] == ["seiten/W_neu"]
    assert fz.aufraeumen({"umfang": "voll"}, i) == 1  # the page fetched before goes too
    zv.widerrufen(a["fingerabdruck"], heute=HEUTE + dt.timedelta(days=1))
    i = zv.ablage_bauen(kf, scans, server, heute=HEUTE + dt.timedelta(days=2))
    assert i["mitglieder"] == {} and i["texte"] == 0
    assert fz.zulassung(i) is None


def test_sperre_einzeln(umgebung, monkeypatch):
    """A single page and a single poem can be blocked, not only a whole volume."""
    tmp, server = umgebung
    kf, scans = korpus(tmp)
    _, d, u = antrag_von(monkeypatch, tmp, "voll")
    zv.aufnehmen(d, "voll", "geprüft", u, heute=HEUTE)
    zv.ablage_bauen(kf, scans, server, heute=HEUTE)
    assert fz.seitenbild("W_neu", 7) and fz.seitenbild("W_neu", 9) and fz.gedicht("P0003")
    zv.sperren("seiten/W_neu/7", "Hinweis der Erben")
    zv.sperren("texte/P0003", "Hinweis der Erben")
    zv.ablage_bauen(kf, scans, server, heute=HEUTE)
    i = fz.verzeichnis()
    assert i["gesperrt"] == ["seiten/W_neu/0007", "texte/P0003"]
    assert fz.aufraeumen(fz.zulassung(i, heute=HEUTE), i) == 1
    assert fz.seitenbild("W_neu", 7) is None and fz.gedicht("P0003") is None
    assert fz.seitenbild("W_neu", 9) and fz.seitenbild("W_neu", 10) and fz.gedicht("P0002")  # the rest stays
    with pytest.raises(ValueError):
        zv.sperren("P0003", "Pfad ohne texte/")


def test_seite_zugang_loescht_gesperrte_seiten(umgebung, monkeypatch):
    """The button that checks the access also removes fetched pages that were blocked since."""
    from streamlit.testing.v1 import AppTest
    from wazan.i18n import T
    tmp, server = umgebung
    kf, scans = korpus(tmp)
    _, d, u = antrag_von(monkeypatch, tmp, "voll")
    zv.aufnehmen(d, "voll", "geprüft", u)
    zv.ablage_bauen(kf, scans, server)
    seite = fz.seitenbild("W_neu", 7)
    zv.sperren("seiten/W_neu/0007", "Hinweis der Erben")
    zv.ablage_bauen(kf, scans, server)
    at = AppTest.from_file(str(Path(zv.__file__).parent / "ansichten" / "forschungszugang.py"), default_timeout=60).run()
    next(b for b in at.button if b.label in T["fz_pruefen"].values()).click().run()
    assert not at.exception and not seite.exists()


def test_fremdes_im_eingang_haelt_nichts_auf(umgebung, monkeypatch, tmp_path):
    """Anyone can post to the inbox: what is not from the app is set aside, the rest is read."""
    tmp, _ = umgebung
    leitung = zv.admin_kennung()
    als(monkeypatch, tmp, "leser")
    a = fz.antrag(felder(), heute=HEUTE)
    antrag = {"art": "antrag", "antrag": a, "datum": "2026-12-19"}
    eingang = tmp_path / "eingang"
    eingang.mkdir()
    fremd = [[], {"art": "text"}, {"art": "antrag", "datum": "2026-12-19"},
             {**antrag, "antrag": {**a, "bis": "0001-01-01"}}, {**antrag, "antrag": {**a, "kennung": "age1x"}}]
    for n, x in enumerate(fremd):
        (eingang / f"{n}.age").write_bytes(fz.verschluesseln_bytes(json.dumps(x).encode(), [leitung]))
    (eingang / "5.age").write_bytes(b"age-encryption.org/v1\nkein age")
    (eingang / "6.age").write_bytes(fz.verschluesseln_bytes(json.dumps(antrag).encode(), [leitung]))
    m = {**fz.meldung("text", "Wort 3 falsch", poem_id="P0002"), "status": "geprüft"}
    (eingang / "7.age").write_bytes(fz.verschluesseln_bytes(json.dumps(m).encode(), [leitung]))
    teil = eingang / "scans" / "0123456789abcdef"
    teil.mkdir(parents=True)
    (teil / "0000-0001.teil").write_bytes(b"age-encryption.org/v1\nkein age")
    assert [n["art"] for n in zv.eingang_einlesen(eingang)] == ["antrag", "text"]
    assert len(zv.antraege()) == 1 and len(zv.meldungen()) == 1  # the lead decides, not the sender
    assert {f.stem for f in zv.unlesbare()} == {"0", "1", "2", "3", "4", "5", "0123456789abcdef"}
    assert not teil.exists() and zv.eingereichte_scans() == []


def test_fristen():
    m = {"fingerabdruck": "x", "bis": "2027-06-30", "widerrufen": None}
    assert zv.ende(m) == "2027-06-30"
    assert zv.ende({**m, "widerrufen": "2027-01-02"}) == "2027-01-02"


def test_fristen_loeschen(umgebung, monkeypatch):
    tmp, _ = umgebung
    a, d, u = antrag_von(monkeypatch, tmp, "x")
    zv.aufnehmen(d, "voll", "geprüft", u, heute=HEUTE)
    assert zv.fristen(dt.date(2030, 12, 31)) == []
    assert [f["art"] for f in zv.fristen(dt.date(2031, 1, 1))] == ["mitglied"]
    zv.faellige_loeschen(dt.date(2031, 1, 1))
    assert zv.mitglieder() == [] and not (zv.ordner() / "belege" / a["fingerabdruck"]).exists()
    assert any(p["art"].startswith("gelöscht") for p in zv.protokoll())


def test_eigene_scans(umgebung, monkeypatch, tmp_path):
    tmp, _ = umgebung
    als(monkeypatch, tmp, "a")
    ordner = tmp_path / "meinscan"
    ordner.mkdir()
    for i in range(1, 6):
        (ordner / f"s{i:03d}.png").write_bytes(b"x")
    fz.scan_verlinken("W_neu", str(ordner), versatz=2)
    assert fz.seitenbild("W_neu", 3, abrufen=False).name == "s005.png"
    assert fz.seitenbild("W_neu", 4, abrufen=False) is None
    fz.scan_verlinken("W_alt", "https://kitobkhon.net/x.pdf", versatz=-1)
    assert fz.scan_link("W_alt", 10) == "https://kitobkhon.net/x.pdf#page=9"
    m = fz.meldung_scan("W_alt")
    assert m["art"] == "besserer_scan" and m["link"].startswith("https://") and m["status"] == "offen"
    fz.scan_entfernen("W_alt")
    assert "W_alt" not in fz.eigene_scans()
    with pytest.raises(FileNotFoundError):
        fz.scan_verlinken("W_x", str(tmp_path / "fehlt.pdf"))


class Antwort:
    status = 201

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_meldungen_und_scan_einreichen(umgebung, monkeypatch, tmp_path):
    tmp, _ = umgebung
    kf, _ = korpus(tmp)
    leitung = zv.admin_kennung()
    eingang = tmp_path / "eingang"
    monkeypatch.setattr(fz, "einstellungen", lambda: {"eingang": "https://test/eingang.php",
                                                      "verwaltung_kennung": leitung, "server": "https://test/"})

    def urlopen(anfrage, timeout=0):  # what eingang.php does with a POST
        id_, teil = anfrage.get_header("X-einreichung"), anfrage.get_header("X-teil")
        if id_:
            i, n = (int(x) for x in teil.split("/"))
            d = eingang / "scans" / id_
            d.mkdir(parents=True, exist_ok=True)
            (d / f"{i:04d}-{n:04d}.teil").write_bytes(anfrage.data)
        else:
            assert anfrage.data.startswith(b"age-encryption.org/v1\n")
            eingang.mkdir(exist_ok=True)
            (eingang / f"{len(list(eingang.glob('*.age'))):04d}.age").write_bytes(anfrage.data)
        return Antwort()

    monkeypatch.setattr(fz.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(fz, "TEIL", 1000)
    als(monkeypatch, tmp, "leser")
    with pytest.raises(ValueError):
        fz.meldung("text", "", poem_id="P0002")
    fz.vormerken(fz.meldung("text", "Wort 3 falsch: ҳ statt х", poem_id="P0002", zeile=2, wort=3))
    assert fz.senden() == 1 and fz.senden() == 0
    scan = tmp_path / "band.pdf"
    scan.write_bytes(bytes(range(256)) * 20)
    m = fz.scan_einreichen(scan, "bessere Auflösung", werk_id="W_neu")
    assert m["teile"] > 1

    neu = zv.eingang_einlesen(eingang)
    assert [x["art"] for x in neu] == ["text", "besserer_scan"]
    assert (zv.ordner() / "eingereicht" / m["einreichung"]).read_bytes() == scan.read_bytes()
    assert not list(eingang.glob("*.age"))
    nr = neu[0]["nr"]
    zv.entscheiden(nr, "geprüft", "am Seitenbild bestätigt", kf, heute=HEUTE)
    p = next(x for x in json.loads(kf.read_text(encoding="utf-8"))["poems"] if x["id"] == "P0002")
    u = p["unsicherheiten"][0]
    assert (u["zeile"], u["wort"], u["status"], u["herkunft"]["art"]) == (2, 3, "geprüft", "gemeldet")
    assert [x["nr"] for x in zv.meldungen()] == [neu[1]["nr"]]


def test_mailto_und_vereinbarung(umgebung, monkeypatch):
    tmp, _ = umgebung
    als(monkeypatch, tmp, "a")
    monkeypatch.setattr(fz, "einstellungen", lambda: {"adresse": "leitung@example.org"})
    a = fz.antrag(felder(), heute=HEUTE)
    assert fz.mailto(a).startswith("mailto:leitung@example.org?subject=")
    assert "§ 60d" in fz.vereinbarung("de") and "60d" in fz.vereinbarung("tg")


def test_einstellungen_und_server():
    e = json.loads((Path(fz.EINSTELLUNGEN)).read_text(encoding="utf-8"))
    assert e["server"].startswith("https://") and e["eingang"].endswith("eingang.php")
    php = (Path(fz.WURZEL) / "server" / "eingang.php").read_text(encoding="utf-8")
    assert "age-encryption.org/v1" in php and "random_bytes" in php


def test_nur_https():
    with pytest.raises(ValueError):
        fz._https("file:///etc/passwd")
    with pytest.raises(ValueError):
        fz._https("https://example.org/x")
    assert fz._https("https://moritzschlenstedt.de/x") == "https://moritzschlenstedt.de/x"


def test_fingerabdruck_aus_datei_wird_geprueft(umgebung, monkeypatch, tmp_path):
    a, d, u = antrag_von(monkeypatch, umgebung[0], "x")
    falsch = tmp_path / "falsch.json"
    falsch.write_text(json.dumps({**a, "fingerabdruck": "../../etc"}), encoding="utf-8")
    with pytest.raises(ValueError):
        zv.aufnehmen(falsch, "voll", "geprüft", u, heute=HEUTE)
    zv.ablehnen(falsch, "Test")  # the fingerprint is computed from the key, not taken from the file
    assert (zv.ordner() / "belege" / a["fingerabdruck"]).is_dir()


def test_antrag_aus_der_app_ohne_mail(umgebung, monkeypatch, tmp_path):
    """Typed-name signature, sent through the inbox, read and admitted by number."""
    tmp, _ = umgebung
    als(monkeypatch, tmp, "leitung")
    leitung = zv.admin_kennung()
    eingang = tmp_path / "eingang"
    eingang.mkdir()
    monkeypatch.setattr(fz, "einstellungen", lambda: {"eingang": "https://test/eingang.php",
                                                      "verwaltung_kennung": leitung, "server": "https://test/"})

    def urlopen(anfrage, timeout=0):
        (eingang / f"{len(list(eingang.glob('*.age'))):04d}.age").write_bytes(anfrage.data)
        return Antwort()

    monkeypatch.setattr(fz.urllib.request, "urlopen", urlopen)
    als(monkeypatch, tmp, "leser")
    with pytest.raises(ValueError):
        fz.antrag(felder(unterschrift=""), heute=HEUTE)
    with pytest.raises(ValueError):
        fz.antrag(felder(unterschrift="Jemand anderes"), heute=HEUTE)
    a = fz.antrag(felder(), heute=HEUTE)
    assert a["unterschrift"]["name"] == "ahrory" and len(a["unterschrift"]["vereinbarung_sha256"]) == 64
    assert fz.antrag_pdf(a).startswith(b"%PDF")
    assert fz.antrag_senden(a) == 1
    assert fz.antrag_status()["gesendet"]
    als(monkeypatch, tmp, "leitung")
    neu = zv.eingang_einlesen(eingang)
    assert [n["art"] for n in neu] == ["antrag"] and zv.meldungen() == []
    nr = zv.antraege()[0]["nr"]
    m = zv.aufnehmen(nr, "voll", "Personalseite geprüft", heute=HEUTE)
    assert m["fingerabdruck"] == a["fingerabdruck"] and m["unterschrift"]["name"] == "ahrory"
    assert zv.antraege() == []
    assert (zv.ordner() / m["belege"][0]).exists()


def test_eingang_abholen_loescht_nur_gelesenes(umgebung, monkeypatch, tmp_path):
    """The fetch reads what eingang.php wrote and removes exactly that from the server."""
    tmp, _ = umgebung
    als(monkeypatch, tmp, "leitung")
    leitung = zv.admin_kennung()
    als(monkeypatch, tmp, "leser")
    a = fz.antrag(felder(), heute=HEUTE)
    roh = fz.verschluesseln_bytes(json.dumps({"art": "antrag", "antrag": a, "datum": "2026-12-19"}).encode(), [leitung])
    als(monkeypatch, tmp, "leitung")
    befehle = []

    def lauf(befehl, zeit=600):
        befehle.append(befehl)
        if befehl[0] == "scp":
            ziel = Path(befehl[-1])
            (ziel / "20261219T120000-0123456789ab.age").write_bytes(roh)
            (ziel / "fremd.age").write_bytes(b"x")
            (ziel / ".hinweis.json").write_text("{}")
            (ziel / "scans" / "0123456789abcdef").mkdir(parents=True)
            (ziel / "scans" / "0123456789abcdef" / "0000-0002.teil").write_bytes(b"halb")
        return ""

    monkeypatch.setattr(zv, "_lauf", lauf)
    neu = zv.eingang_abholen()
    assert [n["art"] for n in neu] == ["antrag"] and len(zv.antraege()) == 1
    rm = [b for b in befehle if b[0] == "ssh"]
    assert len(rm) == 1 and rm[0][-1].endswith("/eingang/20261219T120000-0123456789ab.age")
    assert not any("scans" in x or "fremd" in x for x in rm[0])  # unfinished scan and foreign file stay
    with pytest.raises(ValueError):
        zv.server_setzen("netcup; rm -rf /", "/x")
    zv.server_setzen("netcup", "/moritzschlenstedt.de/httpdocs/forschungsdaten/", "")
    assert zv.server()["pfad"].endswith("forschungsdaten")


def test_seite_verwaltung(umgebung, monkeypatch):
    """The lead's page: hidden without the key, and with it an application can be admitted by click."""
    from streamlit.testing.v1 import AppTest
    tmp, _ = umgebung
    seite = str(Path(zv.__file__).parent / "ansichten" / "verwaltung.py")
    als(monkeypatch, tmp, "leser")
    at = AppTest.from_file(seite, default_timeout=60).run()
    assert not at.exception and not at.button
    als(monkeypatch, tmp, "leitung")
    zv.admin_kennung()
    als(monkeypatch, tmp, "leser")
    a = fz.antrag(felder(), heute=HEUTE)
    als(monkeypatch, tmp, "leitung")
    zv._schreiben("antraege", [{"nr": 1, "eingang": "2026-12-19", "status": "offen", "antrag": a}])
    at = AppTest.from_file(seite, default_timeout=60).run()
    assert not at.exception
    at.text_input(key="vw_v_1").set_value("Personalseite gesehen")
    at.button(key="vw_auf_1").click().run()
    assert not at.exception
    assert [m["name"] for m in zv.mitglieder()] == ["Ahrory"] and zv.antraege() == []


@pytest.mark.skipif(os.name == "nt", reason="the fake ssh is a POSIX shell script; the administration runs on the lead's Mac")
def test_ablage_hochladen_ersetzt_nur_die_ablage(umgebung, monkeypatch, tmp_path):
    """The upload needs ssh and tar only; inbox, eingang.php and .htaccess on the server stay."""
    tmp, _ = umgebung
    als(monkeypatch, tmp, "leitung")
    zv.admin_kennung()
    server = tmp_path / "srv" / "forschungsdaten"
    (server / "eingang").mkdir(parents=True)
    (server / "eingang" / "x.age").write_bytes(b"e")
    (server / "eingang.php").write_text("<?php")
    (server / ".htaccess").write_text("#")
    (server / "texte").mkdir()
    (server / "texte" / "alt.json.age").write_bytes(b"alt")
    (server / "seiten" / "w").mkdir(parents=True)
    (server / "seiten" / "w" / "0001.jpg.age").write_bytes(b"alt")
    (server / "forschungsdaten.json").write_text("{}")
    werkzeuge = tmp_path / "bin"
    werkzeuge.mkdir()
    ssh = werkzeuge / "ssh"  # runs the remote command here: ssh -o BatchMode=yes HOST COMMAND
    ssh.write_text('#!/bin/sh\nexec sh -c "$4"\n')
    ssh.chmod(0o755)
    monkeypatch.setenv("PATH", f"{werkzeuge}{os.pathsep}{os.environ['PATH']}")
    zv.server_setzen("netcup", str(server))
    with pytest.raises(RuntimeError):
        zv.ablage_hochladen()  # nothing built yet
    ablage = zv.ablage_ordner()
    (ablage / "texte").mkdir(parents=True)
    (ablage / "texte" / "neu.json.age").write_bytes(b"neu")
    (ablage / "forschungsdaten.json").write_text('{"version": 1}')
    zv.ablage_hochladen()
    assert sorted(f.name for f in (server / "texte").iterdir()) == ["neu.json.age"]
    assert not (server / "seiten").exists()  # the built store has no pages, so the old ones are gone
    assert json.loads((server / "forschungsdaten.json").read_text()) == {"version": 1}
    assert (server / "eingang" / "x.age").exists() and (server / "eingang.php").exists() and (server / ".htaccess").exists()
    assert not (server / ".neu").exists() and not (server / ".alt").exists()


def test_seite_zeigt_die_fassungen(umgebung, monkeypatch):
    """A poem fetched with another wording is shown beside it, the earlier printing on the left."""
    from streamlit.testing.v1 import AppTest
    als(monkeypatch, umgebung[0], "a")
    at = AppTest.from_file(str(Path(__file__).parent.parent / "src/wazan/ansichten/forschungszugang.py"), default_timeout=60)
    at.session_state["fz_gedicht"] = {
        "id": "P1", "title": "Дил", "author": "Loiq", "work": "Eins", "year": 1980, "text": "дили ман дар ватан\nшод аст",
        "attestations": [{"work_id": "W1"}, {"work_id": "W2", "work": "Zwei", "year": 1975, "text": "дили ман дар сафар\nшод аст"}]}
    at.run()
    assert not at.exception
    assert any("Zwei (1975) → Eins (1980)" in c.value for c in at.caption)
    tafel = next(m.value for m in at.markdown if "class='synopse'" in m.value)
    assert tafel.index("сафар") < tafel.index("ватан")
