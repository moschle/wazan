#!/usr/bin/env python3
"""wazan in its own window.

Starts the local Streamlit server on a free port and shows it in a native window
(pywebview). Closing the window stops the server. Poem texts never leave this computer.

First start: creates .venv in the project folder and installs requirements.txt.
Every start: if this is a Git checkout on the branch main without local changes to tracked
files, it is brought up to the newest release first. WAZAN_KEIN_UPDATE=1 switches this off.
"""
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

W = Path(__file__).resolve().parent
VENV = W / ".venv"
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def git(*args):
    return subprocess.run(["git", "-C", str(W), *args], capture_output=True, text=True,
                          timeout=30, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})


def aktualisieren() -> bool:
    """Update to the newest release tag. True if requirements.txt changed."""
    if os.environ.get("WAZAN_KEIN_UPDATE") or not (W / ".git").exists():
        return False
    try:
        if git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip() != "main":
            return False
        if git("fetch", "--quiet", "--tags", "origin", "main").returncode:
            return False  # offline or no remote
        neu = git("describe", "--tags", "--abbrev=0", "origin/main").stdout.strip()
        alt = git("describe", "--tags", "--abbrev=0", "HEAD").stdout.strip()
        if not neu or neu == alt or git("merge-base", "--is-ancestor", "HEAD", neu).returncode:
            return False  # up to date, or local commits beyond the release
        if git("status", "--porcelain", "--untracked-files=no").stdout.strip():
            print(f"wazan {neu} is available; not updated because tracked files were changed here.")
            return False
        req = (W / "requirements.txt").read_bytes()
        if git("merge", "--ff-only", "--quiet", neu).returncode:
            return False
        print(f"wazan updated from {alt or 'an earlier version'} to {neu}.")
        return (W / "requirements.txt").read_bytes() != req
    except (OSError, subprocess.SubprocessError):
        return False


def einrichten(neue_pakete: bool = False):
    if not PY.exists():
        subprocess.check_call([sys.executable, "-m", "venv", str(VENV)])
    try:
        subprocess.check_call([str(PY), "-c", "import streamlit, webview, altair"],
                              stderr=subprocess.DEVNULL)
        if neue_pakete:
            raise subprocess.CalledProcessError(1, "requirements.txt changed")
    except subprocess.CalledProcessError:
        subprocess.check_call([str(PY), "-m", "pip", "install", "-q", "--upgrade", "pip"])
        subprocess.check_call([str(PY), "-m", "pip", "install", "-q", "-r", str(W / "requirements.txt")])


def freier_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main():
    if Path(sys.prefix).resolve() != VENV.resolve():
        einrichten(aktualisieren())
        os.execv(str(PY), [str(PY), __file__, *sys.argv[1:]])
    import webview
    port = freier_port()
    server = subprocess.Popen(
        [str(PY), "-m", "streamlit", "run", str(W / "app.py"), "--server.headless=true",
         f"--server.port={port}", "--server.address=127.0.0.1", "--browser.gatherUsageStats=false"],
        cwd=str(W))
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
            webview.start(icon=str(W / "assets" / "wazan_1024.png"))
        except TypeError:  # pywebview < 5.3 has no icon argument
            webview.start()
    finally:
        server.terminate()


if __name__ == "__main__":
    main()
