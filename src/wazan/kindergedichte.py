"""Children's poems: volumes and sections of volumes that are declared to be for children.

The list lies in data/kindergedichte.json, with the wording of the volume as evidence. The poems in the
corpus carry no mark of their own: which of them belong here follows from volume and page, so the list can
grow without a change to the corpus.
"""
import json
from functools import lru_cache
from typing import Dict, List, Optional

from wazan import WURZEL

DATEI = WURZEL / "data" / "kindergedichte.json"


@lru_cache(maxsize=1)
def _teile(geaendert: float) -> List[Dict]:
    return json.loads(DATEI.read_text(encoding="utf-8"))["teile"]


def teile() -> List[Dict]:
    """The declared volumes and sections; read again when the file changes."""
    return _teile(DATEI.stat().st_mtime) if DATEI.exists() else []


def _auf_seite(teil: Dict, seite) -> bool:
    if teil["seiten"] is None:
        return True
    von, bis = teil["seiten"]
    return isinstance(seite, int) and von <= seite <= bis


def teil_von(gedicht: Dict) -> Optional[Dict]:
    """The declared volume or section that prints the poem, None if there is none. A poem that a volume
    for children merely reprints counts as well."""
    c = gedicht.get("contributor") or {}
    for teil in teile():
        if c.get("source_filename") == teil["quelle"] and _auf_seite(teil, c.get("page")):
            return teil
        if any(a.get("work_id") == teil["werk"] and a.get("page") is not None and _auf_seite(teil, a["page"])
               for a in gedicht.get("attestations") or []):
            return teil
    return None


def ist_kindergedicht(gedicht: Dict) -> bool:
    return teil_von(gedicht) is not None


def im_werk(werk: str) -> Optional[Dict]:
    """The entry of a volume, None if it declares no poems for children."""
    return next((x for x in teile() if x["werk"] == werk), None)
