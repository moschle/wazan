"""Administration of research access (for the project lead, run on his computer).

Members, applications, signed agreements and the deletion log are kept encrypted for the lead's
own key in a folder outside the repository (~/wazan-zugang, WAZAN_ZUGANG_BELEGE overrides it).
Nothing here is ever committed. Retention (privacy notice of the form):
  proof of affiliation   not stored; only a check note (date, kind, result)
  application, agreement until three years after the end of the year in which access ended
  rejected application   six months
Store: every poem and every page its own file, encrypted for the members allowed to see it.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set

from wazan import forschungszugang as fz

ADMIN = "verwaltung"  # name of the lead's key in the keychain


def ordner() -> Path:
    return Path(os.environ.get("WAZAN_ZUGANG_BELEGE") or Path.home() / "wazan-zugang")


def _admin(anlegen: bool = True):
    """The lead's key: keychain, else a file in the records folder (never in the app's folder)."""
    if anlegen:
        ordner().mkdir(parents=True, exist_ok=True)
    return fz._identitaet(ADMIN, anlegen=anlegen, ordner=ordner())


def admin_kennung() -> str:
    return str(_admin().to_public())


def admin_vorhanden() -> bool:
    try:
        return _admin(anlegen=False) is not None
    except Exception:
        return False


def _verschluesselt_schreiben(pfad: Path, daten: bytes) -> None:
    from pyrage import encrypt, x25519
    pfad.parent.mkdir(parents=True, exist_ok=True)
    tmp = pfad.with_suffix(pfad.suffix + ".tmp")
    tmp.write_bytes(encrypt(daten, [x25519.Recipient.from_str(admin_kennung())]))
    tmp.replace(pfad)


def _entschluesselt_lesen(pfad: Path) -> bytes:
    from pyrage import decrypt
    return decrypt(pfad.read_bytes(), [_admin(anlegen=False)])


def _lesen(name: str, leer):
    p = ordner() / f"{name}.json.age"
    return json.loads(_entschluesselt_lesen(p)) if p.exists() else leer


def _schreiben(name: str, obj) -> None:
    _verschluesselt_schreiben(ordner() / f"{name}.json.age", json.dumps(obj, ensure_ascii=False, indent=1).encode())


def mitglieder() -> List[Dict]:
    return _lesen("mitglieder", [])


def _protokoll(eintrag: Dict) -> None:
    p = _lesen("protokoll", [])
    p.append({"zeit": dt.datetime.now().isoformat(timespec="seconds"), **eintrag})
    _schreiben("protokoll", p)


def protokoll() -> List[Dict]:
    return _lesen("protokoll", [])


def _fp(fp: str) -> str:
    """A key fingerprint as fingerabdruck() makes it; anything else (from a sent file) is refused."""
    if not re.fullmatch(r"[0-9a-f]{16}", fp or ""):
        raise ValueError("kein gültiger Fingerabdruck")
    return fp


def _beleg(fp: str, quelle: Path, daten: Optional[bytes] = None) -> str:
    ziel = ordner() / "belege" / _fp(fp) / (Path(quelle).name + ".age")
    _verschluesselt_schreiben(ziel, Path(quelle).read_bytes() if daten is None else daten)
    return str(ziel.relative_to(ordner()))


def antraege(status: Optional[str] = "offen") -> List[Dict]:
    """Applications that came in through the app's inbox (verwaltung.py eingang)."""
    return [a for a in _lesen("antraege", []) if status is None or a.get("status") == status]


def _antrag_holen(antrag) -> tuple:
    """An application by its number in the inbox record, or from a JSON file. Returns (data, number)."""
    if isinstance(antrag, int) or str(antrag).isdigit():
        for e in _lesen("antraege", []):
            if e["nr"] == int(antrag):
                return e["antrag"], e["nr"]
        raise ValueError(f"kein Antrag Nr. {antrag}")
    return json.loads(Path(antrag).read_text(encoding="utf-8")), None


def _antrag_erledigt(nr: Optional[int], status: str, heute: dt.date) -> None:
    """A decided application leaves the inbox record; its copy lies with the member or the rejection."""
    if nr is None:
        return
    _schreiben("antraege", [e for e in _lesen("antraege", []) if e["nr"] != nr])
    _protokoll({"art": f"Antrag Nr. {nr} {status}", "datum": heute.isoformat()})


def aufnehmen(antrag, umfang: str, pruefvermerk: str, unterschrift: Optional[Path] = None,
              bis: Optional[str] = None, gedichte: Iterable[str] = (), heute: Optional[dt.date] = None) -> Dict:
    """Admit an applicant: the application (its number from the inbox, or a JSON file) and a check note.

    An application sent from the app carries its electronic signature; an application from a file
    needs the signed form (unterschrift). pruefvermerk: how the affiliation was checked, e.g.
    "Personalseite Univ. Chudschand, 19.12.2026". The proof itself is not stored.
    """
    heute = heute or dt.date.today()
    if umfang not in fz.UMFAENGE:
        raise ValueError(f"umfang: {', '.join(fz.UMFAENGE)}")
    if not pruefvermerk.strip():
        raise ValueError("pruefvermerk fehlt")
    a, nr = _antrag_holen(antrag)
    if unterschrift is None and not (a.get("unterschrift") or {}).get("name"):
        raise ValueError("weder elektronische Unterschrift noch unterschriebenes Formular")
    if a.get("form") != fz.FORMULAR or not a.get("vereinbarung"):
        raise ValueError("kein wazan-Antrag")
    if fz.fingerabdruck(a["kennung"]) != a["fingerabdruck"]:
        raise ValueError("Kennung und Fingerabdruck passen nicht")
    gedichte = sorted(set(gedichte))
    if umfang == "auszug" and not gedichte:
        raise ValueError("für einen Auszug die Gedichte angeben")
    alle = [m for m in mitglieder() if m["fingerabdruck"] != a["fingerabdruck"]]
    m = {"fingerabdruck": a["fingerabdruck"], "kennung": a["kennung"], "name": a["name"],
         "institution": a["institution"], "land": a.get("land", ""), "umfang": umfang,
         "gedichte": gedichte, "seit": heute.isoformat(), "bis": bis or a["bis"],
         "pruefvermerk": f"{heute.isoformat()}: {pruefvermerk.strip()}", "widerrufen": None,
         "unterschrift": a.get("unterschrift") or {"formular": True},
         "belege": [_beleg(a["fingerabdruck"], Path("antrag.json"),
                           json.dumps(a, ensure_ascii=False, indent=1).encode())]
                   + ([_beleg(a["fingerabdruck"], Path(unterschrift))] if unterschrift else [])}
    alle.append(m)
    _schreiben("mitglieder", alle)
    _antrag_erledigt(nr, "aufgenommen", heute)
    _protokoll({"art": "aufgenommen", "fingerabdruck": m["fingerabdruck"], "umfang": umfang})
    return m


def ablehnen(antrag, grund: str, heute: Optional[dt.date] = None) -> None:
    heute = heute or dt.date.today()
    a, nr = _antrag_holen(antrag)
    a["fingerabdruck"] = fz.fingerabdruck(a["kennung"])
    ab = _lesen("abgelehnt", [])
    ab.append({"fingerabdruck": a["fingerabdruck"], "datum": heute.isoformat(), "grund": grund,
               "beleg": _beleg(a["fingerabdruck"], Path("antrag.json"),
                               json.dumps(a, ensure_ascii=False, indent=1).encode())})
    _schreiben("abgelehnt", ab)
    _antrag_erledigt(nr, "abgelehnt", heute)
    _protokoll({"art": "abgelehnt", "fingerabdruck": a["fingerabdruck"]})


def widerrufen(fp: str, heute: Optional[dt.date] = None) -> None:
    heute = heute or dt.date.today()
    alle = mitglieder()
    for m in alle:
        if m["fingerabdruck"] == fp:
            m["widerrufen"] = heute.isoformat()
    _schreiben("mitglieder", alle)
    _protokoll({"art": "widerrufen", "fingerabdruck": fp})


def ende(m: Dict) -> str:
    return min(x for x in (m["bis"], m.get("widerrufen")) if x)


def aktiv(heute: Optional[dt.date] = None) -> List[Dict]:
    heute = (heute or dt.date.today()).isoformat()
    return [m for m in mitglieder() if ende(m) >= heute]


def fristen(heute: Optional[dt.date] = None) -> List[Dict]:
    """What is due for deletion: members three years after the end of the year their access ended,
    rejected applications after six months."""
    heute = heute or dt.date.today()
    faellig = []
    for m in mitglieder():
        e = dt.date.fromisoformat(ende(m))
        frist = dt.date(e.year + 3, 12, 31)
        if heute > frist:
            faellig.append({"art": "mitglied", "fingerabdruck": m["fingerabdruck"], "frist": frist.isoformat()})
    for a in _lesen("abgelehnt", []):
        d = dt.date.fromisoformat(a["datum"])
        frist = d + dt.timedelta(days=183)
        if heute > frist:
            faellig.append({"art": "abgelehnt", "fingerabdruck": a["fingerabdruck"], "frist": frist.isoformat()})
    return faellig


def faellige_loeschen(heute: Optional[dt.date] = None) -> List[Dict]:
    faellig = fristen(heute)
    weg = {(f["art"], f["fingerabdruck"]) for f in faellig}
    _schreiben("mitglieder", [m for m in mitglieder() if ("mitglied", m["fingerabdruck"]) not in weg])
    _schreiben("abgelehnt", [a for a in _lesen("abgelehnt", []) if ("abgelehnt", a["fingerabdruck"]) not in weg])
    for art, fp in weg:
        shutil.rmtree(ordner() / "belege" / _fp(fp), ignore_errors=True)
        _protokoll({"art": f"gelöscht ({art})", "fingerabdruck": fp})
    return faellig


# ---------------------------------------------------- the encrypted store

def gemeinfrei(korpus: Dict, heute: Optional[dt.date] = None) -> Set[str]:
    """Poem ids whose author died more than 50 years before this year (Tajik term: life + 50)."""
    grenze = (heute or dt.date.today()).year - 51
    tot = {aid for aid, a in korpus.get("authors", {}).items() if a.get("death_year") and a["death_year"] <= grenze}
    return {p["id"] for p in korpus["poems"] if p.get("author_id") in tot}


def _dateiname(wert) -> str:
    """An id from the corpus as a file name: one path component, never a way out of the store."""
    name = str(wert)
    if not re.fullmatch(r"[^/\\\x00]+", name) or name.startswith("."):
        raise ValueError(f"Kennung taugt nicht als Dateiname: {name!r}")
    return name


def seiten_von(p: Dict) -> List[tuple]:
    """(work, pdf page) of every page a poem stands on (attestations[i].seiten, else contributor.page)."""
    out = []
    for a in p.get("attestations", []):
        s = a.get("seiten") or {}
        if s.get("pdf_von"):
            out += [(a["work_id"], n) for n in range(s["pdf_von"], (s.get("pdf_bis") or s["pdf_von"]) + 1)]
    seite = (p.get("contributor") or {}).get("page")
    if isinstance(seite, int) and not out:
        out.append((p["work_id"], seite))
    return out


def _gedicht_daten(p: Dict, korpus: Dict) -> Dict:
    """What a member gets for one poem: text, place in the volumes, the wording of every printing that differs,
    uncertainties; no analysis (the app computes it)."""
    w = korpus["works"].get(p["work_id"], {})

    def druck(x):
        b = korpus["works"].get(x["work_id"], {})
        aus = {"work_id": x["work_id"], "seiten": x.get("seiten"), "work": b.get("title"),
               "year": b.get("publication_year")}
        if x.get("text") and x["text"] != p.get("text"):
            aus.update(text=x["text"], beziehung=x.get("beziehung"), geaendert=x.get("geaendert"))
        return aus
    a = korpus["authors"].get(p.get("author_id"), {})
    return {"id": p["id"], "title": p.get("title"), "form": p.get("form"), "text": p.get("text"),
            "author": a.get("name"),
            "work_id": p["work_id"], "work": w.get("title"), "year": w.get("publication_year"),
            "seiten": [list(s) for s in seiten_von(p)], "unsicherheiten": p.get("unsicherheiten", []),
            "attestations": [druck(x) for x in p.get("attestations", [])]}


def sperrliste() -> List[str]:
    return _lesen("gesperrt", [])


def sperren(pfad: str, grund: str) -> None:
    """Block a page, a volume or a poem at once (rights holder's request): seiten/<werk>[/<nnnn>], texte/<id>."""
    pfad = fz.sperrform(pfad)
    if not re.fullmatch(r"texte/[^/\\]+|seiten/[^/\\]+(/[0-9]{4})?", pfad):
        raise ValueError(f"weder Gedicht noch Seite noch Band: {pfad}")
    s = sperrliste()
    if pfad not in s:
        s.append(pfad)
    _schreiben("gesperrt", s)
    _protokoll({"art": "gesperrt", "pfad": pfad, "grund": grund})


def ablage_bauen(korpus_datei: Path, scans: Optional[Path], ausgabe: Path, heute: Optional[dt.date] = None,
                 mitglieder_liste: Optional[List[Dict]] = None) -> Dict:
    """Write texte/<id>.json.age and seiten/<werk>/<nnnn>.jpg.age, each encrypted for exactly the
    members allowed to see it, plus forschungsdaten.json (members by fingerprint, blocked paths).

    Scope voll: everything; gemeinfrei: poems of public-domain poets and their pages; auszug: the
    poems named for that member and their pages. Upload: ablage_hochladen()
    (the server keeps eingang.php and .htaccess, see server/). Blocked paths are left out.
    """
    heute = heute or dt.date.today()
    korpus = json.loads(Path(korpus_datei).read_text(encoding="utf-8"))
    ms = mitglieder_liste if mitglieder_liste is not None else aktiv(heute)
    gesperrt = sperrliste() if mitglieder_liste is None else []
    pd_ids = gemeinfrei(korpus, heute)

    def darf(m: Dict, pid: str) -> bool:
        return m["umfang"] == "voll" or (m["umfang"] == "gemeinfrei" and pid in pd_ids) or pid in m.get("gedichte", [])

    def frei(pfad: str) -> bool:
        return not fz.gesperrt({"gesperrt": gesperrt}, pfad)

    for alt in ("texte", "seiten"):
        shutil.rmtree(ausgabe / alt, ignore_errors=True)
    (ausgabe / "texte").mkdir(parents=True, exist_ok=True)
    seiten_empf: Dict[tuple, Set[str]] = {}
    n_texte = 0
    for p in korpus["poems"]:
        empf = {m["kennung"] for m in ms if darf(m, p["id"])}
        if not empf:
            continue
        for s in seiten_von(p):
            seiten_empf.setdefault(s, set()).update(empf)
        pfad = f"texte/{_dateiname(p['id'])}.json"
        if frei(pfad):
            roh = json.dumps(_gedicht_daten(p, korpus), ensure_ascii=False).encode()
            (ausgabe / f"{pfad}.age").write_bytes(fz.verschluesseln_bytes(roh, sorted(empf)))
            n_texte += 1
    voll = {m["kennung"] for m in ms if m["umfang"] == "voll"}
    if scans and voll:  # members with full access see every page, also those no poem points to
        for f in scans.glob("*/*.jpg"):
            seiten_empf.setdefault((f.parent.name, int(f.stem)), set()).update(voll)
    n_seiten = 0
    for (w, n), empf in sorted(seiten_empf.items()):
        w, n = _dateiname(w), int(n)
        quelle = scans / w / f"{n:04d}.jpg" if scans else None
        pfad = f"seiten/{w}/{n:04d}.jpg"
        if quelle is None or not quelle.exists() or not frei(pfad):
            continue
        ziel = ausgabe / f"{pfad}.age"
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_bytes(fz.verschluesseln_bytes(quelle.read_bytes(), sorted(empf)))
        n_seiten += 1
    index = {"version": 1, "stand": heute.isoformat(),
             "mitglieder": {m["fingerabdruck"]: {"umfang": m["umfang"], "bis": ende(m)} for m in ms},
             "gesperrt": gesperrt, "texte": n_texte, "seiten": n_seiten}
    (ausgabe / "forschungsdaten.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    if mitglieder_liste is None:
        _protokoll({"art": "ablage gebaut", "texte": n_texte, "seiten": n_seiten})
    return index


# ------------------------------------------------------------ the inbox

def _eingang_pruefen(m) -> Dict:
    """What came through the inbox, if it has the form the app sends. Anyone can post there, since
    the lead's public key is in the repository; ValueError for everything else."""
    def text(d: Dict, *namen: str) -> bool:
        return all(isinstance(d.get(n), str) and d[n].strip() for n in namen)

    def text_oder_leer(d: Dict, *namen: str) -> bool:
        return all(d.get(n) is None or isinstance(d[n], str) for n in namen)

    if not isinstance(m, dict) or not text(m, "datum"):
        raise ValueError("kein Eintrag der App")
    if m.get("art") == "antrag":
        from pyrage import RecipientError, x25519
        a = m.get("antrag")
        if not isinstance(a, dict) or a.get("form") != fz.FORMULAR or not text(a, "kennung", "fingerabdruck", *fz.PFLICHT) \
                or not text_oder_leer(a, "land") or not isinstance(a.get("unterschrift") or {}, dict):
            raise ValueError("kein wazan-Antrag")
        bis = dt.date.fromisoformat(a["bis"])
        if a["bis"] != bis.isoformat() or not 2000 <= bis.year <= 2100:
            raise ValueError("bis")
        try:
            x25519.Recipient.from_str(a["kennung"].strip())
        except RecipientError as err:
            raise ValueError("kennung") from err
        return m
    if m.get("form") != fz.MELDUNG or m.get("art") not in fz.ARTEN or not isinstance(m.get("herkunft"), dict) \
            or not text_oder_leer(m, "poem_id", "werk_id", "notiz", "link") \
            or not all(m.get(n) is None or isinstance(m[n], int) for n in ("zeile", "wort")):
        raise ValueError("keine wazan-Meldung")
    return {**m, "status": "offen"}


def _beiseite(datei: Path, name: str) -> None:
    """Keep what cannot be read in unlesbar/, so that it does not hold up the rest of the inbox."""
    ziel = ordner() / "unlesbar" / name
    ziel.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(datei), str(ziel))
    _protokoll({"art": "eingang unlesbar", "datei": name})


def unlesbare() -> List[Path]:
    d = ordner() / "unlesbar"
    return sorted(d.glob("*")) if d.is_dir() else []


def eingang_einlesen(ordner_eingang: Path) -> List[Dict]:
    """Read the files fetched from the server inbox (scp -r server:…/eingang .): reports are decrypted
    into the encrypted record, scan parts are joined and decrypted into eingereicht/. The fetched
    files are deleted afterwards (delete them on the server too). What cannot be decrypted or does
    not have the app's form goes to unlesbar/."""
    from pyrage import DecryptError, decrypt_file
    if _admin(anlegen=False) is None:
        raise RuntimeError("Schlüssel der Projektleitung fehlt")
    neu = []
    alle = _lesen("meldungen", [])
    antr = _lesen("antraege", [])
    for f in sorted(Path(ordner_eingang).glob("*.age")):
        try:
            m = _eingang_pruefen(json.loads(_entschluesselt_lesen(f)))
        except (DecryptError, ValueError, RecursionError):
            _beiseite(f, f.name)
            continue
        if m.get("art") == "antrag":
            e = {"nr": max((x["nr"] for x in antr), default=0) + 1, "eingang": m.get("datum"),
                 "status": "offen", "antrag": m["antrag"]}
            antr.append(e)
            neu.append({"art": "antrag", **e})
        else:
            m["nr"] = max((x.get("nr", 0) for x in alle), default=0) + 1
            alle.append(m)
            neu.append(m)
        f.unlink()
    _schreiben("meldungen", alle)
    _schreiben("antraege", antr)
    for d in sorted((Path(ordner_eingang) / "scans").glob("*")) if (Path(ordner_eingang) / "scans").is_dir() else []:
        teile = sorted(d.glob("*.teil"))
        if not teile or len(teile) != int(teile[0].stem.split("-")[1]):
            continue  # not complete yet
        verschl = d / "ganz.age"
        with open(verschl, "wb") as aus:
            for t in teile:
                aus.write(t.read_bytes())
        ziel = ordner() / "eingereicht" / d.name
        ziel.parent.mkdir(parents=True, exist_ok=True)
        try:
            decrypt_file(str(verschl), str(ziel), [_admin(anlegen=False)])
        except DecryptError:
            ziel.unlink(missing_ok=True)
            _beiseite(verschl, f"{d.name}.age")
            shutil.rmtree(d)
            continue
        shutil.rmtree(d)
        _protokoll({"art": "scan eingegangen", "einreichung": d.name})
    return neu


def meldungen(status: Optional[str] = "offen") -> List[Dict]:
    return [m for m in _lesen("meldungen", []) if status is None or m.get("status") == status]


def entscheiden(nr: int, status: str, notiz: str = "", korpus_datei: Optional[Path] = None,
                heute: Optional[dt.date] = None) -> Dict:
    """Decide a report (geprüft = confirmed, verworfen = rejected). With korpus_datei the report is
    entered into the poem's uncertainty field there, with its status, so the internal list per volume
    holds it."""
    if status not in ("geprüft", "verworfen"):
        raise ValueError("status: geprüft oder verworfen")
    heute = (heute or dt.date.today()).isoformat()
    alle = _lesen("meldungen", [])
    m = next(x for x in alle if x.get("nr") == nr)
    m.update({"status": status, "geprueft": heute, "entscheid": notiz.strip()})
    _schreiben("meldungen", alle)
    if korpus_datei and m.get("poem_id"):
        k = json.loads(Path(korpus_datei).read_text(encoding="utf-8"))
        for p in k["poems"]:
            if p["id"] == m["poem_id"]:
                feld = p.setdefault("unsicherheiten", [])
                eintrag = {x: m.get(x) for x in ("zeile", "wort", "art", "notiz", "herkunft", "status", "datum", "geprueft")}
                feld[:] = [u for u in feld if not (u.get("herkunft") == m["herkunft"] and u.get("datum") == m["datum"]
                                                    and u.get("zeile") == m.get("zeile") and u.get("art") == m["art"])]
                feld.append(eintrag)
        tmp = Path(korpus_datei).with_suffix(".tmp")
        tmp.write_text(json.dumps(k, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(korpus_datei)
    _protokoll({"art": f"meldung {status}", "nr": nr})
    return m


# ------------------------------------------------- the server, from the lead's computer

SERVER_VORGABE = {"ssh": "netcup", "pfad": "/moritzschlenstedt.de/httpdocs/forschungsdaten", "scans": ""}
_MELDUNG_NAME = re.compile(r"^[0-9]{8}T[0-9]{6}-[0-9a-f]{12}\.age$")
_SCAN_NAME = re.compile(r"^[0-9a-f]{16}$")


def server() -> Dict:
    """Where the store lies, as the lead's computer reaches it: ssh host (alias from ~/.ssh/config),
    path of the folder forschungsdaten, local folder with the page images. Kept with the records,
    not in the repository."""
    f = ordner() / "server.json"
    eigen = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    return {**SERVER_VORGABE, **eigen}


def server_setzen(ssh: str, pfad: str, scans: str = "") -> None:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._@-]*", ssh) or not re.fullmatch(r"/[A-Za-z0-9._/-]+", pfad) or ".." in pfad:
        raise ValueError("ssh oder pfad ungültig")
    ordner().mkdir(parents=True, exist_ok=True)
    (ordner() / "server.json").write_text(
        json.dumps({"ssh": ssh, "pfad": pfad.rstrip("/"), "scans": scans}, ensure_ascii=False, indent=1), encoding="utf-8")


def _lauf(befehl: List[str], zeit: int = 600) -> str:
    """Run ssh/scp without a prompt; raises RuntimeError with the tool's own message."""
    import subprocess
    try:
        r = subprocess.run(befehl, capture_output=True, text=True, timeout=zeit)
    except (OSError, subprocess.TimeoutExpired) as err:
        raise RuntimeError(f"{befehl[0]}: {err}") from err
    if r.returncode != 0:
        raise RuntimeError(f"{befehl[0]}: {(r.stderr or r.stdout).strip()[:400]}")
    return r.stdout


def eingang_abholen() -> List[Dict]:
    """Fetch the inbox from the server, read it into the records and remove from the server exactly
    what was read. Scans that are not complete yet stay on the server for the next fetch."""
    s = server()
    ziel, fern = f"{s['ssh']}:{s['pfad']}/eingang/", f"{s['pfad']}/eingang"
    tmp = ordner() / "eingang-abholung"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    try:
        _lauf(["scp", "-q", "-r", "-o", "BatchMode=yes", ziel + ".", str(tmp)])
        geholt = [f.name for f in tmp.glob("*.age") if _MELDUNG_NAME.match(f.name)]
        scans_vorher = [d.name for d in (tmp / "scans").glob("*") if _SCAN_NAME.match(d.name)] if (tmp / "scans").is_dir() else []
        for f in tmp.glob("*.age"):
            if f.name not in geholt:
                f.unlink()  # not written by eingang.php
        neu = eingang_einlesen(tmp)
        fertig = [n for n in scans_vorher if not (tmp / "scans" / n).exists()]
        weg = [f"{fern}/{n}" for n in geholt] + [f"{fern}/scans/{n}" for n in fertig]
        for i in range(0, len(weg), 200):
            _lauf(["ssh", "-o", "BatchMode=yes", s["ssh"], "rm", "-rf", "--"] + weg[i:i + 200])
        _protokoll({"art": "eingang abgeholt", "eintraege": len(geholt), "scans": len(fertig)})
        return neu + [{"art": "scan", "einreichung": n} for n in fertig]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def ablage_ordner() -> Path:
    return ordner() / "ablage"


def ablage_hochladen(quelle: Optional[Path] = None) -> None:
    """Replace the store on the server by the built one; the inbox, eingang.php and .htaccess stay
    untouched. Needs only ssh and tar (the web host has no rsync): the new store is unpacked beside
    the old one and then moved into its place, so the server never serves a half-written store."""
    import subprocess
    s = server()
    quelle = (Path(quelle) if quelle else ablage_ordner()).resolve()  # absolute: never read as an option by tar
    if not (quelle / "forschungsdaten.json").exists():
        raise RuntimeError("Ablage noch nicht gebaut")
    teile = [n for n in ("texte", "seiten", "forschungsdaten.json") if (quelle / n).exists()]
    fern = (f"cd {s['pfad']} && rm -rf .neu .alt && mkdir .neu .alt && tar -xf - -C .neu"
            " && for n in texte seiten; do if [ -e $n ]; then mv $n .alt/; fi; done"
            " && for n in texte seiten; do if [ -e .neu/$n ]; then mv .neu/$n .; fi; done"
            " && mv .neu/forschungsdaten.json . && rm -rf .neu .alt")
    try:
        # macOS tar would add a hidden companion file (._name) for every file with extended attributes
        tar = subprocess.Popen(["tar", "--no-xattrs", "-C", str(quelle), "-cf", "-"] + teile, stdout=subprocess.PIPE,
                               env={**os.environ, "COPYFILE_DISABLE": "1"})
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", s["ssh"], fern], stdin=tar.stdout,
                           capture_output=True, text=True, timeout=3600)
        tar.stdout.close()
        if tar.wait(timeout=60) != 0:
            raise RuntimeError("tar: Ablage ließ sich nicht packen")
    except (OSError, subprocess.TimeoutExpired) as err:
        raise RuntimeError(f"ssh: {err}") from err
    if r.returncode != 0:
        raise RuntimeError(f"ssh: {(r.stderr or r.stdout).strip()[:400]}")
    _protokoll({"art": "ablage hochgeladen"})


def eingereichte_scans() -> List[Path]:
    d = ordner() / "eingereicht"
    return sorted(d.glob("*")) if d.is_dir() else []


def uebersicht(heute: Optional[dt.date] = None) -> Dict:
    return {"antraege": len(antraege()), "meldungen": len(meldungen()), "mitglieder": len(aktiv(heute)),
            "faellig": len(fristen(heute)), "scans": len(eingereichte_scans())}
