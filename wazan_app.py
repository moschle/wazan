#!/usr/bin/env python3
"""wazan in its own window.

Starts the local Streamlit server on a free port and shows it in a native window
(pywebview). Closing the window stops the server. Poem texts never leave this computer.

First start: creates .venv in the project folder and installs requirements.txt.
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


def einrichten():
    if not PY.exists():
        subprocess.check_call([sys.executable, "-m", "venv", str(VENV)])
    try:
        subprocess.check_call([str(PY), "-c", "import streamlit, webview, altair"],
                              stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        subprocess.check_call([str(PY), "-m", "pip", "install", "-q", "--upgrade", "pip"])
        subprocess.check_call([str(PY), "-m", "pip", "install", "-q", "-r", str(W / "requirements.txt")])


def freier_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main():
    if Path(sys.prefix).resolve() != VENV.resolve():
        einrichten()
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
