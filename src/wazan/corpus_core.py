#!/usr/bin/env python3
"""
corpus_core — the single corpus layer.

Replaces the split between corpus_manager.TajikCorpusManager (analysis path,
thin schema, no author) and extended_corpus_manager.TajikLibraryManager (rich
schema, never filled). Both wrote to different files; the analysis path won,
so every poem ended up without an author, and the timeline stayed empty.

Model
-----
    Author   — a person who writes. Name variants, life dates, notes.
    Work     — a bounded textual source: a printed volume, a samizdat
               notebook, a manuscript draft, a periodical issue, a social
               media account. Carries BOTH composition and publication year,
               because for samizdat these differ by decades.
    Poem     — a text in a Work by an Author, plus its analysis.

Every poem therefore always has an author_id and a work_id. Analysis records
are stored in full (`analysis`) plus a flat, queryable `features` block.

Design rules
------------
* Enum values are stored as plain lowercase strings, never as "StanzaForm.X".
* Titles have a canonical form plus a `variants` list — the old corpus held
  one volume under four spellings.
* `meter_status` distinguishes identified / free_verse / detection_failed.
  "unknown" conflated "this poem has no meter by design" with "the detector
  gave up", which are opposite findings.
* Nothing here writes poem texts to a public file; see knowledge_export.
"""

from __future__ import annotations

import functools
import hashlib
import os
import json
import logging
import re
import unicodedata
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from wazan import WURZEL
from wazan.typografie import berichtigen, vermerk

__version__ = "2.5.6"


_COMMIT: Optional[str] = None


def software_commit() -> str:
    """Short commit of the checkout this code was loaded from, or '' outside a Git checkout.
    Read once per process: after an update the running code is still the old one until restart."""
    global _COMMIT
    if _COMMIT is not None:
        return _COMMIT
    _COMMIT = _git_commit()
    return _COMMIT


# what a data update may touch (as wazan_app.DATENPFADE): commits that change only these are no new software
DATENPFADE = ("data/", "docs/daten.json", "tajik_corpus/exports/", "README.md", "paper.md", "CITATION.cff", ".zenodo.json")


def _git_commit() -> str:
    """The last commit that changed the software: commits that change only data (public data on main, and the
    local data commit of wazan_app.daten_nachziehen) are passed over, the data the rules read are software."""
    import subprocess
    try:
        def git(*args):
            r = subprocess.run(["git", "-C", str(Path(__file__).resolve().parent), *args],
                               capture_output=True, text=True, timeout=5)
            return r.stdout.strip() if r.returncode == 0 else ""
        wurzel = git("rev-parse", "--show-toplevel")
        if not wurzel:
            return ""
        nicht = [f":(top,exclude){x}" for x in DATENPFADE]
        code = git("rev-list", "-1", "HEAD", "--", ":(top)", *nicht)
        regeln = git("rev-list", "-1", "HEAD", "--", *[f":(top)data/{x}" for x in REGEL_DATEN])
        neuer = code or regeln
        if code and regeln and code != regeln and subprocess.run(
                ["git", "-C", wurzel, "merge-base", "--is-ancestor", code, regeln],
                capture_output=True, timeout=5).returncode == 0:
            neuer = regeln                            # the rule data changed after the code
        return git("rev-parse", "--short", neuer or "HEAD")
    except (OSError, subprocess.SubprocessError):
        return ""


def incipit(text: str, max_len: int = 60) -> str:
    """First verse of the poem, truncated: the first line of the body the analysis reads (PoemPreprocessor.kopf), so
    a heading, dedication or motto printed above the verses is never the beginning of a poem."""
    from wazan.analyzer import PoemPreprocessor
    rumpf = PoemPreprocessor().extract_poem_body(text or "")["body_lines"]
    return rumpf[0][:max_len] if rumpf else ""


def regelschalter() -> Dict[str, str]:
    """The TPA_* switches set in this process. They change results (experiments, see the method page),
    so they belong to every result computed with them."""
    return {k: v for k, v in sorted(os.environ.items()) if k.startswith("TPA_") and v}


def software_version() -> str:
    """Version and commit, e.g. '2.2.0 (5c04742)': written into exports and readings. Set TPA_*
    switches follow it ('2.2.0 (5c04742) TPA_LEXIKON=1'); with none set the string is as before."""
    c = software_commit()
    v = f"{__version__} ({c})" if c else __version__
    return v + "".join(f" {k}={w}" for k, w in regelschalter().items())


# the files whose content decides a result: the analysis code and the data it reads
REGEL_CODE = ("analyzer.py", "persian_meters.py", "lernabgleich.py", "typografie.py", "corpus_core.py", "endreim.py")
REGEL_DATEN = ("vokallaengen.json", "tajik_lexicon.json", "abgleich_gewichte.json", "abgleich_prior_vers.json")


def regelstand() -> Dict[str, Any]:
    """The rules a result was computed with: switches, the analysis code and the data files it reads
    (SHA-256, first 12 hex each), and one hash over these. Two results with the same hash come from the
    same rules, whatever the version or commit (which are recorded beside it, outside the hash); the
    hash does not depend on the machine or on PYTHONHASHSEED. Line endings are normalised."""
    return dict(_regelstand(tuple(regelschalter().items())))


def _kurz(f: Path) -> Optional[str]:
    """Short hash of a rule file. The line with __version__ is left out, so that a new version number
    alone does not count as new rules."""
    if not f.exists():
        return None
    daten = re.sub(rb"(?m)^__version__ = .*\n", b"", f.read_bytes().replace(b"\r\n", b"\n"))
    return hashlib.sha256(daten).hexdigest()[:12]


@functools.lru_cache(maxsize=None)
def _regelstand(schalter) -> Dict[str, Any]:
    code = {n: _kurz(Path(__file__).with_name(n)) for n in REGEL_CODE}
    daten = {n: _kurz(WURZEL / "data" / n) for n in REGEL_DATEN}
    kern = {"schalter": dict(schalter), "code": code, "daten": daten}
    h = hashlib.sha256(json.dumps(kern, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
    return {"version": __version__, "commit": software_commit(), **kern, "hash": h}


def form_label(form: Optional[str]) -> Optional[str]:
    """Stanza form as published. The form detector's 'free_verse' only means that no fixed form
    (ghazal, rubāʿī, masnavī ...) was found; whether a poem is free verse is meter_status alone."""
    return "no_fixed_form" if form in ("free_verse", "free verse") else form

logger = logging.getLogger(__name__)

SCHEMA_VERSION = "3.0.0"

SOURCE_TYPES = [
    "printed",       # published by a press
    "samizdat",      # self-produced, circulated outside publishing
    "manuscript",    # unpublished draft or fair copy
    "periodical",    # journal, newspaper, almanac
    "online",        # social media, blog, web magazine
    "oral",          # recorded performance / recitation
    "unknown",
]

PERIODS = [
    ("classical", None, 1920),
    ("soviet_early", 1920, 1940),
    ("soviet_mid", 1940, 1970),
    ("soviet_late", 1970, 1991),
    ("independence", 1991, 2000),
    ("contemporary", 2000, None),
]


def infer_period(year: Optional[int]) -> Optional[str]:
    if not year:
        return None
    for name, lo, hi in PERIODS:
        if (lo is None or year >= lo) and (hi is None or year < hi):
            return name
    return None


def normalize_text(text: str) -> str:
    """NFC + collapsed whitespace. Used for hashing and comparison."""
    return " ".join(unicodedata.normalize("NFC", text or "").split())


def text_hash(text: str) -> str:
    return hashlib.sha256(normalize_text(text).encode("utf-8")).hexdigest()


def slugify(text: str) -> str:
    s = unicodedata.normalize("NFKD", text or "").lower()
    s = re.sub(r"[^\w\s-]", "", s, flags=re.UNICODE)
    return re.sub(r"[-\s]+", "-", s).strip("-")[:60] or "unnamed"


def clean_enum(value: Any) -> Any:
    """'StanzaForm.FREE_VERSE' -> 'free_verse'. Idempotent."""
    if hasattr(value, "value"):
        value = value.value
    if isinstance(value, str) and "." in value:
        head, _, tail = value.partition(".")
        if head[:1].isupper() and tail.isupper() or (head[:1].isupper() and "_" in tail):
            return tail.lower()
    return value.lower() if isinstance(value, str) else value


def title_key(title: str) -> str:
    """Match 'Tūfonhoi Sokit' and 'Tūfonhoi sokit' and 'TŪFONHOI SOKIT'."""
    s = unicodedata.normalize("NFKD", title or "").lower()
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"\(.*?\)", " ", s)              # drop "(DRAFT)" etc.
    return re.sub(r"[^\w]+", "", s, flags=re.UNICODE)


def abdrucke(poem: Dict, works: Optional[Dict[str, Dict]] = None) -> List[str]:
    """Works that carry a poem, each once, the first printing first.

    A text printed again in a later volume is kept as one poem with several
    attestations (see Corpus.add_poem). With `works` the printings are put in
    the order of their years, so that the first printing is the earliest one
    and not the one imported first; printings without a year or of the same
    year keep their order, the poem's own work_id ahead.
    """
    out = [poem["work_id"]]
    for a in poem.get("attestations") or []:
        if a.get("work_id") and a["work_id"] not in out:
            out.append(a["work_id"])
    if works:
        bekannt = [j for j in (_jahr(works.get(w, {})) for w in out) if j]
        spaet = max(bekannt, default=0) + 1
        out.sort(key=lambda w: _jahr(works.get(w, {})) or spaet)
    return out


GEAENDERT = ("ueberarbeitung", "starke_ueberarbeitung", "neufassung")


def _jahr(work: Dict) -> Optional[int]:
    return work.get("publication_year") or work.get("composition_year")


def frueherer_druck(poem: Dict, data: Dict, index: Optional[Dict[str, Dict]] = None) -> Optional[str]:
    """How a poem with a record of its own relates to a poem printed earlier.

    None: no earlier counterpart, a first printing. 'wiederabdruck': the same
    wording found again by the full comparison. Otherwise the closest relation
    to an earlier printed poem (ueberarbeitung, starke_ueberarbeitung,
    neufassung): a version, which stays a poem of its own.
    """
    works = data.get("works", {})
    jahr = _jahr(works.get(abdrucke(poem, works)[0], {}))
    index = index if index is not None else {p["id"]: p for p in data.get("poems", [])}
    gefunden = []
    for v in poem.get("fassungen") or []:
        other = index.get(v.get("poem_id"))
        w = works.get(abdrucke(other, works)[0], {}) if other else {}
        if other and not w.get("is_draft") and jahr and _jahr(w) and _jahr(w) < jahr:
            gefunden.append(v.get("beziehung"))
    for art in ("wiederabdruck",) + GEAENDERT:
        if art in gefunden:
            return art
    return None


def abdruck_arten(poem: Dict, data: Dict, index: Optional[Dict[str, Dict]] = None) -> List[Tuple[str, str]]:
    """Every printing of a poem as (work_id, kind), the earliest first: 'erst' a
    first printing, 'fassung' a printing whose wording changed against an
    earlier one, 'wieder' an unchanged reprint. A later printing that has not
    been compared in full (no 'beziehung' at its attestation) counts as 'wieder'."""
    frueher = frueherer_druck(poem, data, index)
    belege = {a.get("work_id"): a for a in reversed(poem.get("attestations") or [])}
    out = []
    for i, wid in enumerate(abdrucke(poem, data.get("works", {}))):
        if i == 0:
            art = "erst" if frueher is None else "wieder" if frueher == "wiederabdruck" else "fassung"
        else:
            art = "fassung" if belege.get(wid, {}).get("beziehung") in GEAENDERT else "wieder"
        out.append((wid, art))
    return out


@dataclass
class Author:
    id: str
    name: str
    name_variants: List[str] = field(default_factory=list)
    birth_year: Optional[int] = None
    death_year: Optional[int] = None
    notes: Optional[str] = None

    @staticmethod
    def make_id(name: str) -> str:
        return f"A_{slugify(name)}"


@dataclass
class Work:
    """A bounded textual source. 'Volume' was too narrow a word."""
    id: str
    author_id: str
    title: str
    title_variants: List[str] = field(default_factory=list)
    source_type: str = "unknown"
    publication_year: Optional[int] = None
    composition_year: Optional[int] = None       # differs for samizdat
    composition_year_uncertain: bool = False
    publisher: Optional[str] = None
    city: Optional[str] = None
    is_draft: bool = False
    witness_of: Optional[str] = None             # work_id this is a draft of
    collected_from: Optional[str] = None         # archive, person, fieldwork
    collected_date: Optional[str] = None
    notes: Optional[str] = None
    anthology: bool = False                      # poems by several poets; author_id is the editor
    gruppe: Optional[str] = None                 # sampling group, e.g. "zufallsvergleich": reported apart in statistics
    band: Optional[dict] = None                  # genre with the wording of the imprint, parts left out, contents comparison, check

    @property
    def period(self) -> Optional[str]:
        return infer_period(self.publication_year or self.composition_year)

    @property
    def timeline_year(self) -> Optional[int]:
        """Year to place this on a timeline: when it was written if known."""
        return self.composition_year or self.publication_year

    @staticmethod
    def make_id(author_id: str, title: str, year: Optional[int]) -> str:
        return f"W_{author_id[2:]}_{slugify(title)}_{year or 'nd'}"



def free_verse_shares(poems: List[Dict]) -> Dict:
    """Share of free verse counted by poems and by verse lines. A long doston section weighs more by lines
    than a quatrain; both counts are given because neither unit is neutral."""
    status = [(p["features"].get("meter_status"), p["features"].get("lines") or 0) for p in poems]
    n, zeilen = len(status), sum(z for _, z in status)
    frei = [z for s, z in status if s == "free_verse"]
    # second reading (definition of the book): free = no metre and no continuous end rhyme
    ohne = [p["features"].get("lines") or 0 for p in poems if p["features"].get("meter_status") == "free_verse"
            and p["features"].get("end_rhyme") != "continuous"]
    return {"poems": n, "lines": zeilen,
            "by_poems": round(len(frei) / n, 4) if n else None,
            "by_lines": round(sum(frei) / zeilen, 4) if zeilen else None,
            "without_continuous_rhyme_by_poems": round(len(ohne) / n, 4) if n else None,
            "without_continuous_rhyme_by_lines": round(sum(ohne) / zeilen, 4) if zeilen else None}


# Forms that stay in the corpus, marked, but count in no figure (shares, groups, time series). A form here is
# exported from version NICHT_GEZAEHLT_AB on: older versions do not know the mark and would count the poems.
NICHT_GEZAEHLT = {"aphorismus"}
NICHT_GEZAEHLT_AB = (2, 5, 5)


def counted(poems: List[Dict]) -> List[Dict]:
    """The poems that count: without those whose form is marked as not counted (NICHT_GEZAEHLT), e.g. the
    aphorisms of a volume of poems, which stay in the corpus but are no poems."""
    return [p for p in poems if p.get("form") not in NICHT_GEZAEHLT]


# Mark of volumes that stay on this computer: at the work, at each of its poems and at attestations of other poems.
NUR_LOKAL = "nur_lokal"


def oeffentlich(data: Dict) -> Dict:
    """The corpus data without everything marked nur_lokal: works, their poems, attestations in them, authors who
    are left with nothing, and their words in the vocabulary. Everything that writes public files goes through
    here. data itself is not changed; without any mark it is returned as it is."""
    lokal = {wid for wid, w in data.get("works", {}).items() if w.get(NUR_LOKAL)}

    def beleg_lokal(a: Dict) -> bool:
        return bool(a.get(NUR_LOKAL)) or a.get("work_id") in lokal

    def gedicht_lokal(p: Dict) -> bool:
        return bool(p.get(NUR_LOKAL)) or p.get("work_id") in lokal

    alle = data.get("poems", [])
    weg = [p for p in alle if gedicht_lokal(p)]
    if not lokal and not weg and not any(beleg_lokal(a) for p in alle for a in p.get("attestations") or []):
        return data
    poems = []
    for p in alle:
        if gedicht_lokal(p):
            continue
        belege = p.get("attestations") or []
        if any(beleg_lokal(a) for a in belege):
            p = {**p, "attestations": [a for a in belege if not beleg_lokal(a)]}
        poems.append(p)
    # a work whose mark is missing but whose poems and attestations are all marked is local as well
    frei = {p.get("work_id") for p in poems} | {a.get("work_id") for p in poems for a in p.get("attestations") or []}
    lokal |= ({p.get("work_id") for p in weg} | {a.get("work_id") for p in alle for a in p.get("attestations") or []
                                                 if beleg_lokal(a)}) - frei
    works = {wid: w for wid, w in data.get("works", {}).items() if wid not in lokal}
    da = {p.get("author_id") for p in poems} | {w.get("author_id") for w in works.values()}
    entfallen = ({p.get("author_id") for p in weg} | {data["works"][w].get("author_id") for w in lokal if w in data["works"]}) - da
    vocab = dict(data.get("vocabulary") or {})
    for p in weg:
        for w in _vokabeln(p.get("text", "")):
            vocab[w] = vocab.get(w, 0) - 1
    return {**data, "poems": poems, "works": works,
            "authors": {aid: a for aid, a in data.get("authors", {}).items() if aid not in entfallen},
            "vocabulary": {w: n for w, n in vocab.items() if n > 0}}


def _vokabeln(text: str) -> List[str]:
    return re.findall(r"[\w\u0400-\u04FF]+", (text or "").lower())


def without_single_verses(poems: List[Dict]) -> List[Dict]:
    """The poems without those of exactly two verse lines (form "einzelvers"): a single bayt can be a complete
    poem, but two lines are too few to tell free verse from a metre that was not recognised."""
    return [p for p in poems if p.get("form") != "einzelvers"]


class Corpus:
    """Single entry point for reading and writing the corpus."""

    def __init__(self, root: str | Path = "./tajik_corpus"):
        self.root = Path(root)
        self.path = self.root / "corpus" / "corpus.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        (self.root / "exports").mkdir(parents=True, exist_ok=True)
        self.data = self._load()

    # ---------------------------------------------------------------- io

    def _empty(self) -> Dict:
        return {
            "schema_version": SCHEMA_VERSION,
            "metadata": {
                "created": datetime.now().isoformat(timespec="seconds"),
                "language": "tg",
                "script": "Cyrillic",
                "license_data": "CC-BY-4.0 (derived data only)",
                "description": "Tajik poetry research corpus",
            },
            "authors": {},
            "works": {},
            "poems": [],
            "vocabulary": {},
        }

    def _load(self) -> Dict:
        if self.path.exists():
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            apply_reading_check(data)
            return data
        return self._empty()

    def save(self) -> None:
        self.data["metadata"]["updated"] = datetime.now().isoformat(timespec="seconds")
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=1)
        tmp.replace(self.path)

    # ----------------------------------------------------------- authors

    def upsert_author(self, name: str, **kw) -> str:
        aid = Author.make_id(name)
        existing = self.data["authors"].get(aid)
        if existing:
            for variant in kw.pop("name_variants", []):
                if variant not in existing["name_variants"]:
                    existing["name_variants"].append(variant)
            existing.update({k: v for k, v in kw.items() if v is not None})
        else:
            self.data["authors"][aid] = asdict(Author(id=aid, name=name, **kw))
        return aid

    def find_author_by_name(self, name: str) -> Optional[str]:
        key = title_key(name)
        for aid, a in self.data["authors"].items():
            if title_key(a["name"]) == key:
                return aid
            if any(title_key(v) == key for v in a.get("name_variants", [])):
                return aid
        return None

    # ------------------------------------------------------------- works

    def upsert_work(self, author_id: str, title: str, **kw) -> str:
        """Match on normalized title + author, so spelling variants merge."""
        key = title_key(title)
        for wid, w in self.data["works"].items():
            if w["author_id"] != author_id:
                continue
            known = [title_key(w["title"])] + [title_key(v) for v in w.get("title_variants", [])]
            if key in known and bool(kw.get("is_draft")) == bool(w.get("is_draft")):
                if title != w["title"] and title not in w["title_variants"]:
                    w["title_variants"].append(title)
                for k, v in kw.items():
                    if v is not None and not w.get(k):
                        w[k] = v
                return wid
        wid = Work.make_id(author_id, title, kw.get("publication_year"))
        if kw.get("is_draft"):
            wid += "_draft"  # a draft never takes the id of a published work
        n, basis = 2, wid
        while wid in self.data["works"]:  # never overwrite an existing work
            wid, n = f"{basis}_{n}", n + 1
        self.data["works"][wid] = asdict(Work(id=wid, author_id=author_id, title=title, **kw))
        return wid

    # ------------------------------------------------------------- poems

    def _next_poem_id(self) -> str:
        """Next free P-number. Counting the list (len + 1) would hand out an existing id
        once a poem has been removed or other id schemes (DT01, T01) sit in the corpus."""
        nums = [int(p["id"][1:]) for p in self.data["poems"]
                if p["id"][:1] == "P" and p["id"][1:].isdigit()]
        return f"P{max(nums, default=0) + 1:04d}"

    def add_poem(self, *, title: str, text: str, author: str, work_title: str,
                 analysis: Optional[Dict] = None, author_kw: Optional[Dict] = None,
                 work_kw: Optional[Dict] = None, contributor: Optional[Dict] = None,
                 poem_id: Optional[str] = None, work_author: Optional[str] = None) -> Optional[str]:
        """Single ingestion path. Every poem gets an author and a work.
        work_author: who the work belongs to when it is not the poet -- the editor of an anthology,
        or the poet of a volume that also prints poems by others. The work stays one work; the
        poem keeps its own author, so statistics per poet count by poem, per work by work.
        text_sha256 is the hash of the text as captured; the stored text gets the typographic
        corrections of wazan.typografie, recorded in the field typografie."""
        h = text_hash(text)
        text, typo = berichtigen(text)
        aid = self.upsert_author(author, **(author_kw or {}))
        wid = self.upsert_work(self.upsert_author(work_author) if work_author else aid,
                               work_title, **(work_kw or {}))

        # The same text attested in a second work is NOT a duplicate to be
        # dropped: for textual criticism, which witnesses carry a poem is
        # itself the finding. Record an attestation and keep one record.
        for existing in self.data["poems"]:
            if existing["text_sha256"] == h:
                if not any(a["work_id"] == wid for a in existing.setdefault("attestations", [])):
                    existing["attestations"].append({
                        "work_id": wid, "title_as_given": title,
                        "added": datetime.now().isoformat(timespec="seconds"),
                    })
                    logger.info("Poem '%s' also attested in %s", title, wid)
                return existing["id"]
        pid = poem_id or self._next_poem_id()

        entry = {
            "id": pid,
            "title": title,
            "author_id": aid,
            "work_id": wid,
            "text": text,
            "text_sha256": h,
            "incipit": self._incipit(text),
            "added": datetime.now().isoformat(timespec="seconds"),
            "contributor": contributor or {"anonymous": True},
            "attestations": [{"work_id": wid, "title_as_given": title,
                              "added": datetime.now().isoformat(timespec="seconds")}],
            "features": extract_features(analysis or {}),
            "analysis": analysis or {},
            "analysed_with": software_version() if analysis else None,  # no analysis, no credit
            "analysed_rules": regelstand()["hash"] if analysis else None,  # same hash = same rules
        }
        vermerk(entry, typo)
        self.data["poems"].append(entry)
        self._update_vocabulary(text)
        return pid

    @staticmethod
    def _incipit(text: str, max_len: int = 60) -> str:
        return incipit(text, max_len)

    def _update_vocabulary(self, text: str) -> None:
        vocab = self.data.setdefault("vocabulary", {})
        for w in _vokabeln(text):
            vocab[w] = vocab.get(w, 0) + 1

    # -------------------------------------------------------- statistics

    def statistics(self) -> Dict:
        index = {p["id"]: p for p in self.data["poems"]}
        poems = counted(self.data["poems"])
        return {
            "authors": len(self.data["authors"]),
            "works": len(self.data["works"]),
            "poems": len(poems),
            "not_counted": len(self.data["poems"]) - len(poems),
            "unique_words": len(self.data.get("vocabulary", {})),
            "total_words": sum(p["features"].get("words") or 0 for p in poems),
            "by_source_type": self._count(lambda p: self.work_of(p).get("source_type")),
            "by_form": self._count(lambda p: form_label(p["features"].get("stanza_form"))),
            "by_meter_status": self._count(lambda p: p["features"].get("meter_status")),
            "by_author": self._count(lambda p: self.data["authors"][p["author_id"]]["name"]),
            "multiply_attested": sum(1 for p in poems if len(p.get("attestations", [])) > 1),
            "printings": sum(len(abdruck_arten(p, self.data, index)) for p in poems),
            "reprints": sum(k == "wieder" for p in poems for _, k in abdruck_arten(p, self.data, index)),
            "versions": sum(k == "fassung" for p in poems for _, k in abdruck_arten(p, self.data, index)),
            # sections of a doston and pieces of a quatrain series count as poems; teil_von names the whole
            "parts_of_larger_works": sum(1 for p in poems if p.get("teil_von")),
            "single_verses": len(poems) - len(without_single_verses(poems)),
            "free_verse_share": free_verse_shares(poems),
            "free_verse_share_without_single_verses": free_verse_shares(without_single_verses(poems)),
            "free_verse_share_by_author": {
                self.data["authors"][aid]["name"]: free_verse_shares([p for p in poems if p["author_id"] == aid])
                for aid in sorted({p["author_id"] for p in poems})},
        }

    def _count(self, key) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for p in counted(self.data["poems"]):
            k = str(key(p) or "unknown")
            out[k] = out.get(k, 0) + 1
        return dict(sorted(out.items(), key=lambda kv: -kv[1]))

    def work_of(self, poem: Dict) -> Dict:
        return self.data["works"].get(poem.get("work_id"), {})

    # ---------------------------------------------------------- timeline

    def timeline(self) -> List[Dict]:
        """Chronological spine of the corpus, by year of composition where
        known and publication otherwise — the distinction that matters for
        samizdat, where circulation long precedes print."""
        buckets: Dict[int, Dict] = {}
        for wid, w in self.data["works"].items():
            work = Work(**{k: v for k, v in w.items() if k in Work.__dataclass_fields__})
            year = work.timeline_year
            if not year:
                continue
            b = buckets.setdefault(year, {
                "year": year, "period": infer_period(year),
                "works": [], "poem_count": 0, "authors": set(),
            })
            b["works"].append({
                "id": wid, "title": w["title"], "source_type": w.get("source_type"),
                "is_draft": w.get("is_draft", False),
                "dated_by": "composition" if w.get("composition_year") else "publication",
            })
            n = sum(1 for p in counted(self.data["poems"])
                    if any(a["work_id"] == wid for a in p.get("attestations",
                                                              [{"work_id": p["work_id"]}])))
            b["poem_count"] += n
            dichter = {p["author_id"] for p in counted(self.data["poems"])
                       if any(a["work_id"] == wid for a in p.get("attestations", [{"work_id": p["work_id"]}]))}
            for aid in dichter or {w["author_id"]}:   # an anthology counts its poets, not its editor
                b["authors"].add(self.data["authors"].get(aid, {}).get("name", "?"))
        out = []
        for year in sorted(buckets):
            b = buckets[year]
            b["authors"] = sorted(b["authors"])
            out.append(b)
        return out


    # ------------------------------------------------ compatibility layer

    def as_contributions(self) -> List[Dict]:
        """Yield corpus poems in the shape the older UI pages expect.

        Library, Visualize and Corpus were written against
        `tajik_corpus/contributions/*.json`, a per-poem file dump the new
        single-write path no longer produces. Rather than duplicate storage,
        the corpus projects itself into that shape on read. Batches now group
        by work, which is more meaningful than by upload file.
        """
        out: List[Dict] = []
        for p in self.data["poems"]:
            work = self.work_of(p)
            author = self.data["authors"].get(p["author_id"], {})
            out.append({
                "contribution_id": p["id"],
                "poem_id": p["id"],
                "title": p.get("title", ""),
                "raw_text": p.get("text", ""),
                "normalized_text": p.get("text", ""),
                "analysis": p.get("analysis", {}),
                "features": p.get("features", {}),
                "attestations": p.get("attestations", []),
                "tags": self._tags_for(p),
                "upload_batch_id": p.get("work_id"),
                "source_filename": work.get("title", "unknown"),
                "volume_metadata": {
                    "author": author.get("name"),
                    "collection": work.get("title"),
                    "year": work.get("publication_year") or work.get("composition_year"),
                    "publisher": work.get("publisher"),
                    "source_type": work.get("source_type"),
                    "is_draft": work.get("is_draft", False),
                },
                "metadata": {
                    "volume_title": work.get("title"),
                    "volume_year": work.get("publication_year"),
                    "content_hash": p.get("text_sha256", "")[:16],
                    "contributor": p.get("contributor", {"anonymous": True}),
                },
            })
        return out

    @staticmethod
    def _tags_for(poem: Dict) -> List[str]:
        f = poem.get("features", {})
        tags = []
        if f.get("meter") and f["meter"] != "unknown":
            tags.append(f"meter:{f['meter']}")
        if f.get("stanza_form"):
            tags.append(f"form:{form_label(f['stanza_form'])}")
        if f.get("meter_status"):
            tags.append(f"status:{f['meter_status']}")
        if f.get("has_radif"):
            tags.append("radif")
        return tags

# ------------------------------------------------------------------ features

VALIDIERUNG = WURZEL / "data" / "validierung"
UNKLAR = {"?", "ocr"}


def reading_records(ordner: Path = VALIDIERUNG) -> Dict[str, Tuple[str, str]]:
    """Readings keyed by text hash: (label, source).

    source 'human': the hand count in
    'Stille Stürme', appendix B (dilorom_handzaehlung.json), and review rows marked
    geprueft_von_mensch. source 'llm': review rows read by a language model and not checked
    by a person, and the Farzona samples (farzona_metrum_gold.json), also scanned by a language
    model. A human reading always outranks an LLM reading; between readings of the same
    source a definite label outranks an unclear one ('?', 'ocr'), otherwise the later one wins.
    Label: metre family, 'geb' (bound, family not read) or 'frei'."""
    out: Dict[str, Tuple[str, str]] = {}

    def setze(sha, label, quelle):
        alt = out.get(sha)
        if alt:
            if alt[1] == "human" and quelle != "human":
                return
            if alt[1] == quelle and label in UNKLAR and alt[0] not in UNKLAR:
                return
        out[sha] = (label, quelle)

    r = ordner / "review.jsonl"
    if r.exists():
        for zeile in r.read_text(encoding="utf-8").splitlines():
            if zeile.strip():
                d = json.loads(zeile)
                setze(d["sha256"], d["label"], "human" if d.get("geprueft_von_mensch") else "llm")
    g = ordner / "farzona_metrum_gold.json"
    if g.exists():
        for stichprobe in json.loads(g.read_text(encoding="utf-8")).get("stichproben", {}).values():
            for d in stichprobe:
                setze(d["sha256"], d["label"], "llm")
    h = ordner / "dilorom_handzaehlung.json"
    if h.exists():
        for d in json.loads(h.read_text(encoding="utf-8")).get("labels", []):
            setze(d["sha256"], d["label"], "human")
    return out


BINDUNGEN = ("klassisch", "nimai", "silben", "ohne")


def reading_bindings(ordner: Path = VALIDIERUNG) -> Dict[str, Tuple[str, Optional[str]]]:
    """Metrical binding read by hand, keyed by text hash: (binding, metre family or None).

    binding: 'klassisch' (ʿarūż, lines of one measure), 'nimai' (one foot, free number of feet),
    'silben' (syllable-counting, no ʿarūż metre) or 'ohne' (no metre). Only rows of review.jsonl
    checked by a person that name a binding; the later row wins."""
    out: Dict[str, Tuple[str, Optional[str]]] = {}
    r = ordner / "review.jsonl"
    if r.exists():
        for zeile in r.read_text(encoding="utf-8").splitlines():
            if zeile.strip():
                d = json.loads(zeile)
                if d.get("geprueft_von_mensch") and d.get("bindung") in BINDUNGEN:
                    out[d["sha256"]] = (d["bindung"], d.get("familie") or None)
    return out


def label_of_binding(bindung: str, familie: Optional[str] = None) -> str:
    """The label of review.jsonl that a binding stands for: classical verse is bound (its family, or 'geb'),
    syllable-counting verse is bound without an ʿarūż metre ('geb'), Nimāʾī verse and verse without a
    metre are free verse."""
    if bindung == "klassisch":
        return familie or "geb"
    return "geb" if bindung == "silben" else "frei"


def is_nimai(f: Dict) -> bool:
    """Free verse on a repeated foot: by the reading where one names the binding, otherwise free verse in
    which at least 70 % of the lines repeat one foot."""
    if f.get("meter_status") != "free_verse":
        return False
    if f.get("binding_read"):
        return f["binding_read"] == "nimai"
    return (f.get("foot_share") or 0) >= 0.7


def certainty(f: Dict) -> Optional[float]:
    """Certainty of the computed status: distance of the deciding quantities to the nearest
    threshold of the free-verse rules, in steps of 0.1 (= 10 percentage points), capped at 1.
    0 = on a threshold, 1 = at least 10 points away from every threshold. A poem without a
    found metre whose status is 'detection_failed' gets 0. None if the quantities are missing."""
    if f.get("line_deviation") is None:
        return None
    if (f.get("meter_status_auto") or f.get("meter_status")) == "detection_failed":
        return 0.0
    abw, kurz, ant = f["line_deviation"], f.get("short_lines") or 0.0, f.get("meter_share") or 0.0
    if f.get("meter") in (None, "", "unknown"):
        d = [abs(abw - 0.1)]
    else:
        d = [abs(ant - s) for s in (0.4, 0.75, 0.9)] + [abs(abw - 0.2), abs(kurz - 0.15)]
        if f.get("lines") in (3, 4):
            d.append(abs(ant - 0.7))   # short-poem rule (analyzer._kurzgedicht_ungleich)
    return round(min(1.0, min(d) / 0.1), 2)


def add_hand_reading(sha: str, label: str, poem_id: str = "", reviewer: str = "",
                     ordner: Path = VALIDIERUNG, bindung: Optional[str] = None,
                     familie: Optional[str] = None) -> None:
    """Append a reading by hand (label 'frei', 'geb', a metre family or '?') to review.jsonl; with a
    binding (BINDUNGEN) also that and, for classical and Nimāʾī verse, the family read."""
    from datetime import date
    zeile = {"id": poem_id, "label": label, "runde": "hand", "reviewer": reviewer or "hand",
             "geprueft_von_mensch": True, "datum": date.today().isoformat(), "sha256": sha,
             "wazan_version": software_version()}
    if bindung in BINDUNGEN:
        zeile["bindung"] = bindung
        if familie and bindung in ("klassisch", "nimai"):
            zeile["familie"] = familie
    with open(ordner / "review.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(zeile, ensure_ascii=False) + "\n")


def add_scansion_reading(sha: str, zeilen, poem_id: str = "", reviewer: str = "",
                         ordner: Path = VALIDIERUNG) -> int:
    """Store a scansion by hand: zeilen = [(line text, computed L/S/X, by hand L/S/X)]. Only the
    line hash is stored, never the text. Returns the number of lines written."""
    from datetime import date
    n = 0
    with open(ordner / "skansion.jsonl", "a", encoding="utf-8") as fh:
        for i, (text, ist, soll) in enumerate(zeilen):
            if not soll or "?" in soll:
                continue
            fh.write(json.dumps({"id": poem_id, "sha256": sha, "vers": i, "vers_sha256": text_hash(text),
                                 "soll": soll, "errechnet": ist, "reviewer": reviewer or "hand",
                                 "datum": date.today().isoformat(), "wazan_version": software_version()},
                                ensure_ascii=False) + "\n")
            n += 1
    return n



def apply_reading_check(data: Dict, records: Optional[Dict[str, Tuple[str, str]]] = None,
                        bindungen: Optional[Dict[str, Tuple[str, Optional[str]]]] = None) -> int:
    """A reading outranks the computation.

    features.meter_status_auto keeps the analyzer's result; features.meter_status is the
    result; features.meter_status_source is 'human', 'llm' or 'automatic'. Unclear labels
    ('?', 'ocr') leave the computed result in place. 'geb' (bound, family not read) gives
    'identified' if the analyzer found a metre, else 'detection_failed' -- never free verse.
    Returns the number of poems decided by a reading."""
    if bindungen is None:
        bindungen = reading_bindings() if records is None else {}
    records = reading_records() if records is None else records
    n = 0
    for p in data.get("poems", []):
        f = p.setdefault("features", {})
        auto = f.get("meter_status_auto") or f.get("meter_status")
        f["meter_status_auto"] = auto
        lab, quelle = records.get(p.get("text_sha256"), (None, None))
        if lab and lab not in UNKLAR:
            if lab == "frei":
                f["meter_status"] = "free_verse"
            elif lab == "geb":
                f["meter_status"] = "identified" if f.get("meter") not in (None, "", "unknown") else "detection_failed"
            else:
                f["meter_status"] = "identified"
            f["meter_family_read"] = None if lab in ("frei", "geb") else lab
            f["meter_status_source"] = quelle
            # the binding read by hand belongs to a reading by hand of the same text
            bindung, familie = bindungen.get(p.get("text_sha256"), (None, None)) if quelle == "human" else (None, None)
            if bindung and label_of_binding(bindung, familie) == lab:
                f["binding_read"] = bindung
                if bindung == "nimai":
                    f["meter_family_read"] = familie
            else:
                f.pop("binding_read", None)
            n += 1
        else:
            f["meter_status"] = auto
            f.pop("meter_family_read", None)
            f.pop("binding_read", None)
            f["meter_status_source"] = "automatic"
    return n


def extract_features(analysis: Dict) -> Dict:
    """Flatten the analysis into a queryable feature row.

    The old corpus stored five fields and dropped everything else, including
    MTLD — the one metric the MA thesis actually argues from. Everything here
    is already computed by the analyzer; it was simply never persisted.
    """
    structural = analysis.get("structural", {}) or {}
    content = analysis.get("content", {}) or {}
    quality = analysis.get("quality_metrics", {}) or {}

    fv = quality.get("free_verse_analysis") or {}
    aruz = structural.get("aruz_analysis", {}) or {}
    radif = structural.get("radif_analysis", {}) or {}
    syllables = structural.get("syllables_per_line", []) or []

    meter = clean_enum(aruz.get("identified_meter") or "unknown")
    form = clean_enum(structural.get("stanza_structure") or "unknown")

    if structural.get("is_free_verse") is True and os.environ.get("TPA_ALTER_STATUS") != "1":
        # free verse wins; a recognised metre stays in 'meter' as the metrical base (Nimaʾi)
        meter_status = "free_verse"
    elif meter and meter != "unknown":
        meter_status = "identified"
    elif form in ("free_verse", "free verse") and (structural.get("is_free_verse") is not False
                                                  or os.environ.get("TPA_ALTER_STATUS") == "1"):
        meter_status = "free_verse"
    else:
        meter_status = "detection_failed"

    mean_syl = sum(syllables) / len(syllables) if syllables else None
    if syllables and len(syllables) > 1:
        var = sum((s - mean_syl) ** 2 for s in syllables) / len(syllables)
    else:
        var = None


    return {
        "lines": structural.get("lines"),
        "words": content.get("total_words"),
        "unique_words": content.get("unique_words"),
        # The analyzer stores MTLD under the misleading name
        # `lexical_diversity` (its docstring even says "type-token ratio",
        # which it is not — it is McCarthy & Jarvis MTLD). Persist it under
        # the correct name so the metric the thesis argues from is queryable.
        "mtld": content.get("lexical_diversity"),
        "stanza_form": form_label(form),
        "meter": meter,
        "meter_status": meter_status,
        "meter_status_auto": meter_status,
        "meter_errors": quality.get("meter_errors"),  # lines whose metre analysis failed with an error
        # end rhyme: a feature beside meter_status, not part of it (src/wazan/endreim.py)
        "end_rhyme": (quality.get("end_rhyme") or {}).get("class"),
        "end_rhyme_share": (quality.get("end_rhyme") or {}).get("share"),
        "meter_share": structural.get("meter_share"),
        "line_deviation": structural.get("line_deviation"),
        "short_lines": structural.get("short_lines"),
        "foot_base": structural.get("foot_base"),
        "foot_share": structural.get("foot_share"),
        "rhyme_pattern": structural.get("rhyme_pattern"),
        "has_radif": bool(radif.get("radif_present")),
        "radif_text": radif.get("radif_text") or None,
        "syllables_mean": round(mean_syl, 2) if mean_syl is not None else None,
        "syllables_variance": round(var, 2) if var is not None else None,
        "line_length_min": min(syllables) if syllables else None,
        "line_length_max": max(syllables) if syllables else None,
        "enjambment_score": fv.get("enjambement_score"),
        "line_variation_score": fv.get("line_variation_score"),
    }


def analyse_eintragen(poem: Dict[str, Any], analyzer) -> None:
    """Analyse poem['text'] anew and store analysis, features and provenance (version and rules hash).
    An error is stored as {'error': ...} and leaves the poem with status detection_failed."""
    from dataclasses import asdict
    try:
        poem["analysis"] = json.loads(json.dumps(asdict(analyzer.analyze_poem(poem["text"])), default=str))
    except Exception as ex:  # noqa: BLE001 - kept in the poem, counted by the check pipeline
        poem["analysis"] = {"error": str(ex)[:200]}
    poem["features"] = extract_features(poem["analysis"])
    poem["analysed_with"] = software_version()
    poem["analysed_rules"] = regelstand()["hash"]
