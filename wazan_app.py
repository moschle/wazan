#!/usr/bin/env python3
"""wazan in its own window.

Starts the local Streamlit server on a free port and shows it in a native window
(pywebview). Closing the window stops the server. Poem texts never leave this computer.

First start: creates .venv in the project folder and installs requirements.txt.
Every start: if this is a Git checkout on the branch main without local changes to tracked
files and a newer published release exists, the app offers it in the sidebar; nothing changes
until the user confirms, and only the confirmed release is applied; wazan then has to be restarted (never over a local file). WAZAN_UPDATE=1 applies it on start without
asking (the behaviour of 2.1.1 and 2.1.2); WAZAN_KEIN_UPDATE=1 switches the check off. Packages are
reinstalled when requirements.txt changed. Corrections to the public data (commits on main that
change nothing but data) are applied on every start without a question; releases are for changes
to the app.

On Windows the installer (windows/wazan.iss) puts Python, Git and, if chosen, Tesseract and Poppler
beside this folder; they are found there without being on PATH. Started with pythonw.exe (the
start menu entry), no console window opens and the output goes to wazan.log in %LOCALAPPDATA%/wazan.
"""
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

W = Path(__file__).resolve().parent
VENV = W / ".venv"
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
WINDOWS = os.name == "nt"
# started without a console (pythonw.exe): no child process may open a console window either
FENSTERLOS = WINDOWS and Path(sys.executable).name.lower() == "pythonw.exe"
STILL = {"creationflags": subprocess.CREATE_NO_WINDOW} if FENSTERLOS else {}
BEIGABEN = W.parent  # on Windows: the installation folder with python/, git/ and ocr/


def git_programm() -> str:
    """git on PATH, else the MinGit the Windows installer ships beside the app folder."""
    mitgeliefert = BEIGABEN / "git" / "cmd" / "git.exe"
    return os.environ.get("WAZAN_GIT") or shutil.which("git") or (str(mitgeliefert) if mitgeliefert.exists() else "git")


def umgebung_einrichten():
    """Windows only: UTF-8 everywhere (files would be read as cp1252 otherwise) and the OCR tools of the
    Windows installer, if it installed them."""
    if not WINDOWS:
        return
    os.environ.setdefault("PYTHONUTF8", "1")
    ocr = BEIGABEN / "ocr"
    if (ocr / "bin" / "tesseract.exe").exists():
        os.environ["PATH"] = str(ocr / "bin") + os.pathsep + os.environ.get("PATH", "")
        os.environ.setdefault("TESSDATA_PREFIX", str(ocr / "tessdata"))


def protokoll_umleiten():
    """pythonw.exe has no stdout/stderr: write them to a log file instead of losing them."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    ordner = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "wazan"
    ordner.mkdir(parents=True, exist_ok=True)
    log = open(ordner / "wazan.log", "a", encoding="utf-8", buffering=1)  # noqa: SIM115 (open for the whole run)
    sys.stdout = sys.stdout or log
    sys.stderr = sys.stderr or log
    # child processes (pip, the server) have no handles of their own either: give them the log
    AUSGABE.update(stdout=log, stderr=subprocess.STDOUT)


AUSGABE = {}  # stdout/stderr for child processes whose output is not captured (only without a console)


RELEASES = "https://api.github.com/repos/moschle/wazan/releases/latest"
MARKE = VENV / ".wazan-requirements"  # fingerprint of the last successful installation


def git(*args, timeout: int = 10):
    return subprocess.run([git_programm(), "-C", str(W), *args], capture_output=True, text=True,
                          timeout=timeout, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}, **STILL)


def neuestes_release() -> str:
    """Tag of the newest published release (no prereleases) on GitHub, or ''."""
    try:
        anfrage = urllib.request.Request(RELEASES, headers={"Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(anfrage, timeout=5) as antwort:  # nosemgrep  (fixed https address)
            return str(json.load(antwort).get("tag_name", ""))
    except Exception:
        return ""


ZIEL = ""  # commit of the release found by the last call (offered to the user together with its tag)


def aktualisieren(nur_pruefen: bool = False, nur_tag: str = "", nur_commit: str = "") -> str:
    """Fast-forward a clean checkout on main to the newest published release.

    nur_pruefen=True changes nothing in the checkout and only returns the tag that would be applied.
    nur_tag: apply only this release (the one the user confirmed); if a different one is now the
    newest, nothing is applied. nur_commit: apply only if the tag still points to this commit.
    Returns the tag applied (or applicable), else ''; its commit is left in ZIEL."""
    global ZIEL
    ZIEL = ""
    if os.environ.get("WAZAN_KEIN_UPDATE") or not (W / ".git").exists():
        return ""
    try:
        if git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip() != "main":
            return ""
        tag = neuestes_release()
        if not tag:
            return ""  # offline, or no published release
        if nur_tag and tag != nur_tag:
            return ""  # a newer release appeared after the offer: ask again on the next start
        if nur_tag and not nur_commit:
            return ""  # a confirmed update needs the commit that was offered with the tag
        # into refs of this run only (local tags, origin/main and FETCH_HEAD stay as they are)
        eigen = f"refs/wazan/{os.getpid()}"
        try:
            if git("fetch", "--quiet", "--no-tags", "--no-write-fetch-head", "--refmap=", "origin",
                   f"+main:{eigen}/main", f"+refs/tags/{tag}:{eigen}/release", timeout=30).returncode:
                return ""
            ziel = git("rev-parse", "--verify", f"{eigen}/release^{{commit}}").stdout.strip()
            auf_main = ziel and not git("merge-base", "--is-ancestor", ziel, f"{eigen}/main").returncode
        finally:
            for ref in ("main", "release"):
                git("update-ref", "-d", f"{eigen}/{ref}")
        if not ziel or (nur_commit and ziel != nur_commit):
            return ""  # the tag was moved after the offer
        if not auf_main:
            return ""  # the release is not on main of origin
        if git("rev-parse", "HEAD").stdout == git("rev-parse", ziel).stdout:
            return ""  # up to date
        if git("merge-base", "--is-ancestor", "HEAD", ziel).returncode:
            return ""  # local commits beyond the release: leave the checkout alone
        if git("status", "--porcelain", "--untracked-files=no").stdout.strip():
            print(f"wazan {tag} is available; not updated because tracked files were changed here.")
            return ""
        ZIEL = ziel
        if nur_pruefen:
            return tag
        if git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip() != "main":
            return ""  # branch switched meanwhile
        ergebnis = git("merge", "--ff-only", "--no-overwrite-ignore", "--quiet", ziel, timeout=60)
        if ergebnis.returncode:
            print(f"wazan {tag} is available but was not applied: {ergebnis.stderr.strip()}")
            return ""
        print(f"wazan updated to {tag}.")
        return tag
    except (OSError, subprocess.SubprocessError):
        return ""


# what a data update may touch: computed public data and the texts about them, no code
DATENPFADE = ("data/", "docs/daten.json", "tajik_corpus/exports/", "README.md", "paper.md",
              "CITATION.cff", ".zenodo.json")


def nur_daten(datei: str) -> bool:
    return any(datei.startswith(pfad) if pfad.endswith("/") else datei == pfad for pfad in DATENPFADE)


def daten_nachziehen() -> int:
    """Fast-forward along main of origin as far as the commits change nothing but data.

    Releases carry changes to the app; the public data (numbers, word index, public-domain texts)
    are corrected in between and reach every installation this way, without a release and without
    a question. Only commits that touch DATENPFADE alone are applied, in their order on main; the
    first commit that changes anything else ends it (that one waits for its release). Same
    conditions as the release update: branch main, no local change to tracked files, never over a
    local file. Returns the number of commits applied."""
    if os.environ.get("WAZAN_KEIN_UPDATE") or not (W / ".git").exists():
        return 0
    eigen = f"refs/wazan/{os.getpid()}/daten"
    try:
        if git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip() != "main":
            return 0
        if git("status", "--porcelain", "--untracked-files=no").stdout.strip():
            return 0
        try:
            if git("fetch", "--quiet", "--no-tags", "--no-write-fetch-head", "--refmap=", "origin",
                   f"+main:{eigen}", timeout=120).returncode:
                return 0
            if git("merge-base", "--is-ancestor", "HEAD", eigen).returncode:
                return 0  # local commits, or a checkout that is not on main of origin
            folge = git("rev-list", "--first-parent", "--reverse", f"HEAD..{eigen}").stdout.split()
            ziel, zahl = "", 0
            for commit in folge:
                geaendert = git("diff", "--name-only", "-z", "--no-renames", f"{commit}^", commit)
                dateien = [d for d in geaendert.stdout.split("\0") if d]
                if geaendert.returncode or not dateien or not all(nur_daten(d) for d in dateien):
                    break
                ziel, zahl = commit, zahl + 1
        finally:
            git("update-ref", "-d", eigen)
        if not ziel:
            return 0
        ergebnis = git("merge", "--ff-only", "--no-overwrite-ignore", "--quiet", ziel, timeout=120)
        if ergebnis.returncode:
            print(f"wazan: newer data were not applied: {ergebnis.stderr.strip()}")
            return 0
        print(f"wazan: data updated ({zahl} commit{'s' if zahl != 1 else ''} from main).")
        return zahl
    except (OSError, subprocess.SubprocessError):
        return 0


def einrichten(nur_beigaben: bool = False):
    """Create .venv and install requirements.txt whenever it differs from the last successful installation.

    The wheels the Windows installer puts beside the app folder (pakete/) are used first;
    nur_beigaben=True (the installer itself) uses only them and fetches nothing from the internet."""
    if not PY.exists():
        subprocess.check_call([sys.executable, "-m", "venv", str(VENV)], **STILL, **AUSGABE)
    pakete = BEIGABEN / "pakete"
    quelle = ["--find-links", str(pakete)] if WINDOWS and pakete.is_dir() else []
    if nur_beigaben:
        quelle = ["--no-index", *quelle]
    stand = hashlib.sha256((W / "requirements.txt").read_bytes()).hexdigest()
    try:
        bereit = MARKE.read_text().strip() == stand
    except OSError:
        bereit = False
    if bereit and subprocess.run([str(PY), "-c", "import streamlit, webview, altair"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **STILL).returncode == 0:
        return
    anforderungen = str(W / "requirements.txt")
    if subprocess.run([str(PY), "-m", "pip", "install", "-q", *quelle, "-r", anforderungen], **STILL, **AUSGABE).returncode:
        # offline? go on only if everything in requirements.txt is already installed
        beigaben = [x for x in quelle if x != "--no-index"]  # the bundled wheels, if any
        vorhanden = subprocess.run([str(PY), "-m", "pip", "install", "-q", "--no-index", *beigaben, "-r", anforderungen],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **STILL).returncode == 0
        if not vorhanden or subprocess.run([str(PY), "-c", "import streamlit, webview, altair, openpyxl"],
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **STILL).returncode:
            raise SystemExit("wazan: the packages in requirements.txt could not be installed (see above).")
        print("wazan: packages could not be updated (see above); starting with the installed ones.")
    MARKE.write_text(stand)  # only once every package is installed


def freier_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main():
    protokoll_umleiten()
    umgebung_einrichten()
    if "--nur-einrichten" in sys.argv:  # the Windows installer: set up .venv from its wheels, then stop
        einrichten(nur_beigaben=True)
        return
    if not (os.environ.get("WAZAN_BEREIT") and Path(sys.prefix).resolve() == VENV.resolve()):
        if os.environ.get("WAZAN_UPDATE") == "1":
            aktualisieren()
        else:
            os.environ["WAZAN_NEUES_RELEASE"] = aktualisieren(nur_pruefen=True)
            os.environ["WAZAN_NEUES_COMMIT"] = ZIEL
        daten_nachziehen()
        einrichten()
        os.environ["WAZAN_BEREIT"] = "1"
        if WINDOWS:
            # os.execv does not quote arguments on Windows (paths with spaces break); start the
            # app's Python as a child instead, windowless if this one is (wazan_app.py takes no
            # arguments there, so none are passed on)
            ziel = PY.with_name("pythonw.exe") if FENSTERLOS else PY
            sys.exit(subprocess.call([str(ziel), __file__], **STILL, **AUSGABE))
        os.execv(str(PY), [str(PY), __file__, *sys.argv[1:]])
    import webview
    port = freier_port()
    server = subprocess.Popen(
        [str(PY), "-m", "streamlit", "run", str(W / "app.py"), "--server.headless=true",
         f"--server.port={port}", "--server.address=127.0.0.1", "--browser.gatherUsageStats=false"],
        cwd=str(W), **STILL, **AUSGABE)
    url = f"http://127.0.0.1:{port}"
    for _ in range(120):
        try:
            urllib.request.urlopen(url, timeout=1)  # nosemgrep  (fixed local address of the app's own server)
            break
        except Exception:
            time.sleep(0.5)
    try:
        webview.create_window("wazan", url, width=1280, height=860, min_size=(900, 600))
        try:
            # Windows: only Edge WebView2; the old Internet Explorer engine cannot show Streamlit,
            # so without WebView2 the app opens in the browser (below)
            webview.start(icon=str(W / "assets" / "wazan_1024.png"), **({"gui": "edgechromium"} if WINDOWS else {}))
        except TypeError:  # pywebview < 5.3 has no icon argument
            webview.start()
    except Exception as fehler:  # no GTK/Qt (Linux without GUI libraries): use the browser
        import webbrowser
        print(f"wazan: no window available ({fehler}); opening {url} in the browser. Ctrl+C stops wazan.")
        if not webbrowser.open(url):
            print(f"wazan: no browser found either. Open {url} by hand.")
        try:
            server.wait()
        except KeyboardInterrupt:
            print("wazan stopped.")  # Ctrl+C is the way to end wazan in the browser; finally stops the server
    finally:
        server.terminate()


if __name__ == "__main__":
    main()
