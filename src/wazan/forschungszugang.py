"""Research access: a key per installation, the application, encrypted packages, own scans.

Texts and scans of protected volumes never enter the repository. A researcher who signed the use
agreement fetches single poems and single pages on request (a click): each lies on the server as
its own file, encrypted for the public keys of the admitted installations (age, X25519). The secret key stays in the keychain of the operating system; the
app never shows or exports it. Whoever copies the app without the key can decrypt nothing.

Legal frame and procedure: docs/forschungszugang.md. Everything this module writes lies under
~/.wazan/forschung (WAZAN_FORSCHUNG overrides it), outside the repository.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import os
import re
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

from wazan import WURZEL

EINSTELLUNGEN = WURZEL / "data" / "forschungszugang" / "einstellungen.json"
DIENST = "wazan-forschungszugang"  # name in the keychain
FORMULAR = "wazan-antrag/1"
MELDUNG = "wazan-meldung/1"
UMFAENGE = ("voll", "gemeinfrei", "auszug")  # all poems / public-domain poets only / poems named


def basis() -> Path:
    p = Path(os.environ.get("WAZAN_FORSCHUNG") or Path.home() / ".wazan" / "forschung")
    p.mkdir(parents=True, exist_ok=True)
    return p


def einstellungen() -> Dict:
    """Contact address and server of the project (public, in the repository)."""
    with open(EINSTELLUNGEN, encoding="utf-8") as f:
        return json.load(f)


def fehlende_pakete() -> List[str]:
    """Packages of requirements.txt this module needs and the running environment lacks.

    wazan_app installs them at the start; an environment set up by hand before they were added
    lacks them until `pip install -r requirements.txt` is run again."""
    import importlib.util
    return [name for name in ("pyrage", "keyring") if importlib.util.find_spec(name) is None]


# ------------------------------------------------------------------ key

def _schluesselbund():
    """The keychain of the operating system, or None where there is none (then a file, mode 600)."""
    try:
        import keyring
        from keyring.backends import fail
        if isinstance(keyring.get_keyring(), fail.Keyring):
            return None
        return keyring
    except Exception:
        return None


def _geheim_lesen(name: str, ordner: Optional[Path] = None) -> Optional[str]:
    kr = _schluesselbund()
    if kr is not None:
        try:
            return kr.get_password(DIENST, name)
        except Exception:
            pass
    f = (ordner or basis()) / f".{name}"
    return f.read_text().strip() if f.exists() else None


def _geheim_schreiben(name: str, wert: str, ordner: Optional[Path] = None) -> str:
    """Store a secret; returns where it went ('schluesselbund' or 'datei')."""
    kr = _schluesselbund()
    if kr is not None:
        try:
            kr.set_password(DIENST, name, wert)
            return "schluesselbund"
        except Exception:
            pass
    f = (ordner or basis()) / f".{name}"
    fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as h:
        h.write(wert)
    return "datei"


def _identitaet(name: str = "kennung", anlegen: bool = True, ordner: Optional[Path] = None):
    from pyrage import x25519
    geheim = _geheim_lesen(name, ordner)
    if geheim:
        return x25519.Identity.from_str(geheim)
    if not anlegen:
        return None
    ident = x25519.Identity.generate()
    _geheim_schreiben(name, str(ident), ordner)
    return ident


def kennung(anlegen: bool = True) -> Optional[str]:
    """Public key of this installation (age1…); created on first use."""
    ident = _identitaet(anlegen=anlegen)
    return str(ident.to_public()) if ident else None


def fingerabdruck(oeffentlich: str) -> str:
    """Short, non-personal name of a key: what the package index lists."""
    return hashlib.sha256(oeffentlich.strip().encode()).hexdigest()[:16]


# ------------------------------------------------------------ application

PFLICHT = ("name", "institution", "stellung", "email", "nachweis", "vorhaben", "bezug", "bis")


def antrag(felder: Dict, heute: Optional[dt.date] = None, sprache: str = "de") -> Dict:
    """The machine-readable application. Raises ValueError naming missing or wrong fields.

    felder["unterschrift"] is the applicant's name typed again as signature; it must match the name.
    """
    heute = heute or dt.date.today()
    fehlt = [k for k in PFLICHT if not str(felder.get(k, "")).strip()]
    if not felder.get("nicht_kommerziell"):
        fehlt.append("nicht_kommerziell")
    if not felder.get("vereinbarung"):
        fehlt.append("vereinbarung")
    if not str(felder.get("unterschrift", "")).strip():
        fehlt.append("unterschrift")
    if fehlt:
        raise ValueError(", ".join(fehlt))
    if "@" not in felder["email"]:
        raise ValueError("email")
    if " ".join(str(felder["unterschrift"]).split()).casefold() != " ".join(str(felder["name"]).split()).casefold():
        raise ValueError("unterschrift")
    bis = felder["bis"] if isinstance(felder["bis"], dt.date) else dt.date.fromisoformat(str(felder["bis"]))
    if bis <= heute:
        raise ValueError("bis")
    pub = kennung()
    return {
        "form": FORMULAR,
        "datum": heute.isoformat(),
        **{k: str(felder[k]).strip() for k in PFLICHT if k != "bis"},
        "orcid": str(felder.get("orcid", "")).strip(),
        "land": str(felder.get("land", "")).strip(),
        "bis": bis.isoformat(),
        "nicht_kommerziell": True,
        "vereinbarung": True,
        "kennung": pub,
        "fingerabdruck": fingerabdruck(pub),
        "geraet": str(felder.get("geraet", "")).strip(),
        # electronic signature in text form: typed name, time, and which agreement text was accepted
        "unterschrift": {
            "name": " ".join(str(felder["unterschrift"]).split()),
            "zeitpunkt": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "sprache": sprache,
            "vereinbarung_sha256": hashlib.sha256(vereinbarung(sprache).encode("utf-8")).hexdigest(),
        },
    }


def antrag_senden(a: Dict) -> int:
    """Send the application to the project's inbox, encrypted for the lead, like a report.

    It waits in the local queue until the server is reachable. Returns how many items went.
    """
    if a.get("form") != FORMULAR or not a.get("unterschrift"):
        raise ValueError("kein unterschriebener Antrag")
    vormerken({"art": "antrag", "antrag": a, "datum": dt.date.today().isoformat()})
    return senden()


def antrag_status() -> Optional[Dict]:
    """The last application of this installation in the queue: sent or still waiting."""
    for m in reversed(vorgemerkt()):
        if m.get("art") == "antrag":
            return m
    return None


def vereinbarung(sprache: str = "de") -> str:
    """Text of the use agreement and the privacy notice (Markdown)."""
    d = WURZEL / "data" / "forschungszugang"
    f = d / f"vereinbarung_{sprache}.md"
    return (f if f.exists() else d / "vereinbarung_en.md").read_text(encoding="utf-8")


def _schrift(groesse: int):
    from PIL import ImageFont
    for name in ("PT_Serif-Web-Regular.ttf",):
        f = WURZEL / "static" / "fonts" / name
        if f.exists():
            return ImageFont.truetype(str(f), groesse)
    return ImageFont.load_default()


def _umbrechen(text: str, schrift, breite: int, zeichnen) -> List[str]:
    zeilen = []
    for absatz in text.split("\n"):
        wort, zeile = absatz.split(" "), ""
        for w in wort:
            probe = f"{zeile} {w}".strip()
            if zeichnen.textlength(probe, font=schrift) <= breite:
                zeile = probe
            else:
                zeilen.append(zeile)
                zeile = w
        zeilen.append(zeile)
    return zeilen


def antrag_pdf(a: Dict, sprache: str = "de") -> bytes:
    """The application as PDF to sign: the data, the agreement, a signature line (A4, 150 dpi)."""
    from PIL import Image, ImageDraw
    breite, hoehe, rand = 1240, 1754, 120
    normal, titel = _schrift(24), _schrift(34)
    de = sprache == "de"
    kopf = "wazan: Antrag auf Forschungszugang" if de else "wazan: application for research access"
    namen = {
        "name": ("Name", "Name"), "institution": ("Institution", "Institution"),
        "stellung": ("Stellung", "Position"), "email": ("Dienstliche E-Mail", "Institutional e-mail"),
        "nachweis": ("Nachweis der Zugehörigkeit", "Proof of affiliation"), "orcid": ("ORCID", "ORCID"),
        "land": ("Land der Nutzung", "Country of use"), "vorhaben": ("Vorhaben", "Project"),
        "bezug": ("Bezug zu wazan", "Relation to wazan"), "bis": ("Zugang bis", "Access until"),
        "kennung": ("Kennung der App", "Key of the app"), "fingerabdruck": ("Fingerabdruck", "Fingerprint"),
        "geraet": ("Gerät", "Device"), "datum": ("Datum des Antrags", "Date of application"),
    }
    text = []
    for k, (n_de, n_en) in namen.items():
        if a.get(k):
            text.append(f"{n_de if de else n_en}: {a[k]}")
    text.append("")
    text.append(("Nicht kommerziell: bestätigt" if de else "Non-commercial: confirmed"))
    text.append("")
    text += [z.replace("#", "").replace("**", "") for z in vereinbarung(sprache).splitlines()]
    text += ["", ("Ich beantrage den Zugang, versichere die Richtigkeit der Angaben und nehme die "
                  "Nutzungsvereinbarung und den Datenschutzhinweis an." if de else
                  "I apply for access, confirm that the information is correct and accept the use "
                  "agreement and the privacy notice."), "", "",
             ((f"Elektronisch unterschrieben von {a['unterschrift']['name']} am {a['unterschrift']['zeitpunkt']} "
               f"(Vereinbarung sha256 {a['unterschrift']['vereinbarung_sha256'][:16]}…)") if de else
              (f"Signed electronically by {a['unterschrift']['name']} on {a['unterschrift']['zeitpunkt']} "
               f"(agreement sha256 {a['unterschrift']['vereinbarung_sha256'][:16]}…)"))
             if a.get("unterschrift") else
             ("Ort, Datum ______________________   Unterschrift ______________________________" if de else
              "Place, date ______________________   Signature ______________________________")]
    seiten, seite, y = [], None, 0

    def neue_seite():
        nonlocal seite, y
        seite = Image.new("L", (breite, hoehe), 255)
        seiten.append(seite)
        y = rand
        return ImageDraw.Draw(seite)

    z = neue_seite()
    z.text((rand, y), kopf, font=titel, fill=0)
    y += 70
    for zeile in _umbrechen("\n".join(text), normal, breite - 2 * rand, z):
        if y > hoehe - rand:
            z = neue_seite()
        z.text((rand, y), zeile, font=normal, fill=0)
        y += 34
    for i, s in enumerate(seiten, 1):
        ImageDraw.Draw(s).text((breite - rand - 60, hoehe - 70), f"{i}/{len(seiten)}", font=normal, fill=0)
    puffer = io.BytesIO()
    seiten[0].save(puffer, "PDF", resolution=150.0, save_all=True, append_images=seiten[1:])
    return puffer.getvalue()


def mailto(a: Dict) -> str:
    """mailto: link to the project address; the body carries the application data, the signed PDF is attached by hand."""
    adresse = einstellungen().get("adresse", "")
    betreff = f"wazan Forschungszugang: {a['name']} ({a['fingerabdruck']})"
    koerper = ("Unterschriebenes Antragsformular im Anhang.\nSigned application form attached.\n\n"
               + json.dumps(a, ensure_ascii=False, indent=1))
    return f"mailto:{adresse}?" + urllib.parse.urlencode({"subject": betreff, "body": koerper},
                                                          quote_via=urllib.parse.quote)


# ------------------------------------------------- texts and pages on request

def verschluesseln_bytes(daten: bytes, empfaenger: List[str]) -> bytes:
    from pyrage import encrypt, x25519
    if not empfaenger:
        raise ValueError("keine Empfänger")
    return encrypt(daten, [x25519.Recipient.from_str(r.strip()) for r in empfaenger])


def entschluesseln_bytes(daten: bytes, name: str = "kennung") -> Optional[bytes]:
    """Plain text, or None if this installation is not among the recipients."""
    from pyrage import DecryptError, decrypt
    ident = _identitaet(name, anlegen=False)
    if ident is None:
        return None
    try:
        return decrypt(daten, [ident])
    except DecryptError:
        return None


def sha256(pfad: Path) -> str:
    h = hashlib.sha256()
    with open(pfad, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _server() -> str:
    return (os.environ.get("WAZAN_FORSCHUNG_SERVER") or einstellungen()["server"]).rstrip("/") + "/"


# The only hosts the app talks to; a fork running its own server adds its host here.
SERVER_HOSTS = ("moritzschlenstedt.de",)


def _https(url: str) -> str:
    """Only https addresses on the project's own server reach urllib."""
    teile = urllib.parse.urlsplit(url)
    erlaubt = SERVER_HOSTS + tuple(h for h in os.environ.get("WAZAN_FORSCHUNG_HOSTS", "").split(",") if h)
    if teile.scheme != "https" or teile.hostname not in erlaubt:
        raise ValueError(f"nur https auf dem Projektserver: {url}")
    return urllib.parse.urlunsplit(("https", teile.netloc, teile.path, teile.query, ""))


def _holen(url: str, zeit: int = 30) -> Optional[bytes]:
    """Bytes at an https address; None if it is not there."""
    try:
        with urllib.request.urlopen(_https(url), timeout=zeit) as r:  # nosemgrep  (nur https auf SERVER_HOSTS, siehe _https)
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code in (403, 404):
            return None
        raise


def verzeichnis() -> Dict:
    """The public list on the server: members by fingerprint, blocked paths; empty if there is none."""
    roh = _holen(_server() + "forschungsdaten.json")
    return json.loads(roh) if roh else {}


def zulassung(index: Optional[Dict] = None, heute: Optional[dt.date] = None) -> Optional[Dict]:
    """Scope and end of access of this installation, from the member list on the server; None if not admitted."""
    pub = kennung(anlegen=False)
    if not pub:
        return None
    if index is None:
        index = verzeichnis()
    m = index.get("mitglieder", {}).get(fingerabdruck(pub))
    if not m or m.get("bis", "") < (heute or dt.date.today()).isoformat():
        return None
    return m


def _abrufen(pfad: str) -> Optional[bytes]:
    roh = _holen(_server() + urllib.parse.quote(pfad))
    return entschluesseln_bytes(roh) if roh else None


def gedicht(poem_id: str) -> Optional[Dict]:
    """Text and data of one poem, fetched on request and decrypted in memory; None without access."""
    roh = _abrufen(f"texte/{poem_id}.json.age")
    return json.loads(roh) if roh else None


def _cache() -> Path:
    return basis() / "cache" / "seiten"


def seite_abrufen(werk_id: str, pdfseite: int) -> Optional[Path]:
    """One page image, fetched on request; kept only until access ends (aufraeumen)."""
    ziel = _cache() / werk_id / f"{pdfseite:04d}.jpg"
    if ziel.exists():
        return ziel
    roh = _abrufen(f"seiten/{werk_id}/{pdfseite:04d}.jpg.age")
    if roh is None:
        return None
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_bytes(roh)
    return ziel


def aufraeumen(zugelassen: Optional[Dict], index: Optional[Dict] = None) -> int:
    """Delete fetched pages once access has ended, and pages a rights holder had blocked.
    Returns how many files went."""
    if not _cache().exists():
        return 0
    dateien = [f for f in _cache().rglob("*.jpg")]
    weg = dateien if zugelassen is None else [
        f for f in dateien if gesperrt(index or {}, f"seiten/{f.parent.name}/{f.name}")]
    for f in weg:
        f.unlink()
    return len(weg)


def lokale_pakete() -> List[Path]:
    """Local participant packages (folders with korpus.json and scans/), e.g. on the lead's computer."""
    ordner = [Path(p) for p in os.environ.get("WAZAN_PAKET", "").split(os.pathsep) if p]
    ordner += sorted((basis() / "paket").glob("*")) if (basis() / "paket").exists() else []
    return [o for o in ordner if (o / "scans").is_dir()]


# ------------------------------------------------------------ own scans

def _scans_datei() -> Path:
    return basis() / "eigene_scans.json"


def eigene_scans() -> Dict[str, Dict]:
    f = _scans_datei()
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def scan_verlinken(werk_id: str, ziel: str, versatz: int = 0, notiz: str = "") -> Dict:
    """Link a better scan of a volume: a local PDF, a folder of page images or a web address.

    versatz: page of the own scan = page of the project's scan + versatz.
    """
    ziel = ziel.strip()
    if ziel.startswith(("http://", "https://")):
        art = "url"
    else:
        p = Path(ziel).expanduser()
        if not p.exists():
            raise FileNotFoundError(ziel)
        art, ziel = ("ordner" if p.is_dir() else "datei"), str(p.resolve())
    alle = eigene_scans()
    alle[werk_id] = {"art": art, "ziel": ziel, "versatz": int(versatz), "notiz": notiz.strip(),
                     "seit": dt.date.today().isoformat()}
    _scans_datei().write_text(json.dumps(alle, ensure_ascii=False, indent=1), encoding="utf-8")
    return alle[werk_id]


def scan_entfernen(werk_id: str) -> None:
    alle = eigene_scans()
    if alle.pop(werk_id, None) is not None:
        _scans_datei().write_text(json.dumps(alle, ensure_ascii=False, indent=1), encoding="utf-8")


BILDER = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp")


def _eigene_seite(s: Dict, seite: int) -> Optional[Path]:
    if s["art"] == "ordner":
        bilder = sorted(p for p in Path(s["ziel"]).iterdir() if p.suffix.lower() in BILDER)
        return bilder[seite - 1] if 1 <= seite <= len(bilder) else None
    if s["art"] == "datei" and Path(s["ziel"]).suffix.lower() == ".pdf":
        cache = basis() / "cache" / hashlib.sha256(s["ziel"].encode()).hexdigest()[:16] / f"{seite:04d}.jpg"
        if cache.exists():
            return cache
        try:
            from pdf2image import convert_from_path
            bild = convert_from_path(s["ziel"], dpi=200, first_page=seite, last_page=seite)
        except Exception:
            return None
        if not bild:
            return None
        cache.parent.mkdir(parents=True, exist_ok=True)
        bild[0].save(cache, "JPEG", quality=88)
        return cache
    if s["art"] == "datei" and Path(s["ziel"]).suffix.lower() in BILDER and seite == 1:
        return Path(s["ziel"])
    return None


def seitenbild(werk_id: str, pdfseite: int, abrufen: bool = True) -> Optional[Path]:
    """Image of a page: the person's own scan first, then a local package, then (abrufen) the
    encrypted page on the server, fetched on request. None if none of them has it."""
    s = eigene_scans().get(werk_id)
    if s and s["art"] != "url":
        p = _eigene_seite(s, pdfseite + s.get("versatz", 0))
        if p is not None:
            return p
    for o in lokale_pakete():
        p = o / "scans" / werk_id / f"{pdfseite:04d}.jpg"
        if p.exists():
            return p
    if abrufen:
        try:
            return seite_abrufen(werk_id, pdfseite)
        except (OSError, ValueError):
            return None
    return None


def scan_link(werk_id: str, pdfseite: int) -> Optional[str]:
    """Web address of a linked online scan, at the page where the viewer understands #page=."""
    s = eigene_scans().get(werk_id)
    if not s or s["art"] != "url":
        return None
    return f"{s['ziel']}#page={pdfseite + s.get('versatz', 0)}"


# ------------------------------------------------------------- reports

ARTEN = ("text", "lesung", "metrum", "zuschreibung", "kein_gedicht", "scan", "besserer_scan")


def meldung(art: str, notiz: str, poem_id: Optional[str] = None, zeile: Optional[int] = None,
            wort: Optional[int] = None, werk_id: Optional[str] = None, link: Optional[str] = None) -> Dict:
    """A reader's report: a doubted poem, a wrong word, a wrong reading, a better scan.

    Same form as an internal uncertainty of the corpus (lines and words counted from 1), with the
    origin 'gemeldet' and the key fingerprint as reader hash; status open until the lead decides.
    """
    if art not in ARTEN:
        raise ValueError(f"art: {', '.join(ARTEN)}")
    if not (poem_id or werk_id):
        raise ValueError("Gedicht oder Band angeben")
    if not notiz.strip() and art != "besserer_scan":
        raise ValueError("notiz")
    pub = kennung()
    return {"form": MELDUNG, "art": art, "poem_id": poem_id, "werk_id": werk_id,
            "zeile": int(zeile) if zeile else None, "wort": int(wort) if wort else None,
            "notiz": notiz.strip(), "link": (link or "").strip() or None,
            "herkunft": {"art": "gemeldet", "hash": fingerabdruck(pub)},
            "status": "offen", "datum": dt.date.today().isoformat(), "geprueft": None}


def meldung_scan(werk_id: str, notiz: str = "") -> Dict:
    """Report to the project that a better scan of a volume exists."""
    s = eigene_scans().get(werk_id, {})
    return meldung("besserer_scan", notiz or s.get("notiz", ""), werk_id=werk_id,
                   link=s.get("ziel") if s.get("art") == "url" else None)


def _warteschlange() -> Path:
    return basis() / "meldungen.jsonl"


def vormerken(m: Dict) -> None:
    """Keep a report locally until it is sent; nothing is lost when the computer is offline."""
    with open(_warteschlange(), "a", encoding="utf-8") as f:
        f.write(json.dumps({**m, "gesendet": None}, ensure_ascii=False) + "\n")


def vorgemerkt() -> List[Dict]:
    f = _warteschlange()
    return [json.loads(z) for z in f.read_text(encoding="utf-8").splitlines() if z.strip()] if f.exists() else []


def senden() -> int:
    """Send waiting reports to the project's inbox, encrypted for the lead. Returns how many went."""
    e = einstellungen()
    ziel, kennung_leitung = e.get("eingang"), e.get("verwaltung_kennung")
    alle, n = vorgemerkt(), 0
    if not (ziel and kennung_leitung):
        return 0
    for m in alle:
        if m.get("gesendet"):
            continue
        roh = verschluesseln_bytes(json.dumps({k: v for k, v in m.items() if k != "gesendet"},
                                              ensure_ascii=False).encode(), [kennung_leitung])
        anfrage = urllib.request.Request(_https(ziel), data=roh, method="POST",
                                         headers={"Content-Type": "application/octet-stream",
                                                  "X-Art": "antrag" if m.get("art") == "antrag" else "meldung"})
        try:
            with urllib.request.urlopen(anfrage, timeout=20) as r:  # nosemgrep  (nur https auf SERVER_HOSTS, siehe _https)
                if r.status not in (200, 201):
                    break
        except OSError:
            break
        m["gesendet"] = dt.datetime.now().isoformat(timespec="seconds")
        n += 1
    _warteschlange().write_text("".join(json.dumps(m, ensure_ascii=False) + "\n" for m in alle), encoding="utf-8")
    return n


def sperrform(pfad: str) -> str:
    """A path in the form of the block list: no file ending, page number with four digits
    (seiten/W/12.jpg -> seiten/W/0012)."""
    pfad = re.sub(r"\.(json|jpg)(\.age)?$", "", pfad.strip().rstrip("/"))
    seite = re.fullmatch(r"(seiten/[^/]+/)([0-9]+)", pfad)
    return f"{seite[1]}{int(seite[2]):04d}" if seite else pfad


def gesperrt(index: Dict, pfad: str) -> bool:
    """Pages and poems a rights holder had blocked are not fetched and not shown."""
    pfad = sperrform(pfad)
    return any(pfad == s or pfad.startswith(s + "/") for s in map(sperrform, index.get("gesperrt", [])))


# ------------------------------------------------- submitting complete scans

TEIL = 8 * 1024 * 1024  # bytes per upload request
GROESSTE_EINREICHUNG = 4 * 1024 ** 3


def scan_einreichen(datei: Path, notiz: str, werk_id: Optional[str] = None, titel: str = "",
                    fortschritt=None) -> Dict:
    """Send a complete scan of a volume to the project, encrypted for the lead, in parts.

    The lead imports it (zugangsverwaltung.einreichungen_holen). A report of kind 'besserer_scan'
    goes with it and names the submission. fortschritt(i, n) is called after each part.
    """
    e = einstellungen()
    if not (e.get("eingang") and e.get("verwaltung_kennung")):
        raise RuntimeError("kein Eingang eingerichtet")
    datei = Path(datei).expanduser()
    if datei.stat().st_size > GROESSTE_EINREICHUNG:
        raise ValueError("zu groß")
    kennzeichen = hashlib.sha256(os.urandom(16)).hexdigest()[:16]
    with tempfile.TemporaryDirectory(dir=basis()) as tmp:
        from pyrage import encrypt_file, x25519
        verschl = Path(tmp) / "scan.age"
        encrypt_file(str(datei), str(verschl), [x25519.Recipient.from_str(e["verwaltung_kennung"])])
        groesse = verschl.stat().st_size
        n = -(-groesse // TEIL)
        with open(verschl, "rb") as f:
            for i in range(n):
                anfrage = urllib.request.Request(
                    _https(e["eingang"]), data=f.read(TEIL), method="POST",
                    headers={"Content-Type": "application/octet-stream", "X-Einreichung": kennzeichen, "X-Art": "scan",
                             "X-Teil": f"{i}/{n}"})
                with urllib.request.urlopen(anfrage, timeout=300) as r:  # nosemgrep  (nur https auf SERVER_HOSTS, siehe _https)
                    if r.status not in (200, 201):
                        raise OSError(f"Teil {i + 1} von {n}: {r.status}")
                if fortschritt:
                    fortschritt(i + 1, n)
    m = meldung("besserer_scan", notiz or "vollständiger Scan eingereicht", werk_id=werk_id or "neu")
    m.update({"einreichung": kennzeichen, "datei": datei.name, "titel": titel.strip(), "teile": n})
    vormerken(m)
    senden()
    return m
