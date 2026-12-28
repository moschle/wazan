#!/usr/bin/env python3
"""
Knowledge export for wazan.

Two-layer data policy:

  LAYER 1 — PRIVATE (never online):
    Full poem texts: master.json with `text` fields, data/*.txt volumes,
    tajik_corpus/contributions/, the poetry library. These stay local and
    are covered by .gitignore and .dockerignore. The complete research
    state can be exported as a portable snapshot archive
    (`export_snapshot`) for backup or hand-over to collaborators within a
    defined research group (§ 60d UrhG scope) — by file, not by repo.

  LAYER 2 — PUBLIC (shareable):
    Derived features only (`export_public_features`): stable SHA-256 text
    hashes, incipit (first line, max. 60 chars, for scholarly
    identification), bibliographic metadata and the full analysis layer
    (meter, rhyme, radif words, syllable counts, MTLD, ...), plus
    word counts pooled per work (`vocabulary_by_work`, `not_in_lexicon_by_work`)
    for analyses of vocabulary over time. Texts cannot be reconstructed
    from this export.

Usage (CLI, from the repository folder):
    PYTHONPATH=src python -m wazan.knowledge_export features   # -> tajik_corpus/exports/features_public.json
    PYTHONPATH=src python -m wazan.knowledge_export snapshot   # -> snapshots/knowledge_snapshot_<date>.tar.gz
    PYTHONPATH=src python -m wazan.knowledge_export restore snapshots/knowledge_snapshot_2026-08-10.tar.gz
"""

import hashlib
import json
import logging
import sys
import shutil
import tarfile
import unicodedata
from datetime import datetime, date
from pathlib import Path
from typing import Dict, Optional

from wazan import WURZEL

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger("knowledge_export")

ROOT = WURZEL
CORPUS = ROOT / "tajik_corpus" / "corpus" / "corpus.json"
MASTER = CORPUS  # backwards-compatible alias
EXPORT_DIR = ROOT / "tajik_corpus" / "exports"
SNAPSHOT_DIR = ROOT / "snapshots"

# Everything that constitutes the private research state.
SNAPSHOT_PATHS = [
    "tajik_corpus/corpus/corpus.json",
    "tajik_corpus",
    "tajik_poetry_library",
    "data/dilorom_*.txt",   # all textual witnesses (T, B, E, K)
    "data/poems.txt",
    "data/shahnama.txt",
    "data/wortfelder.json",
    "exports",
]

# Excluded from snapshots by default: derivable or huge (word list ~400 MB).
SNAPSHOT_EXCLUDE_LARGE = ["data/tajik_corpus.txt", "data/tajik_lexicon.json"]

# Fields that may never appear in a public export.
PRIVATE_POEM_FIELDS = {"text", "raw_text", "normalized_text", "lines", "body", "beitext", "motto", "unsicherheiten"}

# The per-poem `analysis` block is NOT publishable as-is. Two of its fields
# carry the wording itself: `rhyme_scheme` lists the final word of every line
# in order, and `content.word_frequencies` is a full bag of words. Together
# they reconstruct a usable skeleton of the poem. The public export therefore
# ships the aggregated `features` row plus a numeric whitelist only.
PUBLIC_ANALYSIS_KEYS = {
    # no second free-verse flag (is_free_verse, stanza_structure) beside features.meter_status,
    # and no measures without a stated basis (prosodic_consistency, persian_arabic_ratio)
    "structural": {"syllables_per_line", "avg_syllables", "syllable_std_dev",
                   "rhyme_pattern", "meter_share"},
    "quality_metrics": {"free_verse_analysis"},
    # numbers only: no word lists from the content block
    "content": {"total_words", "unique_words", "lexical_diversity"},
}
# Version of the public format (independent of the corpus schema): 3.1.0 = stanza_form without
# 'free_verse', no neologism_count / is_free_verse / prosodic_consistency / persian_arabic_ratio,
# not_in_lexicon_by_work instead of neologisms_by_work, metadata.software_version and exported_with.
PUBLIC_SCHEMA_VERSION = "3.1.0"
# Feature fields that are not published (neologism_count was the number of words missing from
# the lexicon, cut off at 10: not a count of neologisms).
UNPUBLISHED_FEATURES = {"neologism_count"}
# Words rarer than this are dropped from the shared frequency list: hapax
# legomena are what make a text identifiable.
VOCAB_MIN_COUNT = 3

import re as _re
from collections import Counter as _Counter
_WORD = _re.compile(r"[^\W\d_]+")


def _tokens(text: str):
    return [w.lower() for w in _WORD.findall(unicodedata.normalize("NFC", text or ""))]


def _vocabulary_by_work(poems: list) -> dict:
    """Word counts per work (volume, manuscript ...), not per poem.

    Pooled over a whole work the order of words is gone and no poem can be
    rebuilt, but vocabulary can still be compared across works, authors and
    years (loanwords, archaisms, neologisms). Words that occur fewer
    than VOCAB_MIN_COUNT times in the whole corpus are dropped.
    """
    total = _Counter()
    per_poem = []
    for p in poems:
        toks = _tokens(p.get("text", ""))
        total.update(toks)
        works = [a.get("work_id") for a in p.get("attestations") or []] or [p.get("work_id")]
        per_poem.append((works, _Counter(toks)))
    out = {}
    for works, cnt in per_poem:
        for wid in dict.fromkeys(filter(None, works)):  # attestation order, not hash order
            bucket = out.setdefault(wid, _Counter())
            for w, c in cnt.items():
                if total[w] >= VOCAB_MIN_COUNT:
                    bucket[w] += c
    return {wid: dict(c.most_common()) for wid, c in out.items()}


def _not_in_lexicon_by_work(poems: list) -> dict:
    """Words the analyzer did not find in data/tajik_lexicon.json, pooled per work (at most 10 per
    poem). Not neologisms: misspellings, OCR errors and rare inflected forms are included."""
    out = {}
    for p in poems:
        neo = ((p.get("analysis") or {}).get("content") or {}).get("neologisms") or []
        works = [a.get("work_id") for a in p.get("attestations") or []] or [p.get("work_id")]
        for wid in dict.fromkeys(filter(None, works)):  # attestation order, not hash order
            out.setdefault(wid, _Counter()).update(w.lower() for w in neo)
    return {wid: dict(c.most_common()) for wid, c in out.items()}


def _public_analysis(analysis: dict) -> dict:
    out = {}
    for section, allowed in PUBLIC_ANALYSIS_KEYS.items():
        block = analysis.get(section) or {}
        kept = {k: v for k, v in block.items() if k in allowed}
        if kept:
            out[section] = kept
    aruz = (analysis.get("structural") or {}).get("aruz_analysis") or {}
    if aruz:
        out.setdefault("structural", {})["aruz_analysis"] = {
            k: v for k, v in aruz.items()
            if k in {"identified_meter", "confidence", "pattern_accuracy",
                     "detected_pattern", "expected_pattern"}
        }
    return out


# How much of a poem the published deviations between its printings (attestations[].stellen) may quote
# together, as a share of its words; the wording beyond it needs research access.
MAX_QUOTED_SHARE = 1 / 3


def _wortzahl(text) -> int:
    return len(_re.findall(r"[^\W\d_]+", str(text or "")))


def _zitate_begrenzen(poem: dict) -> None:
    """Keep the deviations of all printings of a poem as quotations up to MAX_QUOTED_SHARE, short ones first.

    A passage printed alike in several volumes counts once, a pair (earlier, later wording) with its longer
    side. Of a passage left out the attestation keeps the length only: stellen_gesperrt, pairs of word counts."""
    belege = [a for a in poem.get("attestations") or [] if a.get("stellen")]

    def laenge(paar):
        return max(_wortzahl(x) for x in paar)
    rest = ((poem.get("features") or {}).get("words") or 0) * MAX_QUOTED_SHARE
    frei = set()
    for paar in sorted({tuple(s) for a in belege for s in a["stellen"]}, key=lambda s: (laenge(s), s)):
        if laenge(paar) <= rest:
            rest -= laenge(paar)
            frei.add(paar)
    for a in belege:
        gesperrt = [[_wortzahl(x) for x in s] for s in a["stellen"] if tuple(s) not in frei]
        a["stellen"] = [s for s in a["stellen"] if tuple(s) in frei]
        if gesperrt:
            a["stellen_gesperrt"] = (a.get("stellen_gesperrt") or []) + gesperrt


def _im_wortlaut(stelle: str, text: str) -> str:
    """A passage kept as levelled words (abgleich.woerter) as the text prints it, ' / ' at a line break;
    the levelled words where the text does not have them in this order."""
    from wazan.abgleich import woerter
    gesucht, orte, da = stelle.split(), [], []
    for m in _re.finditer(r"[^\W\d_]+", text or ""):
        da += woerter(m.group())
        orte += [m.span()] * (len(da) - len(orte))
    n = len(gesucht)
    i = next((i for i in range(len(da) - n + 1) if da[i:i + n] == gesucht), None) if n else None
    if i is None:
        return stelle
    return _re.sub(r"\s*\n\s*", " / ", text[orte[i][0]:orte[i + n - 1][1]])


def clean_public(public: dict) -> dict:
    """Bring a public export to the published schema: one free-verse decision (meter_status),
    stanza_form without 'free_verse', no unpublished fields. Idempotent; also applied to exports
    written by earlier versions. metadata.software_version (the code that computed the
    classifications) is never filled in here: if it is not known, it stays 'unknown'.
    metadata.exported_with is the code that wrote or cleaned the file, exported_with_rules its rules
    (switches, data files, one hash: corpus_core.regelstand)."""
    from wazan.corpus_core import form_label, regelstand, software_version
    for p in public.get("poems", []):
        f = p.get("features") or {}
        for k in UNPUBLISHED_FEATURES:
            f.pop(k, None)
        if "stanza_form" in f:
            f["stanza_form"] = form_label(f["stanza_form"])
        if "analysis" in p:
            p["analysis"] = _public_analysis(p["analysis"])
        _zitate_begrenzen(p)
    stats = public.get("statistics") or {}
    if isinstance(stats.get("by_form"), dict):
        neu: dict = {}
        for k, v in stats["by_form"].items():
            neu[form_label(k)] = neu.get(form_label(k), 0) + v
        stats["by_form"] = neu
    if "neologisms_by_work" in public:
        public["not_in_lexicon_by_work"] = public.pop("neologisms_by_work")
    meta = public.setdefault("metadata", {})
    meta.setdefault("software_version", "unknown")
    meta["exported_with"] = software_version()
    meta["exported_with_rules"] = regelstand()
    public["schema_version"] = PUBLIC_SCHEMA_VERSION
    return public


def _normalize(text: str) -> str:
    """Normalization used for stable hashing: NFC, collapsed whitespace."""
    text = unicodedata.normalize("NFC", text or "")
    return " ".join(text.split())


def text_hash(text: str) -> str:
    """Stable identifier of a poem text without revealing it."""
    return hashlib.sha256(_normalize(text).encode("utf-8")).hexdigest()


def _incipit(text: str, max_len: int = 60) -> str:
    """First line, truncated — standard scholarly identification."""
    from wazan.corpus_core import incipit
    return incipit(text, max_len)


def _strip_private(obj):
    """Recursively remove private text fields from nested structures."""
    if isinstance(obj, dict):
        # a field named like a private text field is dropped only if it holds text;
        # counts such as features.lines (number of lines) stay
        return {k: _strip_private(v) for k, v in obj.items()
                if k not in PRIVATE_POEM_FIELDS or isinstance(v, (int, float, bool)) or v is None}
    if isinstance(obj, list):
        return [_strip_private(v) for v in obj]
    return obj


def _not_counted_entry(poem: Dict) -> Dict:
    """Public entry of a piece that counts nowhere (corpus_core.NICHT_GEZAEHLT): where it stands and what it
    is, never its wording. Named fields only: title, incipit and title_as_given of a one-line piece are its text."""
    text = poem.get("text", "")
    return {"id": poem["id"], "form": poem["form"], "author_id": poem.get("author_id"), "work_id": poem.get("work_id"),
            "attestations": [{k: a[k] for k in ("work_id", "page") if a.get(k) is not None}
                             for a in poem.get("attestations") or []],
            "lines": (poem.get("features") or {}).get("lines"),
            "text_sha256": poem.get("text_sha256") or (text_hash(text) if text else None)}


def export_public_features(master_path: Path = MASTER,
                           out_path: Optional[Path] = None) -> Path:
    """Create the copyright-safe public feature export from master.json."""
    if not master_path.exists():
        raise FileNotFoundError(f"{master_path} not found")

    from wazan.corpus_core import NICHT_GEZAEHLT, oeffentlich
    master = oeffentlich(json.loads(master_path.read_text(encoding="utf-8")))   # volumes marked nur_lokal stay here
    poems_out, nicht_gezaehlt = [], []
    for poem in master.get("poems", []):
        # aphorisms are no poems: a list of their own, so that nobody counts them as poems by mistake
        if poem.get("form") in NICHT_GEZAEHLT:
            nicht_gezaehlt.append(_not_counted_entry(poem))
            continue
        full_text = poem.get("text", "")
        clean = _strip_private(poem)
        for beleg, privat in zip(clean.get("attestations") or [], poem.get("attestations") or []):
            if beleg.get("stellen"):  # quoted as printed, not in the levelled spelling of the comparison
                beleg["stellen"] = [[_im_wortlaut(a, full_text), _im_wortlaut(b, privat.get("text"))]
                                    for a, b in beleg["stellen"]]
        clean["text_sha256"] = poem.get("text_sha256") or (
            text_hash(full_text) if full_text else None)
        clean["incipit"] = poem.get("incipit") or _incipit(full_text)
        if "analysis" in clean:
            clean["analysis"] = _public_analysis(clean["analysis"])
        durchsicht = (clean.get("typografie") or {}).pop("durchsicht", None)
        if durchsicht:  # the corrected words are verse text: publish only counts per kind
            arten = {}
            for d in durchsicht:
                arten[d.get("art", "")] = arten.get(d.get("art", ""), 0) + 1
            clean["typografie"]["durchsicht_seitenbild"] = arten
        if clean.get("textkorrektur"):  # joined word pieces are verse text: publish the number only
            clean["textkorrektur"] = [{k: (len(v) if k == "paare" else v) for k, v in d.items()}
                                      for d in clean["textkorrektur"]]
        poems_out.append(clean)

    # Authors and works travel with the data: without them the feature rows
    # cannot be grouped, compared or placed in time by anyone downstream.
    try:
        from wazan.corpus_core import Corpus
        c = Corpus(ROOT / "tajik_corpus")
        c.data = oeffentlich(c.data)
        stats, timeline = c.statistics(), c.timeline()
    except Exception:                                        # pragma: no cover
        stats, timeline = master.get("statistics", {}), []

    public = {
        "schema_version": master.get("schema_version", "3.0.0"),
        "metadata": {
            **master.get("metadata", {}),
            "export_type": "public_features",
            "export_date": datetime.now().isoformat(timespec="seconds"),
            "note": ("Derived data only. Poem texts are identified by "
                     "SHA-256 hash and incipit; full texts are not part "
                     "of this export."),
            "license": "CC-BY-4.0 (derived data)",
        },
        "statistics": stats,
        "timeline": timeline,
        "authors": master.get("authors", {}),
        "works": master.get("works", {}),
        "vocabulary": {w: c for w, c in (master.get("vocabulary") or {}).items()
                       if c >= VOCAB_MIN_COUNT},
        "vocabulary_by_work": _vocabulary_by_work(master.get("poems", [])),
        "not_in_lexicon_by_work": _not_in_lexicon_by_work(master.get("poems", [])),
        "not_counted": nicht_gezaehlt,
        "poems": poems_out,
    }
    # the classifications were computed when the poems were analysed, not now: keep what the corpus
    # records (metadata.software_version of master.json), else 'unknown'
    # poems without an analysis computed nothing and are left out; analysed poems without a stamp are older
    versionen = {p.get("analysed_with") for p in master.get("poems", []) if p.get("analysis")}
    if None in versionen and len(versionen) > 1:  # older poems without a stamp next to stamped ones
        public["metadata"]["software_version"] = "mixed: see poems[].analysed_with"
        # poems without analysed_with: the version master.json records for the corpus (not for unanalysed poems)
        public["metadata"]["software_version_unstamped"] = master.get("metadata", {}).get(
            "software_version", "unknown")
    elif None in versionen or not versionen:
        public["metadata"]["software_version"] = master.get("metadata", {}).get("software_version", "unknown")
    elif len(versionen) == 1:
        public["metadata"]["software_version"] = versionen.pop()
    else:
        public["metadata"]["software_version"] = "mixed: see poems[].analysed_with"
    clean_public(public)

    out_path = out_path or EXPORT_DIR / "features_public.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(public, ensure_ascii=False, indent=1),
                        encoding="utf-8")

    # Hard guarantee: no private field survived.
    dumped = out_path.read_text(encoding="utf-8")
    parsed = json.loads(dumped)
    for poem in parsed["poems"]:
        leaked = PRIVATE_POEM_FIELDS & set(poem)
        if leaked:
            out_path.unlink()
            raise RuntimeError(f"Private fields leaked into export: {leaked}")
        analysis = poem.get("analysis") or {}
        for section in analysis.values():
            if not isinstance(section, dict):
                continue
            for bad in ("rhyme_scheme", "word_frequencies", "radif_words",
                        "neologisms", "archaisms"):
                if bad in section:
                    out_path.unlink()
                    raise RuntimeError(f"Wording-bearing field leaked: {bad}")

    logger.info("Public feature export: %s (%d poems, no full texts)",
                out_path, len(poems_out))
    return out_path


def export_snapshot(out_dir: Path = SNAPSHOT_DIR) -> Path:
    """Bundle the complete private research state into one archive."""
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = date.today().isoformat()
    out_path = out_dir / f"knowledge_snapshot_{stamp}.tar.gz"

    manifest = {"created": datetime.now().isoformat(timespec="seconds"),
                "contents": [], "tool": "knowledge_export.py"}

    with tarfile.open(out_path, "w:gz") as tar:
        for pattern in SNAPSHOT_PATHS:
            matches = sorted(ROOT.glob(pattern)) if "*" in pattern else [ROOT / pattern]
            if "*" in pattern and not matches:
                logger.warning("No match for snapshot pattern: %s", pattern)
            for p in matches:
                if not p.exists():
                    logger.warning("Missing from snapshot: %s", p.name)
                    continue
                rel_name = str(p.relative_to(ROOT))
                tar.add(p, arcname=rel_name)
                manifest["contents"].append(rel_name)
        manifest_bytes = json.dumps(manifest, indent=1).encode("utf-8")
        info = tarfile.TarInfo("SNAPSHOT_MANIFEST.json")
        info.size = len(manifest_bytes)
        import io
        tar.addfile(info, io.BytesIO(manifest_bytes))

    logger.info("Knowledge snapshot: %s (%.1f MB)", out_path,
                out_path.stat().st_size / 1e6)
    return out_path


# top-level names a snapshot may contain (see SNAPSHOT_PATHS)
ERLAUBT = {Path(p).parts[0] for p in SNAPSHOT_PATHS} | {"SNAPSHOT_MANIFEST.json"}


def restore_snapshot(archive: Path, target: Path = ROOT, sicherung: Optional[Path] = None) -> int:
    """Restore a snapshot archive into the working directory. With sicherung, every file the archive
    replaces is first copied there under its path; returns how many files were kept that way."""
    gesichert = 0
    archive = Path(archive)
    if not archive.exists():
        raise FileNotFoundError(archive)
    with tarfile.open(archive, "r:gz") as tar:
        # Refuse path traversal, links and special files before extracting anything.
        ziel = Path(target).resolve()
        for member in tar.getmembers():
            if not (member.isfile() or member.isdir()):
                raise RuntimeError(f"Unsupported entry in archive: {member.name}")
            if not (ziel / member.name).resolve().is_relative_to(ziel):
                raise RuntimeError(f"Unsafe path in archive: {member.name}")
            if Path(member.name).parts[0] not in ERLAUBT:
                raise RuntimeError(f"Unexpected path in archive: {member.name}")
        # extract member by member to the checked path (no links, no paths outside the target)
        for member in tar.getmembers():
            pfad = (ziel / member.name).resolve()
            if not pfad.is_relative_to(ziel):
                raise RuntimeError(f"Unsafe path in archive: {member.name}")
            if member.isdir():
                pfad.mkdir(parents=True, exist_ok=True)
                continue
            pfad.parent.mkdir(parents=True, exist_ok=True)
            if sicherung is not None and pfad.is_file():
                kopie = Path(sicherung) / pfad.relative_to(ziel)
                kopie.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(pfad, kopie)
                gesichert += 1
            quelle = tar.extractfile(member)
            if quelle is None:
                raise RuntimeError(f"Unreadable entry in archive: {member.name}")
            with quelle, open(pfad, "wb") as aus:
                shutil.copyfileobj(quelle, aus)
    logger.info("Snapshot restored into %s", target)
    return gesichert


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "features"
    if cmd == "features":
        export_public_features()
    elif cmd == "snapshot":
        export_snapshot()
    elif cmd == "restore" and len(sys.argv) > 2:
        restore_snapshot(Path(sys.argv[2]))
    else:
        print(__doc__)
        sys.exit(1)
