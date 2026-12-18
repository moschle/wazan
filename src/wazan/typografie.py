"""Typographic corrections of the stored text (rules of 18 Dec 2026, data/typografie_regeln.md).

Only recognition errors that can be shown from the text itself are corrected; everything a
book really prints stays. Each correction is counted and recorded on the poem. The text hash
(text_sha256) stays the hash of the text as captured, so readings and the development/test
split keep pointing to the same poem.

- ь after a vowel inside a word -> ъ. Neither Tajik nor Russian spelling puts ь after a vowel;
  it is ъ misread (шеьр, маьно). ь after a consonant is left alone: before я/ю/е/ё it is the
  Soviet spelling (гирья, ҳадья), elsewhere Russian names (Энгельс) or noise for the page image.
  Where the word with ъ is attested in the corpus (барьакс -> баръакс), pass it in `belegt`.
- Two or more hyphens -> em dash (OCR of the dash).
- Latin look-alike letters inside a word with Cyrillic letters -> Cyrillic.
"""

import re
from typing import Dict, Iterable, Optional, Tuple

DATUM = "2026-12-18"
_VOKAL = "аеиоуэюяёӣӯАЕИОУЭЮЯЁӢӮ"
_B_NACH_VOKAL = re.compile(rf"(?<=[{_VOKAL}])ь(?=\w)")
_B_NACH_KONS = re.compile(r"[бвгғджзклмнпрстфхҳчҷшқ]ь[аиоуӣӯ]", re.I)
_WORT = re.compile(r"\w+")  # linear; the tests are done per word
_LAT = re.compile(r"[a-zA-Z]")
_STRICHE = re.compile(r"-{2,}")
_LATEIN = str.maketrans("aeopcxyAEOPCXYKMHBT", "аеорсхуАЕОРСХУКМНВТ")
_KYR = re.compile(r"[а-яёӣӯҳқғҷА-ЯЁӢӮҲҚҒҶ]")


def berichtigen(text: str, belegt: Optional[Iterable[str]] = None) -> Tuple[str, Dict[str, int]]:
    """Corrected text and the number of corrections per kind (only kinds that occurred)."""
    n: Dict[str, int] = {}
    if not isinstance(text, str):
        return text, n
    belegt = {w.lower() for w in belegt} if belegt else set()

    text, k = _B_NACH_VOKAL.subn("ъ", text)
    if belegt:
        def kons(m):
            w = m.group(0)
            if _B_NACH_KONS.search(w) and w.lower().replace("ь", "ъ") in belegt:
                return w.replace("ь", "ъ")
            return w
        neu = _WORT.sub(kons, text)
        k += sum(a != b for a, b in zip(text, neu))
        text = neu
    if k:
        n["ь→ъ"] = k

    text, k = _STRICHE.subn("—", text)
    if k:
        n["--→—"] = k

    zaehler = [0]

    def latein(m):
        w = m.group(0)
        if not (_LAT.search(w) and _KYR.search(w)):
            return w
        zaehler[0] += 1
        return w.translate(_LATEIN)
    text = _WORT.sub(latein, text)
    if zaehler[0]:
        n["lat→kyr"] = zaehler[0]
    return text, n


def vermerk(poem: dict, zaehlung: Dict[str, int]) -> None:
    """Record the corrections on the poem (field typografie)."""
    if zaehlung:
        v = poem.setdefault("typografie", {"datum": DATUM, "berichtigt": {}})
        for k, z in zaehlung.items():
            v["berichtigt"][k] = v["berichtigt"].get(k, 0) + z
