"""Sicherungen des Korpus: komprimiert ablegen, prüfen, lesen, zurückspielen.

corpus.json ist mehrere hundert MB groß und wird vor jedem Eingriff gesichert. Komprimiert braucht eine
Sicherung etwa ein Zwanzigstel des Platzes. Abgelegt wird sie neben dem Korpus als
corpus_vor_<anlass>_<datum>.json.zst; ohne Zstandard (Python vor 3.14) als .json.gz. Jede Sicherung wird
nach dem Schreiben entpackt und mit dem Original verglichen, erst dann bekommt sie ihren Namen.

Aufruf, im Projektordner:
  PYTHONPATH=src python -m wazan.sicherung anlegen ANLASS          sichert das Korpus
  PYTHONPATH=src python -m wazan.sicherung liste                   zeigt die Sicherungen
  PYTHONPATH=src python -m wazan.sicherung entpacken NAME ZIEL     schreibt eine Sicherung als JSON nach ZIEL
  PYTHONPATH=src python -m wazan.sicherung zurueck NAME            prüft nur, was zurückgespielt würde
  PYTHONPATH=src python -m wazan.sicherung zurueck NAME --ausfuehren
                                                                   sichert den jetzigen Stand und spielt zurück
Mit --korpus DATEI für ein anderes Korpus als tajik_corpus/corpus/corpus.json.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import sys
import zlib
from datetime import date
from pathlib import Path
from typing import IO, List, Optional

try:
    from compression import zstd
except ImportError:  # Python vor 3.14
    zstd = None

ROOT = Path(__file__).resolve().parents[2]
KORPUS = ROOT / "tajik_corpus" / "corpus" / "corpus.json"
ENDUNGEN = (".json", ".json.zst", ".json.gz")
BLOCK = 1 << 20
# womit ein beschädigtes Archiv beim Entpacken auffällt
BESCHAEDIGT = (EOFError, zlib.error) + ((zstd.ZstdError,) if zstd else ())


def _schreiber(pfad: Path) -> IO[bytes]:
    if pfad.name.removesuffix(".teil").endswith(".zst"):
        p = zstd.CompressionParameter
        return zstd.open(pfad, "wb", options={p.compression_level: 10, p.window_log: 27,
                                              p.enable_long_distance_matching: 1, p.checksum_flag: 1})
    return gzip.open(pfad, "wb", compresslevel=6)


def oeffnen(pfad: str | Path) -> IO[bytes]:
    """Eine Sicherung zum Lesen öffnen, komprimiert oder nicht. Erkannt wird sie am Inhalt, nicht am Namen."""
    pfad = Path(pfad)
    with open(pfad, "rb") as f:
        anfang = f.read(4)
    if anfang == b"\x28\xb5\x2f\xfd":
        if zstd is None:
            raise RuntimeError(f"{pfad.name} ist mit Zstandard gepackt, das braucht Python ab 3.14. "
                               f"Sonst vorher entpacken: zstd -d --long=27 {pfad.name}")
        return zstd.open(pfad, "rb")
    if anfang[:2] == b"\x1f\x8b":
        return gzip.open(pfad, "rb")
    return open(pfad, "rb")


def lesen(pfad: str | Path) -> dict:
    """Ein Korpus aus einer Sicherung lesen, ohne es auf die Platte zu entpacken."""
    with oeffnen(pfad) as f:
        return json.load(f)


def _kopieren(quelle: IO[bytes], ziel: Optional[IO[bytes]] = None) -> str:
    """Kopiert blockweise (ohne ziel nur lesen) und gibt die Prüfsumme des Inhalts zurück."""
    h = hashlib.sha256()
    while block := quelle.read(BLOCK):
        h.update(block)
        if ziel is not None:
            ziel.write(block)
    return h.hexdigest()


def _stand(pfad: Path) -> tuple:
    s = pfad.stat()
    return s.st_size, s.st_mtime_ns, s.st_ino


def _frei(ordner: Path, stamm: str) -> str:
    """Ein Name, den es in keiner Endung schon gibt: eine Sicherung überschreibt nie eine andere."""
    name, n = stamm, 1
    while any((ordner / (name + e)).exists() for e in ENDUNGEN):
        n += 1
        name = f"{stamm}_{n}"
    return name


def sichern(korpus: str | Path, anlass: str, zeit: Optional[str] = None) -> Path:
    """Sichert korpus komprimiert daneben und gibt den Pfad zurück. Bricht mit einer Ausnahme ab, wenn die
    Sicherung nicht dem Original gleicht oder sich das Original währenddessen geändert hat."""
    korpus = Path(korpus)
    if not re.fullmatch(r"[\w-]+", anlass):
        raise ValueError(f"Anlass nur aus Buchstaben, Ziffern, _ und -: {anlass!r}")
    name = _frei(korpus.parent, f"corpus_vor_{anlass}_{zeit or date.today().isoformat()}")
    ziel = korpus.with_name(name + (".json.zst" if zstd else ".json.gz"))
    teil = ziel.with_name(ziel.name + ".teil")
    vorher = _stand(korpus)
    try:
        with open(korpus, "rb") as q, _schreiber(teil) as z:
            summe = _kopieren(q, z)
        with oeffnen(teil) as f:
            if _kopieren(f) != summe:
                raise RuntimeError(f"Sicherung {ziel.name} gleicht dem Original nicht, sie wurde verworfen")
        if _stand(korpus) != vorher:
            raise RuntimeError(f"{korpus.name} hat sich beim Sichern geändert, die Sicherung wurde verworfen")
        os.utime(teil, ns=(vorher[1], vorher[1]))
        os.replace(teil, ziel)
    finally:
        teil.unlink(missing_ok=True)
    return ziel


def finden(name: str, ordner: Path) -> Path:
    """Die Sicherung zu einem Namen, auch wenn sie inzwischen komprimiert ist: ein in Notizen genanntes
    corpus_vor_X.json findet corpus_vor_X.json.zst. Nur Namen aus dem Ordner, keine Pfade."""
    stamm = re.sub(r"\.json(\.zst|\.gz)?$", "", name)
    vorhanden = {e.name: e for e in Path(ordner).iterdir() if e.is_file()}
    for kandidat in (name, *(stamm + e for e in ENDUNGEN)):
        if kandidat in vorhanden:
            return vorhanden[kandidat]
    raise FileNotFoundError(f"{name} gibt es in {ordner} nicht")


def liste(ordner: Path) -> List[Path]:
    return sorted((p for p in Path(ordner).glob("corpus_vor_*") if p.name.endswith(ENDUNGEN)),
                  key=lambda p: (p.stat().st_mtime, p.name))


def entpacken(sicherung: Path, ziel: Path) -> Path:
    """Schreibt die Sicherung als JSON nach ziel. Eine vorhandene Datei bleibt unberührt."""
    ziel = Path(ziel)
    if ziel.exists():
        raise FileExistsError(f"{ziel} gibt es schon")
    teil = ziel.with_name(ziel.name + ".teil")
    try:
        with oeffnen(sicherung) as q, open(teil, "wb") as z:
            _kopieren(q, z)
        os.replace(teil, ziel)
    finally:
        teil.unlink(missing_ok=True)
    return ziel


def zurueckspielen(sicherung: Path, korpus: Path) -> Optional[Path]:
    """Ersetzt korpus durch die Sicherung. Der jetzige Stand wird vorher selbst gesichert (Rückgabe: dessen
    Sicherung). Ersetzt wird erst, wenn die Sicherung vollständig entpackt und als Korpus lesbar ist."""
    korpus = Path(korpus)
    teil = korpus.with_name(korpus.name + ".zurueck")
    teil.unlink(missing_ok=True)
    try:
        entpacken(sicherung, teil)
        if "poems" not in lesen(teil):
            raise ValueError(f"{Path(sicherung).name} ist kein Korpus")
        jetzt = sichern(korpus, "zurueckspielen") if korpus.exists() else None
        os.replace(teil, korpus)
    finally:
        teil.unlink(missing_ok=True)
    return jetzt


def main(argv: Optional[List[str]] = None) -> int:
    a = argparse.ArgumentParser(prog="python -m wazan.sicherung", description="Sicherungen des Korpus")
    a.add_argument("--korpus", type=Path, default=KORPUS)
    u = a.add_subparsers(dest="befehl", required=True)
    u.add_parser("anlegen").add_argument("anlass")
    u.add_parser("liste")
    e = u.add_parser("entpacken")
    e.add_argument("name")
    e.add_argument("ziel", type=Path)
    z = u.add_parser("zurueck")
    z.add_argument("name")
    z.add_argument("--ausfuehren", action="store_true")
    o = a.parse_args(argv)
    ordner = o.korpus.parent
    try:
        if o.befehl == "anlegen":
            s = sichern(o.korpus, o.anlass)
            print(f"gesichert: {s.name} ({s.stat().st_size / 1e6:.0f} statt {o.korpus.stat().st_size / 1e6:.0f} MB)")
        elif o.befehl == "liste":
            for p in liste(ordner):
                print(f"{date.fromtimestamp(p.stat().st_mtime)}  {p.stat().st_size / 1e6:7.0f} MB  {p.name}")
        elif o.befehl == "entpacken":
            print("geschrieben:", entpacken(finden(o.name, ordner), o.ziel))
        else:
            s = finden(o.name, ordner)
            if not o.ausfuehren:
                print(f"{s.name}: {len(lesen(s)['poems'])} Gedichte, lesbar. Zurückspielen mit --ausfuehren")
                return 0
            jetzt = zurueckspielen(s, o.korpus)
            print(f"zurückgespielt: {s.name}; voriger Stand: {jetzt.name if jetzt else 'keiner'}")
    except (OSError, ValueError, KeyError, RuntimeError, *BESCHAEDIGT) as f:
        print(f"Fehler: {f}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
