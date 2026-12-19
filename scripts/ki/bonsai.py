#!/usr/bin/env python3
"""Lokale KI für wazan („Bonsai“): Modell laden, Server starten, prüfen. Alles optional.

    python3 scripts/ki/bonsai.py laden      Modell holen (3,4 GB) und Prüfsummen vergleichen
    python3 scripts/ki/bonsai.py starten    Server mit diesem Modell starten (Port 8080)
    python3 scripts/ki/bonsai.py pruefen    antwortet ein Server, und mit welchem Modell?

Läuft unter WAZAN_KI_URL (Standard http://127.0.0.1:8080) schon ein llama.cpp-Server, etwa die
eigene Bonsai-App mit einem stärkeren Bildmodell, nutzt wazan diesen; dann ist hier nichts zu tun.

Modell: Qwen3-VL 4B Instruct (Apache 2.0), GGUF mit 4-Bit-Gewichten samt Bildteil. Die Dateien
liegen nicht im Repository. Sie kommen aus dem öffentlichen Modellpaket `ai/qwen3-vl` auf Docker Hub
und landen in ~/.wazan/ki (WAZAN_KI_ORDNER). Der Server ist `llama-server` aus llama.cpp:
WAZAN_LLAMA_SERVER nennt das Programm, sonst wird ~/Bonsai-demo/bin/*/llama-server oder
`llama-server` im Suchpfad genommen.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "src"))
from wazan import ki  # noqa: E402

REGISTER = "https://registry-1.docker.io/v2/ai/qwen3-vl"
ANMELDUNG = "https://auth.docker.io/token?service=registry.docker.io&scope=repository:ai/qwen3-vl:pull"
MODELLNAME = "Qwen3-VL-4B-Instruct-UD-Q4_K_XL"
# Datei -> (SHA-256, Bytes); mit genau diesen Dateien wurde gemessen (scripts/ki/README.md)
DATEIEN = {
    f"{MODELLNAME}.gguf": ("a5563711a524defc06d67438a497ce4ba9a0fb126f28456a9f207e2ad104eb75", 2546342176),
    "mmproj-Qwen3-VL-4B-Instruct.gguf": ("1b9f4e92f0fbda14d7d7b58baed86039b8a980fe503d9d6a9393f25c0028f1fc", 836180640),
    "LICENSE-Qwen3-VL.txt": ("609e2cb599f84aaa41d8ef29d8fdb04d164fab22e8d9292ca34a599d0f56a338", 12624),
}
KONTEXT = 8192


def ordner():
    return Path(os.environ.get("WAZAN_KI_ORDNER") or Path.home() / ".wazan" / "ki").expanduser()


def summe(datei):
    h = hashlib.sha256()
    with open(datei, "rb") as f:
        for stueck in iter(lambda: f.read(1 << 22), b""):
            h.update(stueck)
    return h.hexdigest()


def vollstaendig(name):
    d = ordner() / name
    return d.exists() and d.stat().st_size == DATEIEN[name][1]


def laden():
    ziel = ordner()
    ziel.mkdir(parents=True, exist_ok=True)
    marke = None
    for name, (sha, groesse) in DATEIEN.items():
        d = ziel / name
        if vollstaendig(name) and summe(d) == sha:
            print(f"vorhanden und geprüft: {d}")
            continue
        if marke is None:
            with urllib.request.urlopen(ANMELDUNG, timeout=30) as r:
                marke = json.load(r)["token"]
        print(f"lade {name} ({groesse / 1e9:.2f} GB) ...", flush=True)
        teil = d.with_suffix(d.suffix + ".teil")
        req = urllib.request.Request(f"{REGISTER}/blobs/sha256:{sha}", headers={"Authorization": f"Bearer {marke}"})
        h, geladen, zuletzt = hashlib.sha256(), 0, time.time()
        with urllib.request.urlopen(req, timeout=60) as r, open(teil, "wb") as f:
            for stueck in iter(lambda: r.read(1 << 22), b""):
                f.write(stueck)
                h.update(stueck)
                geladen += len(stueck)
                if time.time() - zuletzt > 15:
                    print(f"  {geladen / groesse:.0%}", flush=True)
                    zuletzt = time.time()
        if h.hexdigest() != sha:
            teil.unlink()
            raise SystemExit(f"Prüfsumme von {name} stimmt nicht; Datei verworfen. Bitte erneut laden.")
        teil.replace(d)
        print(f"geprüft: {d}")


def server_programm():
    eigen = os.environ.get("WAZAN_LLAMA_SERVER")
    if eigen:
        return eigen
    for p in sorted((Path.home() / "Bonsai-demo" / "bin").glob("*/llama-server*")):
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
    return shutil.which("llama-server")


def starten():
    modell = ki.erreichbar()
    if modell:
        print(f"Es läuft schon ein Server unter {ki.adresse()} (Modell {modell}); wazan nutzt diesen.")
        return
    schema, _, rest = ki.adresse().partition("://")
    host, _, port = rest.partition(":")
    if schema != "http" or host not in ("127.0.0.1", "localhost"):
        raise SystemExit(f"Unter {ki.adresse()} antwortet kein Server. `starten` startet nur einen lokalen "
                         "Server (http://127.0.0.1:PORT); einen entfernten bitte dort starten.")
    if any(not vollstaendig(n) for n in DATEIEN):
        raise SystemExit("Modell fehlt: python3 scripts/ki/bonsai.py laden")
    print("prüfe die Modelldateien ...", flush=True)
    for name, (sha, _) in DATEIEN.items():
        if summe(ordner() / name) != sha:
            raise SystemExit(f"Prüfsumme von {name} stimmt nicht: python3 scripts/ki/bonsai.py laden")
    programm = server_programm()
    if not programm:
        raise SystemExit("llama-server nicht gefunden. Installieren (https://github.com/ggml-org/llama.cpp, "
                         "macOS: brew install llama.cpp, Windows: winget install llama.cpp) oder "
                         "WAZAN_LLAMA_SERVER auf das Programm setzen.")
    namen = list(DATEIEN)
    befehl = [programm, "-m", str(ordner() / namen[0]), "--mmproj", str(ordner() / namen[1]),
              "--host", host, "--port", port or "80", "-c", str(KONTEXT), "--temp", "0", "--alias", MODELLNAME]
    protokoll = ordner() / "server.log"
    print("starte:", " ".join(befehl), f"\nProtokoll: {protokoll}", flush=True)
    with open(protokoll, "ab") as log:
        prozess = subprocess.Popen(befehl, stdout=log, stderr=log, start_new_session=True)
    for _ in range(120):
        if ki.erreichbar():
            print(f"Server bereit unter {ki.adresse()} (Prozess {prozess.pid}). Beenden: Prozess {prozess.pid} beenden.")
            return
        if prozess.poll() is not None:
            raise SystemExit(f"Server hat sich beendet, siehe {protokoll}")
        time.sleep(1)
    raise SystemExit(f"Server antwortet nach zwei Minuten nicht, siehe {protokoll}")


def pruefen():
    modell = ki.erreichbar()
    print(f"Server unter {ki.adresse()}: " + (f"Modell {modell}" if modell else "antwortet nicht"))
    for name in DATEIEN:
        print(f"  {name}: {'vorhanden (Größe stimmt; Prüfsumme prüfen laden und starten)' if vollstaendig(name) else 'fehlt'} "
              f"({ordner()})")
    return 0 if modell else 1


if __name__ == "__main__":
    befehle = {"laden": laden, "starten": starten, "pruefen": pruefen}
    if len(sys.argv) != 2 or sys.argv[1] not in befehle:
        raise SystemExit(__doc__)
    sys.exit(befehle[sys.argv[1]]() or 0)
