"""Optional local model ("Bonsai") for work on page images: one interface for the whole project.

The model never supplies wording to the corpus. seite_lesen is the one call that returns text: a script holds
it against the corpus to find printed rows without a counterpart, and the text goes nowhere else. Otherwise it is shown an image together with numbered lines or numbered
candidate readings and answers with numbers only, forced by a JSON schema:

    seite_ordnen(bild, zeilen)        page type, poem starts, table-of-contents entries (line numbers)
    lesart_waehlen(bild, kandidaten)  number of the candidate reading the image shows, or None
    seite_lesen(bild)                 the rows of a page as the model reads them: only to compare with the corpus

Wording stays with the text recognition (Tesseract tgk) or the PDF text layer. Every answer carries
its check type (model name and prompt hash), so a result can always be traced to model and prompt.

The model runs in a llama.cpp server with an OpenAI-style interface (WAZAN_KI_URL, default
http://127.0.0.1:8080; scripts/ki/bonsai.py fetches the model and starts the server). Nothing here
is needed for the analysis itself; without a server every call raises KiNichtErreichbar.
"""
from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

PROMPTS = Path(__file__).with_name("ki_prompts")
SEITENARTEN = ["umschlag", "leer", "titelei", "impressum", "vorwort_nachwort", "inhaltsverzeichnis",
               "bild", "gedicht", "anmerkungen", "prosa", "sonstiges"]
BILDKANTE = 1024          # longest edge sent to the model, in pixels
VORSEITE_ZEILEN = 3       # lines of the previous page given as context


class KiNichtErreichbar(RuntimeError):
    """No model server answers at the configured address."""


def adresse(url=None):
    return (url or os.environ.get("WAZAN_KI_URL") or "http://127.0.0.1:8080").rstrip("/")


def _anfrage(url, daten=None, zeit=1800):
    """One HTTP request to the local server; only http(s) addresses are accepted."""
    if not url.startswith(("http://", "https://")):
        raise ValueError(f"WAZAN_KI_URL must be an http(s) address: {url}")
    req = urllib.request.Request(url, data=json.dumps(daten).encode() if daten is not None else None,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=zeit) as r:  # noqa: S310  (scheme checked above)
            return json.load(r)
    except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
        raise KiNichtErreichbar(f"{url}: {e}") from e


def erreichbar(url=None):
    """Name of the model the server has loaded, or None if no server answers."""
    try:
        d = _anfrage(adresse(url) + "/v1/models", zeit=3)
    except (KiNichtErreichbar, ValueError):
        return None
    namen = [m.get("id", "") for m in d.get("data", [])]
    return Path(namen[0]).name if namen and namen[0] else "unbekannt"


def prompt(name):
    """Text and short hash of a versioned prompt (src/wazan/ki_prompts/<name>.md)."""
    text = (PROMPTS / f"{name}.md").read_text(encoding="utf-8").strip()
    return text, hashlib.sha256(text.encode()).hexdigest()[:12]


def pruefart(name, modell):
    return f"lokale KI ({modell}, Prompt {name} {prompt(name)[1]})"


def _bild_url(bild, kante=BILDKANTE):
    """Path, bytes or PIL image -> data URL of a grey PNG, longest edge at most `kante`."""
    from PIL import Image
    if isinstance(bild, (str, Path)):
        im = Image.open(bild)
    elif isinstance(bild, (bytes, bytearray)):
        im = Image.open(io.BytesIO(bild))
    else:
        im = bild
    im = im.convert("L")
    im.thumbnail((kante, kante))
    b = io.BytesIO()
    im.save(b, "PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


def _fragen(name, inhalt, schema, url=None, max_tokens=1200):
    system, _ = prompt(name)
    antwort = _anfrage(adresse(url) + "/v1/chat/completions", {
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": inhalt}],
        "temperature": 0, "max_tokens": max_tokens,
        "response_format": {"type": "json_schema", "json_schema": {"name": name, "schema": schema}},
        "chat_template_kwargs": {"enable_thinking": False}})
    modell = Path(antwort.get("model") or "unbekannt").name
    try:
        return json.loads(antwort["choices"][0]["message"]["content"]), modell
    except (KeyError, IndexError, TypeError, json.JSONDecodeError):
        return None, modell


# ---------------------------------------------------------------- lines of a page

def zeilen_aus_tsv(tsv):
    """Lines of one page from a Tesseract TSV (or the TSV written by textschicht.py), top to bottom.
    Each line: n (1-based), text, x, w, y (share of page width/height), h (letter height relative
    to the page's median). The numbers n are what the model refers to."""
    seite = None
    roh = {}
    with open(tsv, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if r.get("level") == "1":
                seite = (int(r["width"]), int(r["height"]))
            if r.get("level") == "5" and (r.get("text") or "").strip():
                k = (int(r["block_num"]), int(r["par_num"]), int(r["line_num"]))
                li, ob, br, ho = int(r["left"]), int(r["top"]), int(r["width"]), int(r["height"])
                z = roh.setdefault(k, {"w": [], "l": li, "t": ob, "r": li + br, "b": ob + ho, "h": []})
                z["w"].append((li, r["text"]))
                z["l"], z["t"] = min(z["l"], li), min(z["t"], ob)
                z["r"], z["b"] = max(z["r"], li + br), max(z["b"], ob + ho)
                z["h"].append(ho)
    geordnet = sorted(roh.values(), key=lambda z: (z["t"], z["l"]))
    if not geordnet:
        return []
    if not seite or not seite[0] or not seite[1]:      # no page row: estimate from the text block
        seite = (max(z["r"] for z in geordnet) * 1.08, max(z["b"] for z in geordnet) * 1.08)

    def mitte(werte):
        return sorted(werte)[len(werte) // 2]
    norm = mitte([mitte(z["h"]) for z in geordnet]) or 1
    return [{"n": n, "text": " ".join(w for _, w in sorted(z["w"])),
             "x": round(z["l"] / seite[0], 3), "w": round((z["r"] - z["l"]) / seite[0], 3),
             "y": round(z["t"] / seite[1], 3), "h": round(mitte(z["h"]) / norm, 2)}
            for n, z in enumerate(geordnet, 1)]


def _zeilen_text(zeilen):
    return "\n".join(f"[{z['n']}] x={z['x']:.2f} w={z['w']:.2f} y={z['y']:.2f} h={z['h']:.1f} | {z['text']}"
                     for z in zeilen) or "(no OCR text)"


# ---------------------------------------------------------------- the two calls

_SCHEMA_SEITE = {
    "type": "object",
    "properties": {
        "page_type": {"type": "string", "enum": SEITENARTEN},
        "poem_starts": {"type": "array", "items": {
            "type": "object",
            "properties": {"title_line": {"type": ["integer", "null"]},
                           "first_verse_line": {"type": ["integer", "null"]}},
            "required": ["title_line", "first_verse_line"]}},
        "continues_from_previous": {"type": "boolean"},
        "toc_entries": {"type": "array", "items": {
            "type": "object",
            "properties": {"title_line": {"type": "integer"}, "page": {"type": "integer"}},
            "required": ["title_line", "page"]}}},
    "required": ["page_type", "poem_starts", "continues_from_previous", "toc_entries"]}


def seite_ordnen(bild, zeilen, vorseite=None, url=None):
    """What stands on one page. `zeilen` as from zeilen_aus_tsv; `vorseite` optionally
    {"seitenart": ..., "zeilen": [...]} of the page before. Returns
    {"seitenart", "anfaenge": [{"titelzeile", "erste_verszeile"}], "setzt_fort", "verzeichnis":
    [{"titelzeile", "druckseite"}], "pruefart"}; line numbers outside the page are dropped.
    None in "seitenart" means the model's answer was not readable."""
    text = ""
    if vorseite:
        letzte = [z["text"] for z in (vorseite.get("zeilen") or [])[-VORSEITE_ZEILEN:]]
        text += (f"Previous page: type {vorseite.get('seitenart') or 'unknown'}; its last lines:\n"
                 + "\n".join(f"  {t}" for t in letzte) + "\n\n")
    text += "This page, OCR lines:\n" + _zeilen_text(zeilen)
    a, modell = _fragen("seite_ordnen", [{"type": "image_url", "image_url": {"url": _bild_url(bild)}},
                                         {"type": "text", "text": text}], _SCHEMA_SEITE, url)
    art = pruefart("seite_ordnen", modell)
    if not isinstance(a, dict) or a.get("page_type") not in SEITENARTEN:
        return {"seitenart": None, "anfaenge": [], "setzt_fort": False, "verzeichnis": [], "pruefart": art}
    n = len(zeilen)

    def gueltig(x):
        return x if isinstance(x, int) and 1 <= x <= n else None
    anfaenge = [{"titelzeile": gueltig(s.get("title_line")), "erste_verszeile": gueltig(s.get("first_verse_line"))}
                for s in a.get("poem_starts") or [] if isinstance(s, dict)]
    anfaenge = [s for s in anfaenge if s["titelzeile"] or s["erste_verszeile"]]
    verzeichnis = [{"titelzeile": e["title_line"], "druckseite": e["page"]}
                   for e in a.get("toc_entries") or []
                   if isinstance(e, dict) and gueltig(e.get("title_line")) and isinstance(e.get("page"), int)]
    return {"seitenart": a["page_type"], "anfaenge": anfaenge, "setzt_fort": bool(a.get("continues_from_previous")),
            "verzeichnis": verzeichnis, "pruefart": art}


def lesart_waehlen(bild, kandidaten, url=None):
    """Which of the candidate readings the line image shows. `bild` is the cut-out of ONE line,
    `kandidaten` the readings already at hand (text layer, recognition runs). Returns
    {"wahl": index into kandidaten or None for 'unclear', "pruefart"}; never a new reading."""
    kandidaten = list(kandidaten)
    if len(kandidaten) < 2:
        raise ValueError("lesart_waehlen needs at least two candidate readings")
    schema = {"type": "object", "properties": {"choice": {"type": "integer", "minimum": 0,
                                                          "maximum": len(kandidaten)}},
              "required": ["choice"]}
    text = "Candidates:\n" + "\n".join(f"[{i}] {k}" for i, k in enumerate(kandidaten, 1))
    a, modell = _fragen("lesart_waehlen", [{"type": "image_url", "image_url": {"url": _bild_url(bild, 1600)}},
                                           {"type": "text", "text": text}], schema, url, max_tokens=20)
    wahl = a.get("choice") if isinstance(a, dict) else None
    ok = isinstance(wahl, int) and 1 <= wahl <= len(kandidaten)
    return {"wahl": wahl - 1 if ok else None, "pruefart": pruefart("lesart_waehlen", modell)}


def seite_lesen(bild, url=None, kante=1400, laenge=1800, strafe=False):
    """The rows of one page as the model reads them, top to bottom. For comparison with the corpus only: a script
    looks for rows without a counterpart there; the reading itself never enters the corpus (letters are not reliable,
    see scripts/ki/README.md). Returns {"zeilen": [...], "pruefart", "tokens", "abgeschnitten"}; zeilen None if no answer
    came back, abgeschnitten True if the answer ran into the limit of laenge tokens (the page is then not read to its end).
    strafe: penalise repeated sequences (llama.cpp DRY sampler), for a second reading of a page on which the model ran
    into a loop; refrains are short, so the penalty starts at repeats of more than eight tokens."""
    system, _ = prompt("seite_lesen")
    a = _anfrage(adresse(url) + "/v1/chat/completions", {
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": [{"type": "image_url", "image_url": {"url": _bild_url(bild, kante)}}]}],
        "temperature": 0, "max_tokens": laenge, "chat_template_kwargs": {"enable_thinking": False},
        **({"dry_multiplier": 0.8, "dry_allowed_length": 8} if strafe else {})}, zeit=300)
    modell = Path(a.get("model") or "unbekannt").name
    try:
        text, ende = a["choices"][0]["message"]["content"], a["choices"][0].get("finish_reason")
    except (KeyError, IndexError, TypeError, AttributeError):
        text, ende = None, None
    zeilen = None if text is None else [z.strip() for z in text.split("\n") if z.strip() and z.strip() != "-"]
    return {"zeilen": zeilen, "pruefart": pruefart("seite_lesen", modell),
            "tokens": (a.get("usage") or {}).get("completion_tokens"), "abgeschnitten": ende == "length"}
