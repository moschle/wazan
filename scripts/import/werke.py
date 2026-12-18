"""Werk eines Bandes. Ein Band mit Gedichten mehrerer Dichter bleibt EIN Werk: Bei einer Anthologie gehört es dem
Herausgeber, ein Anhang gehört zum Werk seines Bandes (data/import/<basis>/werke.json). Jedes Gedicht behält
seinen eigenen Verfasser; Statistiken je Dichter zählen nach Gedicht, je Werk nach Werk.
"gruppe" (z. B. "zufallsvergleich") kennzeichnet Bände einer Stichprobe, die Statistiken getrennt ausweisen."""
import json

import basis
from importieren import ALLE, autor

_wf = basis.eingabe("werke.json")
_w = json.load(open(_wf, encoding="utf-8")) if _wf.exists() else {}


def werk(v):
    """(Titel, Inhaber, Angaben für Corpus.upsert_work) des Werks, in dem der Band v steht."""
    e = _w.get(v, {})
    if e.get("gleiches_werk_wie"):
        return werk(e["gleiches_werk_wie"])
    t, j, ort, verl, aufl = ALLE[v]
    kw = {"source_type": "printed", "publication_year": j, "city": ort, "publisher": verl,
          "notes": f"eigenstaendiger Band; Auflage {aufl}; OCR tgk"}
    if e.get("anthologie"):
        kw["anthology"] = True
    if e.get("gruppe"):
        kw["gruppe"] = e["gruppe"]
    return t, e.get("verfasser") or autor(v)[0], kw
