#!/usr/bin/env python3
"""
wazan: analysis of metre, form, rhyme and vocabulary of a Tajik poem.

Syllables and weights (PersianTajikPhonetics, ClassicalPhonology), metre per line against the Persian
hemistich patterns of persian_meters.py (AruzMeterAnalyzer), rhyme, radīf and stanza form
(RhymeRadifAnalyzer, EnhancedRadifDetector, StanzaFormDetector), metre and free verse per poem
(StructuralAnalyzer, EnhancedTajikPoemAnalyzer), vocabulary and MTLD (ContentAnalyzer).
The rules are described in README (Method) and on the method page of the app.
"""

import os
import re
import json
import logging
import unicodedata
import statistics
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Set
from enum import Enum


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# =============================================================================
# POEM PREPROCESSOR - Title/Dedication Detection
# =============================================================================


# Soviet typesetting, typewriters and early computer fonts often lacked the Tajik ӯ and set the
# Belarusian/Uzbek ў instead. ў is read as ӯ for the analysis only; the stored text stays as printed.
# Letters of the old 8-bit encodings (њ ќ љ ї ѓ) are not mapped: in the OCR texts of the corpus they are
# mostly recognition noise, not encoded letters. й is a letter of its own in Tajik and is left alone.
# TPA_OHNE_U_ANGLEICH=1 switches this off (earlier behaviour).
_ERSATZZEICHEN = str.maketrans("ўЎ", "ӯӮ")
# ѐ (е with grave) for ё: an encoding of some Tajik fonts and of ParsTranslit's texts (пиѐда, дарѐ);
# the corpus has none. TPA_OHNE_IO_ANGLEICH=1 switches it off. Typography rules of 18 Dec 2026.
_IO_ERSATZ = str.maketrans("ѐЀ", "ёЁ")
# й for ӣ: the same substitution, at the end of a word after a consonant, where Tajik has no й
# (чй, ҳастй). TPA_OHNE_I_ANGLEICH=1 switches it off. Typography rules of 18 Dec 2026.
_I_ERSATZ = re.compile(r"(?<=[бвгғджзклмнпрстфхҳчҷшқБВГҒДЖЗКЛМНПРСТФХҲЧҶШҚ])([йЙ])(?![\w])")
# Latin letters that look like Cyrillic ones, inside a word with Cyrillic letters (OCR, typing).
# TPA_OHNE_LATEIN_ANGLEICH=1 switches it off.
_LATEIN = str.maketrans("aeopcxyAEOPCXYKMHBT", "аеорсхуАЕОРСХУКМНВТ")
_KYR = re.compile(r"[а-яёӣӯҳқғҷА-ЯЁӢӮҲҚҒҶ]")
_WORT = re.compile(r"\w+")  # linear; the Latin test is done per word
_LAT = re.compile(r"[a-zA-Z]")


def _latein_angleichen(m):
    w = m.group(0)
    return w.translate(_LATEIN) if _LAT.search(w) and _KYR.search(w) else w


def angleichen(text: str) -> str:
    """Read substitute letters as the Tajik ones: ў as ӯ, final й after a consonant as ӣ,
    Latin look-alikes inside Cyrillic words as Cyrillic. The stored text is not changed."""
    if not isinstance(text, str):
        return text
    if os.environ.get("TPA_OHNE_U_ANGLEICH") != "1":
        text = text.translate(_ERSATZZEICHEN)
    if os.environ.get("TPA_OHNE_IO_ANGLEICH") != "1":
        text = text.translate(_IO_ERSATZ)
    if os.environ.get("TPA_OHNE_I_ANGLEICH") != "1":
        text = _I_ERSATZ.sub(lambda m: "ӣ" if m.group(1) == "й" else "Ӣ", text)
    if os.environ.get("TPA_OHNE_LATEIN_ANGLEICH") != "1":
        text = _WORT.sub(_latein_angleichen, text)
    return text


def _einzeilig(text) -> str:
    """Poem text for a log line: line breaks removed, so a text cannot forge log entries."""
    return str(text).replace("\r", " ").replace("\n", " ")

class PoemPreprocessor:
    """
    Preprocessor to clean poems before analysis.
    Detects and removes titles, dedications, and epigraphs.
    """
    
    # Patterns for title detection
    TITLE_PATTERNS = [
        r'^[А-ЯҒӢҚӮҲҶЁЪ\s\-–—]+$',  # All caps Cyrillic (with special chars)
        r'^[\d]+[\.\)]\s*',           # Numbered: "1. " or "1)"
        r'^\*{3,}$',                   # Stars
        r'^-{3,}$',                    # Dashes
        r'^={3,}$',                    # Equals
        r'^#{1,3}\s+',                 # Markdown headers
    ]
    
    # Words that indicate dedication/epigraph
    DEDICATION_MARKERS = [
        'ба ', 'барои ', 'тақдим ', 'бахшида ', 'ёдгор',
        'ба ёди ', 'ба муносибати ', 'пешкаш ',
        'Ba ', 'Baroi ', 'Taqdim ', 'Peshkash '
    ]
    
    # Epigraph indicators
    EPIGRAPH_PATTERNS = [
        r'^\s*\(.*\)\s*$',           # In parentheses
        r'^\s*\[.*\]\s*$',           # In brackets  
        r'^\s*«.*»\s*$',             # In guillemets
        r'^\s*".*"\s*$',             # In quotes
        r'^\s*_.+_\s*$',             # Italic markers
        r'^—\s*.+$',                 # Starting with em-dash (attribution)
    ]
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.PoemPreprocessor")
    
    def is_title_line(self, line: str, position: int = 0) -> bool:
        """
        Detect if a line is a title or heading.
        
        Criteria:
        1. Matches title patterns (all caps, numbered, etc.)
        2. First line AND short without punctuation
        3. Title case and very short
        """
        line = line.strip()
        
        if not line:
            return False
        
        # Check regex patterns
        for pattern in self.TITLE_PATTERNS:
            if re.match(pattern, line):
                return True
        
        # First line heuristics
        if position == 0:
            words = line.split()
            word_count = len(words)
            
            # All uppercase and short (1-5 words)
            if line.isupper() and word_count <= 5:
                return True
            
            # Very short (1-3 words) without sentence-ending punctuation
            if word_count <= 3 and line[-1] not in '.!?،؛:':
                return True
            
            # Short line with no lowercase letters (likely title)
            if word_count <= 4 and not any(c.islower() for c in line if c.isalpha()):
                return True
        
        # Second line can also be title if very short
        if position == 1:
            words = line.split()
            if len(words) <= 2 and line.isupper():
                return True
        
        return False
    
    def is_dedication_line(self, line: str) -> bool:
        """Detect dedication lines"""
        line_stripped = line.strip()
        
        if not line_stripped:
            return False
        
        # Starts with dedication marker
        if os.environ.get("TPA_ALTE_WIDMUNG") != "1":
            # "Ба"/"Барои" open countless verses: a dedication names someone (capitalised word or
            # устод/ёди ...), is short and does not continue the sentence (no trailing comma)
            w = line_stripped.strip('()"«»“”*').split()
            if not w or len(w) > 8 or line_stripped.rstrip()[-1:] in ",;":
                return False
            kopf = w[0].lower()
            if kopf not in ("ба", "барои", "тақдим", "бахшида", "пешкаш", "ёдгор", "ba", "baroi"):
                return False
            rest = w[1:]
            if not rest:
                return False
            nomen = {"устод", "устоди", "ёди", "хотираи", "муносибати", "падарам", "модарам",
                     "дӯстам", "хоҳарам", "бародарам", "шоир", "шоира", "ҳамсарам", "фарзандам"}
            return rest[0][:1].isupper() or rest[0].lower() in nomen
        for marker in self.DEDICATION_MARKERS:
            if line_stripped.lower().startswith(marker.lower()):
                # Check if it's reasonably short (likely dedication)
                if len(line_stripped.split()) <= 12:
                    return True
        
        return False
    
    def is_epigraph_line(self, line: str) -> bool:
        """Detect epigraph/motto lines"""
        line_stripped = line.strip()
        
        if not line_stripped:
            return False
        
        for pattern in self.EPIGRAPH_PATTERNS:
            if re.match(pattern, line_stripped):
                return True
        
        return False
    
    
    # OCR noise from the page margin at the start of a line: only non-letters (| ) ; ] digits), one
    # or two letters closed by ) ; ] (б) Ё; Ба]), a letter with digits (Б5) or a lone lowercase
    # consonant (no Tajik word); the line must go on
    # with a capital letter. The poem text itself (and its hash) stays unchanged.
    _RAND = re.compile(r"^[ \t]*(?:[|;:)\]\[(0-9]+|[^\W\d_]{1,2}[);\]]|[^\W\d_][0-9]+|[бвгдҷзйклмнпрстфхцчшщҳқғ])[ \t]+(?=[^\W\d_])")

    @classmethod
    def randzeichen_weg(cls, text: str) -> str:
        out = []
        for l in text.split("\n"):
            m = cls._RAND.match(l)
            out.append(l[m.end():] if m and l[m.end()].isupper() else l)
        return "\n".join(out)

    _MOTTO = re.compile(r'^\s*[«"“„].*[»"”“]\s*[.!?…]*\s*$')
    _KLAMMER = re.compile(r'^\s*[(\[].*[)\]]\s*$')

    def kopf(self, zeilen: List[str]) -> int:
        """How many of the first lines are no verse. Only a printed heading (capitals only, at most six words, or a
        heading pattern such as a number), a dedication (Ба/Барои + name, short), a line wholly in brackets, and a
        quotation with a short attribution under it count, among the first four lines; the first line that is none
        of these is the first verse, and nothing after it is removed. A short first line is a verse (until 2.5.4 a
        first line under about five words counted as a title and was left out of the analysis)."""
        n = 0
        while n < min(4, len(zeilen)):
            z = zeilen[n].strip()
            buchst = [ch for ch in z if ch.isalpha()]
            if buchst and all(ch.isupper() for ch in buchst) and len(z.split()) <= 6:
                n += 1                                    # heading in capitals (also with ! or ?)
            elif any(re.match(m, z) for m in self.TITLE_PATTERNS):
                n += 1
            elif self.is_dedication_line(z) or self._KLAMMER.match(z):
                n += 1
            elif self._MOTTO.match(z) and n + 1 < len(zeilen) - 1 and len(zeilen[n + 1].split()) <= 4 \
                    and not self._MOTTO.match(zeilen[n + 1]):
                n += 2                                    # motto and its author
            else:
                break
        return n

    def extract_poem_body(self, text: str) -> dict:
        """The poem body without the lines before the first verse (kopf): heading, dedication, motto.

        Returns:
            dict with title (the first line left out, if any), body_lines, body, counts
        """
        if os.environ.get("TPA_MIT_RANDZEICHEN") != "1":
            text = self.randzeichen_weg(text)
        zeilen = [l.strip() for l in text.split('\n') if l.strip()]
        k = self.kopf(zeilen)
        rumpf = zeilen[k:]
        return {'title': zeilen[0] if k else '', 'dedication': '', 'epigraph': '', 'body_lines': rumpf,
                'body': '\n'.join(rumpf), 'original': text, 'original_line_count': len(zeilen),
                'effective_line_count': len(rumpf), 'metadata_lines': list(range(k)), 'lines_removed': k}
    

# =============================================================================
# ENUMS
# =============================================================================

class SyllableWeight(Enum):
    """Prosodic weight classification for output"""
    HEAVY = "—"  # Long syllable
    LIGHT = "∪"  # Short syllable
    ANCEPS = "×"  # Variable weight
    UNKNOWN = "?"  # Uncertain weight

class SyllableType(Enum):
    """Internal type of syllable based on weight and context for prosody"""
    LIGHT = "light"      # CV (short vowel, open syllable)
    HEAVY = "heavy"      # CVV (long vowel/diphthong) or CVC (closed syllable)
    ANCEPS = "anceps"    # Can be either Light or Heavy depending on context/foot position
    UNKNOWN = "unknown"  # Could not be determined

class MeterConfidence(Enum):
    """Confidence levels for meter identification"""
    HIGH = "high"  # >90% pattern match
    MEDIUM = "medium"  # 70-90% pattern match
    LOW = "low"  # 50-70% pattern match
    NONE = "none"  # <50% pattern match


class StanzaForm(Enum):
    """Classical Persian/Tajik poetic forms"""
    GHAZAL = "ghazal"
    QASIDA = "qasida"
    QASIDA_WITH_RADIF = "qasida_with_radif"
    GHAZAL_WITH_RADIF = "ghazal_with_radif"
    RUBAI = "rubai"
    MASNAVI = "masnavi"
    QITA = "qita"
    MUKHAMMAS = "mukhammas"
    MUSADDAS = "musaddas"
    TARJI_BAND = "tarji_band"
    TARKIB_BAND = "tarkib_band"
    MUSTAZAD = "mustazad"
    FREE_VERSE = "free_verse"
    UNKNOWN = "unknown"

# =============================================================================
# DATACLASSES
# =============================================================================

@dataclass
class AnalysisConfig:
    """Configuration for poetry analysis"""
    lexicon_path: str = 'data/tajik_lexicon.json'
    min_poem_length: int = 10
    max_neologisms: int = 10
    min_title_length: int = 3
    max_title_length: int = 50
    high_confidence_threshold: float = 0.90
    medium_confidence_threshold: float = 0.70
    low_confidence_threshold: float = 0.50



@dataclass
class PoemData:
    """Data structure for a single poem"""
    title: str
    content: str
    poem_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

@dataclass
class InternalSyllable:
    """Detailed internal structure of a syllable for prosodic analysis"""
    text: str
    onset: str          # Initial consonant cluster
    nucleus: str        # Vowel or diphthong
    coda: str           # Final consonant cluster
    is_long_vowel: bool
    is_diphthong: bool
    is_closed: bool     # Has coda consonant(s)
    
    @property
    def weight(self) -> SyllableType:
        """Determine syllable weight based on structure"""
        if self.is_closed or self.is_long_vowel or self.is_diphthong:
            return SyllableType.HEAVY
        return SyllableType.LIGHT

@dataclass
class ProsodicSyllable:
    """Represents a syllable with prosodic information"""
    text: str
    weight: SyllableWeight
    position: int = 0



@dataclass
class RhymeAnalysis:
    """Advanced rhyme analysis results"""
    qafiya: str                     # The rhyming consonant(s) + vowel (قافیه)
    radif: str                      # Repeated refrain after rhyme (ردیف)
    rawi: str                       # The main rhyme consonant (روی)
    phonetic_rhyme: str             # Phonetic representation
    rhyme_type: str                 # perfect, imperfect, eye-rhyme, etc.
    rhyme_position: str = "end"
    confidence: float = 0.0

@dataclass
class RadifAnalysis:
    """Results of Radīf (refrain) detection"""
    radif_present: bool
    radif_text: str
    radif_words: List[str]          # Individual words in radif
    radif_frequency: float          # Percentage of lines with radif
    qafiya_pattern: str             # The qāfiya pattern (e.g., "-ون")
    lines_with_radif: List[int]     # Line indices with radif
    lines_without_radif: List[int]  # Line indices without radif
    cleaned_lines: List[str] = field(default_factory=list)  # Lines with radif removed

@dataclass
class AruzAnalysis:
    """Results of ʿArūḍ meter analysis - REVISED"""
    identified_meter: str
    meter_arabic: str                           # Arabic script name
    pattern_match: str                          # Foot sequence description
    full_pattern: str                           # Complete syllable pattern
    confidence: MeterConfidence
    pattern_accuracy: float
    variations_detected: List[str]              # Zihāfāt used
    line_scansion: List[ProsodicSyllable]       # Detailed syllable breakdown
    caesura_positions: List[int] = field(default_factory=list)
    feet_breakdown: List[Any] = field(default_factory=list)
    alternative_meters: List[Tuple[str, float]] = field(default_factory=list)
    raster: str = ""                            # full_pattern with l/s where the lexicon names a length (TPA_LAENGEN=weich)

@dataclass
class StructuralAnalysis:
    """Enhanced structural analysis results - REVISED"""
    lines: int
    syllables_per_line: List[int]
    syllable_patterns: List[List[ProsodicSyllable]]
    aruz_analysis: AruzAnalysis
    rhyme_scheme: List[RhymeAnalysis]
    rhyme_pattern: str
    radif_analysis: RadifAnalysis
    stanza_structure: StanzaForm
    avg_syllables: float
    syllable_std_dev: float                     # Standard deviation
    meter_confidence: MeterConfidence
    foot_base: Optional[str] = None             # foot most printed lines repeat (possible Nimaʾi basis)
    foot_share: float = 0.0                     # share of lines (>= 4 positions) that fit foot_base

@dataclass
class ContentAnalysis:
    """Content analysis results including lexical features"""
    word_frequencies: List[Tuple[str, int]]
    neologisms: List[str]
    archaisms: List[str]
    lexical_diversity: float                    # MTLD (McCarthy & Jarvis 2010), not a type-token ratio
    total_words: int
    unique_words: int
    persian_arabic_ratio: float                 # Ratio of Persian/Arabic loanwords

@dataclass

class ModernVerseMetrics:
    """Metrics for modern/free verse poetry"""
    enjambement_count: int = 0
    enjambement_ratio: float = 0.0
    line_length_variation: float = 0.0  # CV of syllables per line

@dataclass
class EnhancedStructuralAnalysis(StructuralAnalysis):
    """Enhanced structural analysis with modern metrics"""
    modern_metrics: Optional[ModernVerseMetrics] = None
    is_free_verse: bool = False
    meter_share: float = 0.0  # share of lines in the identified basic measure (0 without metre)
    line_deviation: float = 0.0  # share of lines > 30 % off the median length (free-verse rule)
    short_lines: float = 0.0  # share of lines < 60 % of the median length (free-verse rule)

@dataclass
class ComprehensiveAnalysis:
    """Complete analysis results"""
    structural: EnhancedStructuralAnalysis
    content: ContentAnalysis
    quality_metrics: Dict[str, Any]
    corpus_ready: bool = False
    contribution_id: Optional[str] = None


# =============================================================================
# PHONETICS
# =============================================================================

class PersianTajikPhonetics:
    """Comprehensive Persian/Tajik phonetic analyzer"""

    def __init__(self):
        # IPA mapping for Tajik/Persian
        self.phoneme_map = {
            # Consonants (Cyrillic)
            'б': 'b', 'п': 'p', 'т': 't', 'ҷ': 'ʤ', 'ч': 'ʧ',
            'х': 'x', 'д': 'd', 'р': 'r', 'з': 'z', 'ж': 'ʒ',
            'с': 's', 'ш': 'ʃ', 'ғ': 'ʁ', 'ф': 'f', 'қ': 'q',
            'к': 'k', 'г': 'g', 'л': 'l', 'м': 'm', 'н': 'n',
            'в': 'v', 'ҳ': 'h', 'й': 'j',
            # Vowels (Cyrillic)
            'а': 'a', 'о': 'ɔ', 'у': 'u', 'э': 'e', 'и': 'i',
            'ӣ': 'iː', 'ӯ': 'ɵː', 'я': 'ja', 'ю': 'ju', 'ё': 'jɔ',
            'е': 'e',
            # Arabic script consonants
            'ب': 'b', 'پ': 'p', 'ت': 't', 'ث': 's', 'ج': 'ʤ', 'چ': 'ʧ',
            'ح': 'ħ', 'خ': 'x', 'د': 'd', 'ذ': 'z', 'ر': 'r', 'ز': 'z',
            'ژ': 'ʒ', 'س': 's', 'ش': 'ʃ', 'ص': 's', 'ض': 'z', 'ط': 't',
            'ظ': 'z', 'ع': 'ʔ', 'غ': 'ɣ', 'ف': 'f', 'ق': 'q', 'ک': 'k',
            'گ': 'g', 'ل': 'l', 'م': 'm', 'ن': 'n', 'و': 'w', 'ه': 'h',
            'ی': 'j',
        }

        self.vowels = set('аоуэиӣӯяюёеАОУЭИӢӮЯЮЁЕ')
        self.long_vowels = set('ӣӯӢӮ')
        self.short_vowels = {'а', 'е', 'и', 'о', 'у', 'э', 'А', 'Е', 'И', 'О', 'У', 'Э'}
        # Complete Tajik consonant set (lowercase + uppercase)
        self.consonants = set('бвгғджзйклмнпрстфхҳчҷшъьқБВГҒДЖЗЙКЛМНПРСТФХҲЧҶШЪЬҚ')
        self.sonorous = set('рлмнвйРЛМНВЙ')
        self.diphthongs = {'ай', 'ой', 'уй', 'ей', 'ӯй', 'ав', 'ов', 'Ай', 'Ой', 'Уй', 'Ей', 'Ӯй', 'Ав', 'Ов', 'Ев'}
        self.diphthongs_ipa = {'aj', 'aw', 'oj', 'ej'}


    def _to_ipa(self, text: str) -> str:
        """Convert to IPA transcription"""
        result = []
        i = 0
        while i < len(text):
            char = text[i]
            
            # Check for diphthongs first (Cyrillic)
            if i + 1 < len(text):
                digraph = text[i:i+2]
                if digraph in self.diphthongs:
                    if digraph.endswith('й'):
                        result.append(self.phoneme_map.get(digraph[0], digraph[0]) + 'j')
                    elif digraph.endswith('в'):
                        result.append(self.phoneme_map.get(digraph[0], digraph[0]) + 'w')
                    i += 2
                    continue
            
            if char in self.phoneme_map:
                result.append(self.phoneme_map[char])
            elif char.isspace():
                result.append(' ')
            else:
                result.append(char)
            i += 1
        return ''.join(result)

    def _syllabify(self, text: str) -> List[Tuple[int, str]]:
        """
        Syllabify text according to Persian/Tajik phonological rules.
        
        This implementation combines:
        1. Correct word-final consonant cluster handling
        2. Maximal Onset Principle (MOP)
        3. Sonority Sequencing Principle for cluster splitting
        """
        text = unicodedata.normalize('NFC', text)
        
        # Process word by word for correct boundary handling
        words = self._split_text_into_words(text)
        all_syllables = []
        
        for word_start, word in words:
            word_syls = self._syllabify_single_word(word.lower())
            for rel_pos, syl in word_syls:
                all_syllables.append((word_start + rel_pos, syl))
        
        return all_syllables
    
    def _split_text_into_words(self, text: str) -> List[Tuple[int, str]]:
        """Split text into words with their positions"""
        words = []
        i = 0
        while i < len(text):
            # Skip non-word characters
            while i < len(text) and (text[i].isspace() or text[i] in '.,;:!?،؛؟«»()-–—\'"'):
                i += 1
            if i >= len(text):
                break
            # Collect word
            word_start = i
            while i < len(text) and not text[i].isspace() and text[i] not in '.,;:!?،؛؟«»()-–—\'"':
                i += 1
            if i > word_start:
                words.append((word_start, text[word_start:i]))
        return words
    
    def _syllabify_single_word(self, word: str) -> List[Tuple[int, str]]:
        """Syllabify a single word"""
        if not word:
            return []
        
        all_vowels = self.vowels | {'я', 'ю', 'ё'}
        all_vowels_lower = {v.lower() for v in all_vowels}
        diphthongs_lower = {d.lower() for d in self.diphthongs}
        consonants_lower = {c.lower() for c in self.consonants}
        sonorous_lower = {s.lower() for s in self.sonorous}
        
        # Valid onset clusters in Persian/Tajik (limited set)
        # Persian and Tajik allow no consonant cluster at the start of a syllable: чанд-ро, ман-дро is wrong
        # (Lautlehre, 18 Dec 2026). TPA_ANLAUTCLUSTER=1 restores the clusters of European languages.
        valid_onset_clusters = {'пр', 'бр', 'тр', 'др', 'кр', 'гр', 'фр', 'пл', 'бл', 'кл', 'гл', 'фл', 'сл'} \
            if os.environ.get("TPA_ANLAUTCLUSTER") == "1" else set()
        
        # Find all vowel/nucleus positions
        vowel_positions = []
        i = 0
        while i < len(word):
            # Check for diphthong first
            if i + 1 < len(word) and word[i:i+2] in diphthongs_lower:
                vowel_positions.append((i, i + 2))
                i += 2
            elif word[i] in all_vowels_lower:
                vowel_positions.append((i, i + 1))
                i += 1
            else:
                i += 1
        
        # No vowels found - return whole word as single unit
        if not vowel_positions:
            return [(0, word)] if word else []
        
        # Build syllables by determining split points between vowels
        syllables = []
        prev_end = 0
        
        for idx, (v_start, v_end) in enumerate(vowel_positions):
            is_last = (idx == len(vowel_positions) - 1)
            
            if is_last:
                # Last syllable: include everything to end of word
                syllables.append((prev_end, word[prev_end:]))
            else:
                # Find consonants between this vowel and next
                next_v_start = vowel_positions[idx + 1][0]
                consonants = word[v_end:next_v_start]
                
                # Determine split point
                split = self._find_consonant_split_point(consonants, consonants_lower, 
                                                         sonorous_lower, valid_onset_clusters)
                if consonants and word[next_v_start] in "ёяю" and os.environ.get("TPA_JOTIERT") != "0":
                    # ё, я, ю after a consonant bring their own onset y (дарё = dar-yā, шаҳрёр = šahr-yār):
                    # the consonants before them close the syllable before. Default since the classical
                    # syllable weights (TPA_JOTIERT=0 switches it off): development share 91.9 -> 92.2 %,
                    # prose pieces bound unchanged (before the sharper weights it raised them, 36.0 -> 36.8 %)
                    split = len(consonants)
                syl_end = v_end + split
                syllables.append((prev_end, word[prev_end:syl_end]))
                prev_end = syl_end
        
        return syllables
    
    def _find_consonant_split_point(self, consonants: str, consonants_set: set,
                                     sonorous_set: set, valid_onsets: set) -> int:
        """
        Find optimal split point in a consonant cluster between syllables.
        
        Rules:
        1. No consonants → split at 0 (next vowel starts new syllable)
        2. One consonant → goes to onset of next syllable (split at 0)
        3. Two+ consonants → apply sonority and onset constraints
        """
        n = len(consonants)
        
        if n == 0:
            return 0
        
        if n == 1:
            # Single consonant becomes onset of next syllable
            return 0
        
        if n == 2:
            c1, c2 = consonants[0], consonants[1]
            
            # Sonorous + Obstruent → sonorous stays in coda (e.g., дил-бар)
            if c1 in sonorous_set and c2 not in sonorous_set:
                return 1
            
            # Valid onset cluster → both go to next syllable
            if consonants in valid_onsets:
                return 0
            
            # Default for 2 consonants: first stays in coda
            return 1
        
        # 3+ consonants: without onset clusters only the last consonant opens the next syllable (разм-гоҳ)
        if not valid_onsets:
            return n - 1
        last_two = consonants[-2:]
        
        # Check if last two form valid onset
        if last_two in valid_onsets:
            return n - 2
        
        # Sonorous + Obstruent at end
        if consonants[-2] in sonorous_set and consonants[-1] not in sonorous_set:
            return n - 2
        
        # Default: only last consonant goes to next syllable
        return n - 1


    def _decompose_syllable(self, syllable: str) -> Optional[InternalSyllable]:
        """
        Decompose a syllable into onset, nucleus, and coda.
        Determines if the syllable is heavy or light.
        """
        syllable = unicodedata.normalize('NFC', syllable.strip().lower())
        if not syllable:
            return None
        
        all_vowels = self.vowels | {'я', 'ю', 'ё'}
        
        # Find nucleus position
        nucleus_start = -1
        nucleus_end = -1
        nucleus = ""
        is_long = False
        is_diphthong = False
        
        i = 0
        while i < len(syllable):
            # Check for diphthong
            if i + 1 < len(syllable):
                potential = syllable[i:i+2]
                if potential in {d.lower() for d in self.diphthongs}:
                    nucleus_start = i
                    nucleus_end = i + 2
                    nucleus = potential
                    is_diphthong = True
                    break
            
            # Check for single vowel
            if syllable[i] in {v.lower() for v in all_vowels}:
                nucleus_start = i
                nucleus_end = i + 1
                nucleus = syllable[i]
                is_long = syllable[i] in {v.lower() for v in self.long_vowels}
                break
            
            i += 1
        
        if nucleus_start == -1:
            return None
        
        onset = syllable[:nucleus_start]
        coda = syllable[nucleus_end:]
        is_closed = len(coda) > 0 and all(c in {x.lower() for x in self.consonants} for c in coda)
        
        return InternalSyllable(
            text=syllable,
            onset=onset,
            nucleus=nucleus,
            coda=coda,
            is_long_vowel=is_long,
            is_diphthong=is_diphthong,
            is_closed=is_closed
        )


# =============================================================================
# CLASSICAL PHONOLOGY FOR ʿARŪḍ
# =============================================================================

class ClassicalPhonology:
    """
    Handles phonological analysis specifically for ʿArūḍ prosody.
    Determines the weight (Light, Heavy, Anceps) of syllables.
    """

    def __init__(self):
        self.phonetics = PersianTajikPhonetics()
        self.logger = logging.getLogger(f"{__name__}.ClassicalPhonology")
        
        # Vowel classifications (Cyrillic Tajik)
        # Tajik Cyrillic: о = classical ā and е = classical ē/ī are always long in prosody;
        # а is short; и and у are ambiguous (i/ī, u/ū) and treated as short unless closed.
        # Old behaviour (о/е short except a word list): TPA_KURZES_O=1.
        if os.environ.get("TPA_KURZES_O") == "1":
            self.short_vowels = set('аеиоуэ')
            self.long_vowels = set('ӣӯ')
        else:
            self.short_vowels = set('аиуэ')
            self.long_vowels = set('ӣӯое')
        self.compound_vowels = {'я': 'a', 'ю': 'u', 'ё': 'o'}
        
        # Diphthongs that make syllables heavy
        self.diphthongs = {'ай', 'ой', 'уй', 'ей', 'ӯй', 'ав', 'ов'}
        
        # Consonants for coda detection
        self.consonants = set('бвгғджзйклмнпрстфхҳчҷшъьқ')
        
        # Special cases where 'о' represents Persian long 'ā'
        # Expanded list covering common words with Arabic/Persian long ā
        self.long_o_words = {
            # Core words with long ā
            'ҷон', 'ҷонон', 'осмон', 'замон', 'ҷаҳон', 'ватан', 'забон',
            'дӯстон', 'шоирон', 'инсон', 'армон', 'даҳон', 'нишон',
            # Family and people
            'модар', 'подшоҳ', 'шоҳ', 'меҳмон',
            # Nature and objects
            'боғ', 'моҳ', 'гоҳ', 'коҳ', 'роҳ', 'чоҳ',
            # Abstract concepts
            'ором', 'хоб', 'ном', 'ҷом', 'бод', 'дод', 'ёд', 'шод',
            # Compound endings
            'хона', 'бона', 'донишгоҳ', 'меҳмонхона',
            # Common nouns
            'китоб', 'ҷавоб', 'савоб', 'асос', 'хос',
            # More plurals
            'занон', 'мардон', 'бачагон', 'пирон', 'ҷавонон',
            'дилон', 'гулон', 'ситорагон', 'фариштагон'
        }
        
        # Suffixes that indicate long ā in the final syllable
        # Used for dynamic detection of plurals and other derived forms
        self.long_o_suffixes = {'он', 'гон', 'ён', 'ҳо', 'гоҳ'}

    def analyze_syllable(
        self,
        syllable_text: str,
        context: Optional[Dict[str, Any]] = None
    ) -> SyllableType:
        """
        Determine the prosodic type of a syllable.
        
        Args:
            syllable_text: The syllable text
            context: Optional context with 'position_in_line', 'total_syllables', 
                    'is_final', 'word' (the full word this syllable belongs to)
        
        Returns:
            SyllableType: LIGHT, HEAVY, or ANCEPS
        """
        syllable_text = unicodedata.normalize('NFC', syllable_text.strip().lower())
        
        if not syllable_text:
            return SyllableType.UNKNOWN
        
        context = context or {}
        
        try:
            internal = self._decompose_syllable(syllable_text)
            if internal is None:
                self.logger.warning(f"Could not decompose syllable: {syllable_text}")
                return SyllableType.UNKNOWN
            
            # === Rule 1: Line-final syllable is ALWAYS Anceps in classical prosody ===
            # This is a fundamental rule of ʿArūḍ: the last syllable of a line
            # can be scanned as either heavy or light regardless of its actual weight.
            # This rule must be checked FIRST, before any other weight determination.
            if context.get('is_final', False):
                return SyllableType.ANCEPS
            
            # === Rule 2: Closed syllable (CVC+) is ALWAYS Heavy ===
            if internal.is_closed:
                return SyllableType.HEAVY
            
            # === Rule 3: Long vowel makes syllable Heavy ===
            if internal.is_long_vowel or internal.nucleus in self.long_vowels:
                return SyllableType.HEAVY
            
            # === Rule 4: Diphthong makes syllable Heavy ===
            if internal.is_diphthong:
                return SyllableType.HEAVY
            
            # === Rule 5: Check for Arabic/Persian long 'ā' represented as 'о' ===
            word = context.get('word', '')
            if 'о' in internal.nucleus:
                # Direct word match
                if word.lower() in self.long_o_words:
                    return SyllableType.HEAVY
                # Suffix-based detection for plurals and derived forms
                word_lower = word.lower()
                for suffix in self.long_o_suffixes:
                    if word_lower.endswith(suffix):
                        return SyllableType.HEAVY
            
            # === Rule 6: Open syllable with short vowel is Light ===
            return SyllableType.LIGHT
            
        except Exception as e:
            self.logger.error(f"Error analyzing syllable '{syllable_text}': {e}")
            return SyllableType.UNKNOWN

    def _decompose_syllable(self, syllable_text: str) -> Optional[InternalSyllable]:
        """Decompose syllable into components"""
        return self.phonetics._decompose_syllable(syllable_text)


# =============================================================================
# ZIHĀFĀT (METRICAL VARIATIONS) DEFINITIONS
# =============================================================================


# =============================================================================
# METER DEFINITIONS (16 CLASSICAL METERS)
# =============================================================================

    
# =============================================================================
# FOOT VARIANT BUILDER
# =============================================================================


# =============================================================================
# ARUZ METER ANALYZER (REVISED)
# =============================================================================

class AruzMeterAnalyzer:
    """
    Classical ʿArūḍ analyzer focusing on FOOT identification and matching.
    """

    def __init__(self, config: Optional[AnalysisConfig] = None):
        self.config = config or AnalysisConfig()
        self.fehler = 0  # lines whose metre analysis raised an error (counted per poem, see analyze_poem)
        self.phonetics = PersianTajikPhonetics()
        self.phonology = ClassicalPhonology()
        self.logger = logging.getLogger(f"{__name__}.AruzMeterAnalyzer")

    def analyze_meter(self, line: str) -> AruzAnalysis:
        """Analyze a single line of poetry for ʿArūḍ meter using foot-based approach."""
        # weights of this call only: a line without Persian weights must not show the previous line's
        self._letzte_symbole, self._letzte_silben = [], []
        try:
            clean_line = self._clean_line(angleichen(line))
            if not clean_line:
                return self._create_empty_analysis("Empty line after cleaning")

            syllable_tuples = self.phonetics._syllabify(clean_line)
            self._zeile = clean_line
            
            if not syllable_tuples:
                self.logger.warning("No syllables found in line: %s", _einzeilig(line[:50]))
                return self._create_empty_analysis("No syllables found")

            # Determine syllable weights
            syllable_weights = self._analyze_syllable_weights(syllable_tuples, clean_line)
            
            # Create prosodic syllables for output
            line_scansion = self._create_line_scansion(syllable_tuples, syllable_weights)
            
            # Persian half-verse patterns (persian_meters.py); a line without a fit stays unknown
            self._letztes_raster = ""
            pm = self._match_persian(syllable_tuples, syllable_weights)
            if pm:
                name, acc, sym = pm
                return AruzAnalysis(
                    raster=self._letztes_raster,
                    identified_meter=name, meter_arabic="", pattern_match="persisches Halbversmuster",
                    full_pattern=sym,
                    confidence=MeterConfidence.HIGH if acc >= 0.95 else MeterConfidence.MEDIUM,
                    pattern_accuracy=acc, variations_detected=[], line_scansion=line_scansion,
                    caesura_positions=[], feet_breakdown=[],
                    alternative_meters=getattr(self, "_letzte_kandidaten", []))
            return AruzAnalysis(
                raster=self._letztes_raster,
                identified_meter="unknown", meter_arabic="", pattern_match="",
                full_pattern="".join(self._letzte_symbole), confidence=MeterConfidence.NONE,
                pattern_accuracy=0.0, variations_detected=[], line_scansion=line_scansion,
                caesura_positions=[], feet_breakdown=[],
                alternative_meters=getattr(self, "_letzte_kandidaten", []))

        except Exception as e:
            self.logger.error("Meter analysis failed for line %s: %s", _einzeilig(line[:50]), e, exc_info=True)
            self.fehler += 1
            return self._create_empty_analysis(f"Analysis error: {str(e)}")

    _LAENGEN = None
    _IMMER_KURZ = {"ки", "чу", "ба"}

    def _laenge(self, pos, syl):
        """'L'/'S' for an и/у/е/э nucleus of the syllable at text position pos, from the Persian
        spelling of the word (data/vokallaengen.json, scripts/vokallaengen_bauen.py); None if the word
        is unknown or undecided. Only with TPA_LEXIKON=1."""
        if not self._mit_lexikon():
            return None
        if AruzMeterAnalyzer._LAENGEN is None:
            from wazan import WURZEL
            datei = WURZEL / "data" / "vokallaengen.json"
            if not datei.exists():
                raise FileNotFoundError(f"TPA_LEXIKON=1, aber {datei} fehlt (scripts/vokallaengen_bauen.py)")
            woerter = json.loads(datei.read_text(encoding="utf-8"))["woerter"]
            # the line cleaning drops hyphens (абзор-и): look such words up without them too
            for k, v in list(woerter.items()):
                if "-" in k:
                    woerter.setdefault(k.replace("-", ""), v)
            AruzMeterAnalyzer._LAENGEN = woerter
        z = getattr(self, "_zeile", "")
        low = syl.lower()
        k = next((i for i, c in enumerate(low) if c in "аеиоуэӣӯяюё"), None)
        if k is None or low[k] not in "иуеэ":
            return None
        p = pos + k
        a = p
        while a > 0 and (z[a - 1].isalpha() or z[a - 1] == "-"):
            a -= 1
        b = p
        while b < len(z) and (z[b].isalpha() or z[b] == "-"):
            b += 1
        wort = unicodedata.normalize("NFC", z[a:b].lower())
        e = AruzMeterAnalyzer._LAENGEN.get(wort)
        if not e:
            return None
        if p - a == len(wort) - 1 and wort[-1] in "иу":
            return None     # word-final и/у: iżāfa, conjunction, ту/чу/ду: length decided by the metre
        n = sum(1 for c in wort[:p - a] if c in "иуеэ")
        v = e[n] if n < len(e) else "?"
        return v if v in "LS" else None

    def _mit_lexikon(self):
        modus = getattr(self, "_lexikon_jetzt", None)
        return modus if modus is not None else os.environ.get("TPA_LEXIKON") == "1"

    def _match_persian(self, syllable_tuples, weights):
        """Reading with or without the vowel-length lexicon. TPA_LEXIKON=1: always with it.
        TPA_LEXIKON=auto: the lexicon only chooses between metres. A line is scanned without it
        first; only if that reading has a metre is the lexicon reading tried, and it replaces the
        first only if it has a metre too. So the lexicon never takes a metre away from a line and
        never gives one to a line that has none."""
        modus = os.environ.get("TPA_LEXIKON", "ordnen")
        if modus == "ordnen":
            # default: the reading without the lexicon stands, with all its candidates; the lexicon reading
            # only says which of them comes first. So the poem's count of lines per basic measure is the
            # same as without the lexicon, and a wrong length in the lexicon cannot take a metre away.
            r1 = self._match_persian_einmal(syllable_tuples, weights)
            weich = os.environ.get("TPA_LAENGEN") == "weich"
            if not weich and (r1 is None or len(self._letzte_kandidaten) < 2):
                return r1
            stand = (self._letzte_silben, self._letzte_symbole, self._letzte_kandidaten)
            try:
                self._lexikon_jetzt = True
                r2 = self._match_persian_einmal(syllable_tuples, weights)
                mit, sym2 = list(self._letzte_kandidaten), list(self._letzte_symbole)
            except Exception as e:   # lexicon missing or broken: keep the reading without it
                self.logger.warning("Lexikon nicht nutzbar (%s)", e)
                r2, mit, sym2 = None, [], []
            finally:
                self._lexikon_jetzt = None
            self._letzte_silben, self._letzte_symbole, self._letzte_kandidaten = stand
            ohne = dict(stand[2])
            if weich:
                # one field per syllable, the optional short of an overlong syllable stays with it: an open
                # syllable whose length the lexicon names becomes l or s, everything else stands as weighed
                # without the lexicon. The learned matching reads l and s with their own probabilities.
                kern = [x for x in sym2 if x != "o"]
                raster, k = [], 0
                for x in stand[1]:
                    if x == "o":
                        raster.append(x)
                        continue
                    y = kern[k] if k < len(kern) else x
                    k += 1
                    raster.append({"L": "l", "S": "s"}.get(y, x) if x == "u" else x)
                if k != len(kern):
                    raster = list(stand[1])
                self._letztes_raster = "".join(raster)
                if r1 is None or len(stand[2]) < 2:
                    return r1
                if os.environ.get("TPA_LAENGEN_WAHL") == "raster":   # experimental: choose by the grid alone
                    from wazan.lernabgleich import _werte
                    w = _werte(raster, set(ohne))
                    self._letzte_kandidaten = sorted(stand[2], key=lambda kd: -w.get(kd[0], (-9.0,))[0])
                    name, acc = self._letzte_kandidaten[0]
                    return name, acc, r1[2]
            vorn = [n for n, _ in mit if n in ohne]
            if r2 is not None and vorn and os.environ.get("TPA_LEXIKON_SUMME") != "0" \
                    and os.environ.get("TPA_LERNABGLEICH") != "0":
                # both readings vote: learned score without the lexicon plus learned score with it; a
                # metre the lexicon reading cannot align at all falls behind by a fixed step
                # (TPA_LERNABGLEICH=0: no learned score anywhere, the order of the lexicon reading holds)
                from wazan.lernabgleich import _werte
                w1, w2 = _werte(stand[1], set(ohne)), _werte(sym2, set(ohne))
                schritt = float(os.environ.get("TPA_LEXIKON_SCHRITT", "0.5"))
                tief = -9.0
                vorn = sorted(ohne, key=lambda n: -(w1.get(n, (tief,))[0]
                                                    + (w2[n][0] if n in w2 else w1.get(n, (tief,))[0] - schritt)))
            if r2 is None or not vorn:
                return r1
            self._letzte_kandidaten = [(n, ohne[n]) for n in vorn] + [k for k in stand[2] if k[0] not in vorn]
            name, acc = self._letzte_kandidaten[0]
            return name, acc, r1[2]
        if modus != "auto":
            return self._match_persian_einmal(syllable_tuples, weights)
        try:
            self._lexikon_jetzt = False
            r1 = self._match_persian_einmal(syllable_tuples, weights)
            if r1 is None:
                return None
            stand = (self._letzte_silben, self._letzte_symbole, self._letzte_kandidaten)
            self._lexikon_jetzt = True
            try:
                r2 = self._match_persian_einmal(syllable_tuples, weights)
            except Exception as e:   # lexicon missing or broken: keep the reading without it
                self.logger.warning("TPA_LEXIKON=auto: Lexikon nicht nutzbar (%s)", e)
                r2 = None
            if r2 is not None:
                return r2
            self._letzte_silben, self._letzte_symbole, self._letzte_kandidaten = stand
            return r1
        finally:
            self._lexikon_jetzt = None

    def _match_persian_einmal(self, syllable_tuples, weights):
        """Symbols L/S/u/X per prosodic position (overlong = L+S) and best Persian metre (>= 0.85)."""
        from wazan.persian_meters import bestes_metrum
        long_v = self.phonology.long_vowels
        sym = []
        n = len(syllable_tuples)
        dec = [self.phonology._decompose_syllable(unicodedata.normalize('NFC', syl.strip().lower()))
               for _, syl in syllable_tuples]
        regeln = os.environ.get("TPA_OHNE_VASL") != "1"
        neu = self._mit_lexikon()   # Lexikon und neue Längenregeln (кӣ/чӣ, Auslaut-а)
        scharf = os.environ.get("TPA_OHNE_SCHAERFUNG") != "1"
        quelle = []  # syllable behind every symbol and whether it ends a word (overlength: 2 symbols)
        for i, ((pos, syl), w) in enumerate(zip(syllable_tuples, weights)):
            if i:
                vorher = syllable_tuples[i - 1]
                quelle.extend([(vorher[1].strip(), vorher[0] + len(vorher[1]) != pos)] * (len(sym) - len(quelle)))
            s = dec[i]
            nxt = dec[i + 1] if i + 1 < n else None
            # ё/я/ю/е tragen ein j im Anlaut: kein vokalischer Anlaut
            vok_folgt = nxt is not None and not getattr(nxt, "onset", "x") and nxt.nucleus not in "ёяюе"
            if regeln and i < n - 1 and s is not None and s.nucleus == "ё" and not s.coda \
                    and w == SyllableType.LIGHT:
                w = SyllableType.HEAVY      # ё = jō, lang
            wortende = i + 1 < n and syllable_tuples[i + 1][0] != pos + len(syl)
            lx = self._laenge(pos, syl) if s is not None else None
            einsilbig = wortende and (i == 0 or syllable_tuples[i - 1][0] + len(syllable_tuples[i - 1][1]) != pos)
            if i == n - 1:
                sym.append("X")
            elif scharf and s is not None and not s.coda and w == SyllableType.LIGHT and (
                    (einsilbig and syl.strip().lower() in self._IMMER_KURZ)
                    or (vok_folgt and not wortende and s.nucleus == "а")):
                # ки, чу, ба are short in verse (Ganjoor development share: 97-100 % on a short position),
                # also word-internal open а before a vowel; no open length for them (TPA_OHNE_SCHAERFUNG=1: open)
                sym.append("S")
            elif regeln and vok_folgt and s is not None and s.is_diphthong and not s.coda:
                # Diphthong vor Vokal: Gleitlaut wird Anlaut (навӣ = na-vī)
                sym.append("L" if s.nucleus[:1] in long_v else "u")
            elif regeln and vok_folgt and s is not None and not s.is_diphthong and len(s.coda) >= 1 \
                    and (wortende or len(s.coda) == 1):
                # Vasl: Schlusskonsonant bindet an den vokalischen Anlaut des Folgeworts
                long_nuc = s.is_long_vowel or s.nucleus in long_v
                if lx:
                    long_nuc = lx == "L"
                sym.append("L" if (long_nuc or len(s.coda) >= 2) else ("S" if (not wortende or lx) else "u"))
                if wortende and os.environ.get("TPA_OHNE_VASL_UEBERLAENGE") != "1" \
                        and ((long_nuc and s.coda != "н") or len(s.coda) >= 2):
                    # the binding is the poet's choice, and a word that begins with ʿayn (ақл, алам) does not
                    # bind at all: an overlong syllable may keep its extra short before a vowel
                    # (дошт андар = dāš-t-an-dar beside dāš-tan-dar)
                    sym.append("o")
            elif scharf and vok_folgt and wortende and not einsilbig and s is not None and not s.coda \
                    and s.nucleus == "ӣ" and os.environ.get("TPA_OHNE_I_VOR_VOKAL") != "1":
                sym.append("u")     # final -ӣ before a vowel is often shortened (гармӣ ар = gar-mi-yar)
            elif regeln and vok_folgt and s is not None and not s.coda and w == SyllableType.LIGHT:
                # Hiat (verlorenes ʿayn/hamza, Izafa nach -ī): Laenge offen
                sym.append("L" if lx == "L" else "u")
            elif scharf and w == SyllableType.LIGHT and s is not None and not s.coda and not wortende \
                    and s.nucleus in "эю" and os.environ.get("TPA_OHNE_E_LANG") != "1":
                # open э and ю inside a word are long in verse (Эрон = Ērān, эшон = īšān; development share:
                # 442 of 442 on a long position). TPA_OHNE_E_LANG=1: short as before
                sym.append("L")
            elif scharf and w == SyllableType.LIGHT and s is not None and not s.coda and wortende \
                    and s.nucleus in "яю" and not einsilbig and os.environ.get("TPA_OHNE_AUSLAUT_A") != "1":
                sym.append("a")     # final -я/-ю (соя, рӯю): like final -а mostly short, may be long
            elif w == SyllableType.LIGHT and lx == "L" and s.nucleus == "э":
                # э long by the lexicon (Эрон = Ērān)
                sym.append("L")
                if s.coda and s.coda != "н":
                    sym.append("S")
            elif w == SyllableType.HEAVY and (neu or os.environ.get("TPA_OHNE_KICHI_OFFEN") != "1") and s is not None and not s.coda \
                    and syl.strip().lower() in ("кӣ", "чӣ") and wortende and (i == 0 or syllable_tuples[i - 1][0] + len(syllable_tuples[i - 1][1]) != pos):
                # one-syllable кӣ, чӣ: ki, či, short or long by the metre (default since 18 Dec 2026,
                # TPA_OHNE_KICHI_OFFEN=1: only with the lexicon, as before)
                sym.append("u")
            elif w == SyllableType.LIGHT and (neu or os.environ.get("TPA_OHNE_AUSLAUT_A") != "1") and s is not None \
                    and not s.coda and s.nucleus == "а" and wortende \
                    and i > 0 and syllable_tuples[i - 1][0] + len(syllable_tuples[i - 1][1]) == pos:
                # final -a of a word of two or more syllables (ҳама, тоза): mostly short, may be long ('a');
                # with the lexicon open ('u') as before
                sym.append("u" if neu else "a")
            elif w == SyllableType.HEAVY and lx == "S" and s.nucleus == "е" and not s.coda:
                sym.append("u" if wortende else "S")     # е für kurzes i (меҳр, шеър)
            elif w == SyllableType.HEAVY and lx == "S" and s.nucleus in "иуе" and len(s.coda) == 1:
                sym.append("L")                           # kurzer Vokal, eine Koda: keine Überlänge
            elif w == SyllableType.HEAVY:
                sym.append("L")
                if s is not None and s.is_diphthong and os.environ.get("TPA_OHNE_DIPHTHONG_UEBERLAENGE") != "1":
                    # long vowel + й/в (пой = pāy, рӯй = rūy, ов) before a consonant: overlong like кор;
                    # уй and ей may stand for ūy and ēy or for short vowels: overlength optional
                    d = s.nucleus.lower()
                    if d in ("ой", "ӯй", "ов") and not s.coda:
                        sym.append("S")
                    elif d in ("уй", "ей") and not s.coda:
                        sym.append("o")
                    elif s.coda and os.environ.get("TPA_OHNE_DIPHTHONG_KODA") != "1":
                        # diphthong and a consonant close the syllable twice (ҳавз, айш, қавм, хайр = CVCC):
                        # overlong like дард, but the extra short is optional, as with уй/ей: before a vowel
                        # the consonant may bind (ғайр аз = ġay-raz), and newer poets also measure хайр as one
                        # long syllable (Loiq: … ёдат ба хайр, ёдат ба хайр)
                        sym.append("o")
                if s is not None and not s.is_diphthong:
                    long_nuc = s.is_long_vowel or s.nucleus in long_v
                    if os.environ.get("TPA_OHNE_JO_UEBERLAENGE") != "1" and s.nucleus == "ё":
                        long_nuc = True     # ё = jō: overlong before a consonant like о (ёр = yār, L+S)
                    if regeln and (s.nucleus == 'ӯ' or (s.nucleus == 'е' and os.environ.get("TPA_OHNE_E_OFFEN") != "1")) \
                            and len(s.coda) == 1 and s.coda != 'н':
                        # ӯ steht auch fuer kurzes o (шӯҳрат), е fuer kurzes i (деҳ, меҳр): Ueberlaenge offen
                        sym.append("o")
                    elif (long_nuc and s.coda and s.coda != 'н') or len(s.coda) >= 2:
                        sym.append("S")
                    elif lx == "L" and s.nucleus in ('и', 'у', 'э') and len(s.coda) == 1 and s.coda != 'н':
                        sym.append("S")             # langes ī/ū vor einer Koda: Überlänge
                    elif regeln and s.nucleus in ('и', 'у') and len(s.coda) == 1 and s.coda != 'н':
                        # i/u kann ungeschriebenes ī/ū sein (pīr, nīz): Ueberlaenge offen
                        sym.append("o")
            elif w == SyllableType.LIGHT:
                # open i/u: short or long
                frei = s is not None and not s.coda and s.nucleus in ('и', 'у')
                if frei and lx == "L":
                    sym.append("L")
                elif frei and lx == "S" and not wortende:
                    sym.append("S")
                else:
                    sym.append("u" if frei else "S")
            else:
                sym.append("X")
        if syllable_tuples:
            quelle.extend([(syllable_tuples[-1][1].strip(), True)] * (len(sym) - len(quelle)))
        self._letzte_silben = quelle
        name, acc = bestes_metrum(sym)
        self._letzte_symbole = list(sym)

        from wazan.persian_meters import alle_metren
        lernmodus = os.environ.get("TPA_LERNABGLEICH", "wahl")
        if lernmodus == "streng":
            # learned matching also decides acceptance (src/wazan/lernabgleich.py; experimental, loses
            # short bound poems in the corpus); a whole bayt in one line keeps the old rule
            from wazan.lernabgleich import bewerten
            gelernt = bewerten(sym)
            if gelernt or len(sym) < 16:
                name, acc = gelernt[0] if gelernt else (None, 0.0)
                self._letzte_kandidaten = gelernt
                return (name, acc, "".join(sym)) if name else None
        self._letzte_kandidaten = alle_metren(sym, 0.85)
        if lernmodus == "wahl" and self._letzte_kandidaten:
            # default since 2.4: the 85 % rule decides whether the line has a metre, the learned
            # model which of the accepted patterns (TPA_LERNABGLEICH=0 restores the order by accuracy)
            from wazan.lernabgleich import ordnen
            self._letzte_kandidaten = ordnen(sym, self._letzte_kandidaten)
            name, acc = self._letzte_kandidaten[0]
        if name and acc >= 0.85:
            return name, acc, "".join(sym)
        return None


    def _clean_line(self, line: str) -> str:
        """Clean and normalize a line for analysis"""
        # Elision written with a hyphen, also with spaces around it (к - он, к- онро, з -ӯ): ki ān = kān,
        # one syllable (Lautlehre, 18 Dec 2026; TPA_OHNE_BINDESTRICH_ELISION=1 switches it off)
        if os.environ.get("TPA_OHNE_BINDESTRICH_ELISION") != "1":
            line = re.sub(r'(?<![\w])([бвгғджзклмнпрстфхҳчҷшқБВГҒДЖЗКЛМНПРСТФХҲЧҶШҚ])\s*[-–—]\s*(?=\w)', r'\1', line)
        # Remove punctuation except for prosodically relevant marks
        line = re.sub(r'[.,;:!?؟،؛«»()\[\]{}"\'\-]', '', line)
        if os.environ.get("TPA_JOTIERT") != "0":
            # the soft sign of the older spelling (дарьё, дуньё, бисьёр) is no sound of its own
            line = line.replace("ь", "").replace("Ь", "")
        # Normalize whitespace
        line = ' '.join(line.split())
        # Normalize Unicode
        line = unicodedata.normalize('NFC', line)
        return line.strip()

    def _analyze_syllable_weights(
        self,
        syllable_tuples: List[Tuple[int, str]],
        original_line: str = ""
    ) -> List[SyllableType]:
        """Analyze the prosodic weight of each syllable"""
        weights = []
        total = len(syllable_tuples)
        
        for i, (pos, syl_text) in enumerate(syllable_tuples):
            # Find which word this syllable belongs to
            current_word = self._find_word_at_position(original_line, pos) if original_line else ""
            
            context = {
                'position_in_line': i,
                'total_syllables': total,
                'is_final': (i == total - 1),
                'word': current_word
            }
            weight = self.phonology.analyze_syllable(syl_text, context)
            weights.append(weight)
        
        return weights
    
    def _find_word_at_position(self, line: str, pos: int) -> str:
        """Find the word that contains the character at position pos"""
        if not line or pos < 0 or pos >= len(line):
            return ""
        
        # Find word boundaries
        start = pos
        while start > 0 and not line[start - 1].isspace():
            start -= 1
        
        end = pos
        while end < len(line) and not line[end].isspace():
            end += 1
        
        return line[start:end]

    def _create_line_scansion(
        self,
        syllable_tuples: List[Tuple[int, str]],
        weights: List[SyllableType]
    ) -> List[ProsodicSyllable]:
        """Create detailed prosodic syllable information"""
        scansion = []
        
        for i, ((_, syl_text), weight) in enumerate(zip(syllable_tuples, weights)):
            # Convert SyllableType to SyllableWeight for output
            if weight == SyllableType.HEAVY:
                output_weight = SyllableWeight.HEAVY
            elif weight == SyllableType.LIGHT:
                output_weight = SyllableWeight.LIGHT
            elif weight == SyllableType.ANCEPS:
                output_weight = SyllableWeight.ANCEPS
            else:
                output_weight = SyllableWeight.UNKNOWN
            
            scansion.append(ProsodicSyllable(text=syl_text, weight=output_weight, position=i))
        
        return scansion


    def _weights_to_string(self, weights: List[SyllableType]) -> str:
        """Convert weights to symbolic string"""
        symbols = {
            SyllableType.LIGHT: "∪",
            SyllableType.HEAVY: "—",
            SyllableType.ANCEPS: "×",
            SyllableType.UNKNOWN: "?"
        }
        return " ".join(symbols.get(w, "?") for w in weights)

    def _create_empty_analysis(self, reason: str = "") -> AruzAnalysis:
        """Create an empty analysis for error cases"""
        return AruzAnalysis(
            identified_meter="unknown",
            meter_arabic="غير معروف",
            pattern_match="",
            full_pattern="",
            confidence=MeterConfidence.NONE,
            pattern_accuracy=0.0,
            variations_detected=[],
            line_scansion=[],
            caesura_positions=[],
            feet_breakdown=[],
            alternative_meters=[]
        )


# =============================================================================
# RHYME AND RADĪF ANALYZER
# =============================================================================

class RhymeRadifAnalyzer:
    """Analyzer for rhyme (Qāfiyeh) and refrain (Radīf)"""
    
    def __init__(self):
        self.phonetics = PersianTajikPhonetics()
        self.logger = logging.getLogger(f"{__name__}.RhymeRadifAnalyzer")

        # Common radīf patterns
        self.common_radif_patterns = [
            'است', 'شد', 'شود', 'کرد', 'کند', 'بود', 'نیست', 'هست',
            'می‌شود', 'می‌کند', 'خواهد شد', 'خواهد بود',
            # Tajik Cyrillic equivalents
            'аст', 'шуд', 'шавад', 'кард', 'кунад', 'буд', 'нест', 'ҳаст',
            'мешавад', 'мекунад', 'хоҳад шуд', 'хоҳад буд'
        ]
    
    def analyze_rhyme(self, line: str) -> RhymeAnalysis:
        """Analyze rhyme for a single line"""
        line = line.strip()
        
        if not line:
            return RhymeAnalysis(
                qafiya="",
                radif="",
                rawi="",
                phonetic_rhyme="",
                rhyme_type="none",
                rhyme_position=-1,
                confidence=0.0
            )
        
        # Extract words from line
        words = re.findall(r'[\wӣӯ]+', line)
        
        if not words:
            return RhymeAnalysis(
                qafiya="",
                radif="",
                rawi="",
                phonetic_rhyme="",
                rhyme_type="none",
                rhyme_position=-1,
                confidence=0.0
            )
        
        # Last word is typically the qafiya (rhyme word)
        last_word = words[-1]
        
        # rough phonetic form of the rhyme word (Cyrillic -> IPA letters), its last 4 signs compare rhymes
        phonetic = self.phonetics._to_ipa(unicodedata.normalize('NFC', last_word.lower()))
        
        # Extract rawi (the key consonant of the rhyme - usually last consonant before final vowel)
        vowels = set('аеёиоуыэюяaeiouāīūēōө')
        rawi = ""
        
        # Find rawi - last consonant
        for char in reversed(last_word.lower()):
            if char.isalpha() and char not in vowels:
                rawi = char
                break
        
        # Get phonetic ending (last 2-4 characters for rhyme matching)
        phonetic_rhyme = phonetic[-4:] if len(phonetic) >= 4 else phonetic
        
        # Determine rhyme type
        if len(last_word) <= 2:
            rhyme_type = "poor"
            confidence = 0.4
        elif rawi:
            rhyme_type = "standard"
            confidence = 0.7
        else:
            rhyme_type = "vowel"
            confidence = 0.5
        
        return RhymeAnalysis(
            qafiya=last_word,
            radif="",  # Radif is detected separately at poem level
            rawi=rawi,
            phonetic_rhyme=phonetic_rhyme,
            rhyme_type=rhyme_type,
            rhyme_position=len(words) - 1,
            confidence=confidence
        )
            


    def _get_line_ending(self, line: str, num_words: int = 3) -> str:
        """Get the last N words of a line"""
        words = line.strip().split()
        return ' '.join(words[-num_words:]) if len(words) >= num_words else line.strip()

    def _find_common_radif(self, endings: List[str]) -> Tuple[str, List[str]]:
        """Find the longest common suffix (radīf) among line endings"""
        if not endings or len(endings) < 2:
            return ("", [])
        
        # Try word-level matching first
        word_lists = [ending.split() for ending in endings]
        
        # Find common suffix words
        min_words = min(len(wl) for wl in word_lists)
        common_words = []
        
        for i in range(1, min_words + 1):
            # Check if last i words are the same across all endings
            reference = word_lists[0][-i:]
            all_match = all(wl[-i:] == reference for wl in word_lists)
            
            if all_match:
                common_words = reference
            else:
                break
        
        if common_words:
            return (' '.join(common_words), common_words)
        
        # Try character-level matching as fallback
        min_len = min(len(e) for e in endings)
        common_suffix = ""
        
        for i in range(1, min_len + 1):
            # Check if last i characters are the same
            reference = endings[0][-i:]
            all_match = all(e[-i:] == reference for e in endings)
            
            if all_match:
                common_suffix = reference
            else:
                break
        
        # Only count as radīf if it's at least 2 characters
        if len(common_suffix) >= 2:
            return (common_suffix.strip(), common_suffix.strip().split())
        
        return ("", [])

    def _analyze_qafiya_only(self, endings: List[str]) -> str:
        """Analyze qāfiya pattern when there's no radīf"""
        rhyme_sounds = [self._extract_rhyme_sound(e) for e in endings]
        
        if not rhyme_sounds:
            return ""
        
        # Find most common rhyme sound
        sound_counts = Counter(rhyme_sounds)
        most_common, count = sound_counts.most_common(1)[0]
        
        return f"-{most_common}" if most_common else ""

    def _analyze_qafiya_with_radif(self, endings: List[str], radif: str) -> str:
        """Analyze qāfiya pattern when radīf is present"""
        qafiya_parts = []
        
        for ending in endings:
            # Remove radīf to get qāfiya
            if ending.endswith(radif):
                before_radif = ending[:-len(radif)].strip()
                qafiya = self._extract_rhyme_sound(before_radif)
                qafiya_parts.append(qafiya)
            else:
                qafiya_parts.append(self._extract_rhyme_sound(ending))
        
        # Find most common pattern
        if qafiya_parts:
            sound_counts = Counter(qafiya_parts)
            most_common, _ = sound_counts.most_common(1)[0]
            return f"-{most_common}"
        
        return ""

    def _extract_rhyme_sound(self, text: str) -> str:
        """Extract the rhyming sound from text"""
        text = text.strip().lower()
        if not text:
            return ""
        
        # Get last word
        words = text.split()
        if not words:
            return ""
        
        last_word = words[-1]
        
        # Find the last vowel and everything after
        vowels = set('аеиоуэӣӯяюёaeiouāīū')
        
        last_vowel_pos = -1
        for i, char in enumerate(last_word):
            if char in vowels:
                last_vowel_pos = i
        
        if last_vowel_pos >= 0:
            return last_word[last_vowel_pos:]
        
        # Fallback: return last 2-3 characters
        return last_word[-3:] if len(last_word) >= 3 else last_word

    def _extract_qafiya(self, ending: str) -> str:
        """Extract the full qāfiya from a line ending"""
        return self._extract_rhyme_sound(ending)

    def _extract_radif_from_ending(self, ending: str) -> str:
        """Try to extract radīf from a single line ending"""
        words = ending.strip().split()
        
        # Check if last word is a common radīf
        if words:
            last_word = words[-1]
            if last_word in self.common_radif_patterns:
                return last_word
            
            # Check last two words
            if len(words) >= 2:
                last_two = ' '.join(words[-2:])
                if last_two in self.common_radif_patterns:
                    return last_two
        
        return ""

    def _extract_rawi(self, ending: str) -> str:
        """
        Extract the rawi (روی) - the main rhyme consonant.
        """
        text = ending.strip().lower()
        if not text:
            return ""
        
        words = text.split()
        if not words:
            return ""
        
        last_word = words[-1]
        vowels = set('аеиоуэӣӯяюёaeiouāīū')
        consonants = set('бвгғдежзйклмнпрстфхҳчҷшъьқbcdfghjklmnpqrstvwxyz')
        
        # Find the last consonant before final vowel(s)
        for i in range(len(last_word) - 1, -1, -1):
            char = last_word[i]
            if char in vowels:
                continue
            elif char in consonants:
                return char
        
        return ""

    def _classify_rhyme_type(self, rhyme_sound: str) -> str:
        """Classify the type of rhyme"""
        if not rhyme_sound:
            return "none"
        
        vowels = set('аеиоуэӣӯяюёaeiouāīū')
        consonants = set('бвгғдежзйклмнпрстфхҳчҷшъьқbcdfghjklmnpqrstvwxyz')
        
        vowel_count = sum(1 for c in rhyme_sound if c in vowels)
        consonant_count = sum(1 for c in rhyme_sound if c in consonants)
        
        if vowel_count >= 1 and consonant_count >= 1:
            return "perfect"  # قافیه تامه
        elif vowel_count >= 1:
            return "vowel"  # قافیه مقیده
        elif consonant_count >= 1:
            return "consonant"
        else:
            return "weak"

    def _format_rhyme_scheme(self, scheme_parts: List[str]) -> str:
        """Format rhyme scheme, grouping by couplets"""
        if not scheme_parts:
            return ""
        
        # Group by pairs (hemistichs in a couplet)
        formatted_parts = []
        for i in range(0, len(scheme_parts), 2):
            if i + 1 < len(scheme_parts):
                formatted_parts.append(f"{scheme_parts[i]}{scheme_parts[i+1]}")
            else:
                formatted_parts.append(scheme_parts[i])
        
        return ' '.join(formatted_parts)


# =============================================================================
# STANZA FORM DETECTOR
# =============================================================================

class StanzaFormDetector:
    """
    Detects the classical Persian/Tajik poetic form.
    """
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.StanzaFormDetector")
        self.rhyme_analyzer = RhymeRadifAnalyzer()
    
    def detect_form(
        self,
        lines: List[str],
        rhyme_scheme: str,
        radif_analysis: RadifAnalysis,
        syllable_counts: List[int]
    ) -> Tuple[StanzaForm, float]:
        """
        Detect the poetic form based on structural analysis.
        """
        num_lines = len(lines)
        
        if num_lines == 0:
            return (StanzaForm.UNKNOWN, 0.0)
        
        # === Check for Rubāʿī (رباعی) - exactly 4 lines ===
        if num_lines == 4:
            if self._is_rubai(rhyme_scheme, syllable_counts):
                return (StanzaForm.RUBAI, 0.9)
        
        # === Check for Ghazal/Qaṣīda patterns ===
        if self._is_ghazal_qasida_pattern(rhyme_scheme):
            # Distinguish by length and radīf presence
            num_couplets = num_lines // 2
            
            if radif_analysis.radif_present:
                if num_couplets <= 15:
                    return (StanzaForm.GHAZAL_WITH_RADIF, 0.85)
                else:
                    return (StanzaForm.QASIDA_WITH_RADIF, 0.80)
            else:
                if num_couplets <= 15:
                    return (StanzaForm.GHAZAL, 0.80)
                else:
                    return (StanzaForm.QASIDA, 0.75)
        
        # === Check for Masnavi (مثنوی) - AA BB CC pattern ===
        if self._is_masnavi_pattern(rhyme_scheme):
            return (StanzaForm.MASNAVI, 0.85)
        
        # === Check for Qiṭʿa (قطعه) - xA xA pattern without maṭlaʿ ===
        if self._is_qita_pattern(rhyme_scheme):
            return (StanzaForm.QITA, 0.75)
        
        # === Check for Mukhammas (مخمس) - 5-line stanzas ===
        if num_lines % 5 == 0 and self._is_mukhammas_pattern(rhyme_scheme):
            return (StanzaForm.MUKHAMMAS, 0.80)
        
        # === Check for Musaddas (مسدس) - 6-line stanzas ===
        if num_lines % 6 == 0 and self._is_musaddas_pattern(rhyme_scheme):
            return (StanzaForm.MUSADDAS, 0.80)
        
        # === Check for free verse (شعر آزاد) ===
        if self._is_free_verse(rhyme_scheme, syllable_counts):
            return (StanzaForm.FREE_VERSE, 0.70)
        
        return (StanzaForm.UNKNOWN, 0.5)
    
    def _is_rubai(self, rhyme_scheme: str, syllable_counts: List[int]) -> bool:
        """Check if the poem is a Rubāʿī"""
        # Rubāʿī rhyme scheme: AABA or AAAA
        scheme_letters = rhyme_scheme.replace(' ', '')
        
        if len(scheme_letters) != 4:
            return False
        
        valid_patterns = ['AABA', 'AAAA', 'ABAB']  # Classic rubāʿī patterns
        
        if scheme_letters in valid_patterns:
            # Additional check: syllable count should be consistent (typically 13)
            if syllable_counts and len(syllable_counts) == 4:
                avg = sum(syllable_counts) / 4
                variance = sum((s - avg) ** 2 for s in syllable_counts) / 4
                if variance < 4:  # Low variance indicates consistent meter
                    return True
        
        return False
    
    def _is_ghazal_qasida_pattern(self, rhyme_scheme: str) -> bool:
        """Check for Ghazal/Qaṣīda pattern: AA BA CA DA ..."""
        parts = rhyme_scheme.split()
        
        if len(parts) < 2:
            return False
        
        # First couplet should be AA (maṭlaʿ)
        if len(parts[0]) >= 2 and parts[0][0] == parts[0][1]:
            # Subsequent couplets should end with same rhyme
            rhyme_letter = parts[0][0]
            for part in parts[1:]:
                if len(part) >= 2 and part[-1] != rhyme_letter:
                    return False
            return True
        
        return False
    
    def _is_masnavi_pattern(self, rhyme_scheme: str) -> bool:
        """Check for Masnavi pattern: AA BB CC DD ..."""
        parts = rhyme_scheme.split()
        
        if len(parts) < 2:
            return False
        
        for part in parts:
            if len(part) >= 2 and part[0] != part[1]:
                return False
        
        # Check that couplets have different rhymes
        unique_rhymes = set(part[0] for part in parts if part)
        return len(unique_rhymes) > 1
    
    def _is_qita_pattern(self, rhyme_scheme: str) -> bool:
        """Check for Qiṭʿa pattern: xA xA xA ... (no maṭlaʿ)"""
        parts = rhyme_scheme.split()
        
        if len(parts) < 2:
            return False
        
        # First couplet should NOT have matching rhymes (unlike Ghazal)
        if len(parts[0]) >= 2 and parts[0][0] == parts[0][1]:
            return False
        
        # Second hemistich of each couplet should rhyme
        rhyme_letter = parts[0][-1] if parts[0] else ''
        for part in parts:
            if len(part) >= 1 and part[-1] != rhyme_letter:
                return False
        
        return True
    
    def _is_mukhammas_pattern(self, rhyme_scheme: str) -> bool:
        """Check for Mukhammas pattern: AAAAB CCCDB EEEAB ..."""
        # Simplified check
        scheme_letters = rhyme_scheme.replace(' ', '')
        if len(scheme_letters) < 5:
            return False
        
        # Each 5-line stanza should have specific pattern
        for i in range(0, len(scheme_letters), 5):
            stanza = scheme_letters[i:i+5]
            if len(stanza) == 5:
                # First 4 lines should rhyme with each other
                if not (stanza[0] == stanza[1] == stanza[2] == stanza[3]):
                    return False
        
        return True
    
    def _is_musaddas_pattern(self, rhyme_scheme: str) -> bool:
        """Check for Musaddas pattern: 6-line stanzas"""
        scheme_letters = rhyme_scheme.replace(' ', '')
        if len(scheme_letters) < 6:
            return False
        
        # Each 6-line stanza check
        for i in range(0, len(scheme_letters), 6):
            stanza = scheme_letters[i:i+6]
            if len(stanza) == 6:
                # Typically: AAAAAB pattern
                if not (stanza[0] == stanza[1] == stanza[2] == stanza[3] == stanza[4]):
                    return False
        
        return True
    
    def _is_free_verse(self, rhyme_scheme: str, syllable_counts: List[int]) -> bool:
        """Check if the poem is free verse"""
        if not syllable_counts:
            return False
        
        # High variance in syllable counts suggests free verse
        if len(syllable_counts) >= 3:
            avg = sum(syllable_counts) / len(syllable_counts)
            variance = sum((s - avg) ** 2 for s in syllable_counts) / len(syllable_counts)
            std_dev = variance ** 0.5
            
            # High coefficient of variation suggests free verse
            cv = std_dev / avg if avg > 0 else 0
            if cv > 0.3:  # More than 30% variation
                return True
        
        # No consistent rhyme scheme
        scheme_letters = rhyme_scheme.replace(' ', '')
        unique_letters = set(scheme_letters)
        
        # If almost all lines have different rhymes, likely free verse
        if len(unique_letters) > len(scheme_letters) * 0.7:
            return True
        
        return False


# =============================================================================
# MODERN VERSE ANALYZER
# =============================================================================

class ModernVerseAnalyzer:
    """Analyzer for modern/free verse poetry"""

    def __init__(self):
        self.punctuation = set('.,!?;:—–-()[]{}"\'«»')
        self.sentence_enders = set('.!?;')

    def analyze(self, poem_content: str, syllable_counts: List[int] = None) -> ModernVerseMetrics:
        """Comprehensive analysis of free verse"""
        lines = [line.rstrip() for line in poem_content.split('\n') if line.strip()]

        if not lines:
            return ModernVerseMetrics()

        # Initialize metrics
        metrics = ModernVerseMetrics()

        # Enjambement analysis
        metrics.enjambement_count = self._count_enjambements(lines)
        metrics.enjambement_ratio = metrics.enjambement_count / max(len(lines) - 1, 1)

        # Line length variation
        if syllable_counts:
            metrics.line_length_variation = self._calculate_line_variation(syllable_counts)
        else:
            # Fallback: characters per line
            char_counts = [len(line) for line in lines]
            if char_counts:
                mean_val = statistics.mean(char_counts)
                if mean_val != 0:
                    stdev = statistics.stdev(char_counts) if len(char_counts) > 1 else 0
                    metrics.line_length_variation = stdev / mean_val

        return metrics

    def _count_enjambements(self, lines: List[str]) -> int:
        """Count enjambements (line breaks)"""
        count = 0
        for i in range(len(lines) - 1):
            current_line = lines[i].strip()
            next_line = lines[i + 1].strip()

            if not current_line or not next_line:
                continue

            # Enjambement if line doesn't end with sentence ending punctuation
            # AND next line doesn't start with uppercase (not a new sentence)
            if (current_line[-1] not in self.sentence_enders and
                    not next_line[0].isupper()):
                count += 1

        return count

    def _calculate_line_variation(self, syllable_counts: List[int]) -> float:
        """Calculate coefficient of variation of line lengths"""
        # Handle cases with insufficient data
        if len(syllable_counts) < 2:
            # If all lines have the same count, variation is 0. 
            # If only one line, we can't determine variation, so also return 0.
            return 0.0 

        mean_val = statistics.mean(syllable_counts)
        if mean_val == 0:
            return 0.0

        try:
            stdev = statistics.stdev(syllable_counts)
        except statistics.StatisticsError:
            # This should theoretically not happen due to the len check, 
            # but catch it just in case.
            stdev = 0.0

        return stdev / mean_val if mean_val != 0 else 0.0


# =============================================================================
# ENHANCED RADĪF DETECTOR
# =============================================================================

class EnhancedRadifDetector:
    """
    Enhanced Radīf (refrain) detector with metric correction.
    """
    
    def __init__(self):
        self.min_radif_frequency = 0.3
        self.phonetics = PersianTajikPhonetics()
        self.logger = logging.getLogger(f"{__name__}.EnhancedRadifDetector")
    
    # Printed ghazals end hemistichs with punctuation ("худро," / "худро.");
    # compare on the bare text and at a word boundary.
    _TRAIL = " ,;:!?.…—–-»«“”" + chr(34) + chr(39)

    def _bare(self, line: str) -> str:
        return line.strip().rstrip(self._TRAIL)

    def _ends(self, line: str, radif: str) -> bool:
        bare = self._bare(line)
        return bool(radif) and (bare == radif or bare.endswith(' ' + radif))

    def detect_radif_pattern(self, poem_content: str) -> RadifAnalysis:
        """Detect Radīf pattern and prepare corrected lines for meter analysis."""
        lines = [line.strip() for line in poem_content.split('\n') if line.strip()]
        
        if len(lines) < 2:
            return self._empty_radif_analysis(lines)
        
        # 1. Find common endings (Radīf candidates)
        radif_candidates = self._find_common_endings(lines)
        
        # 2. Select best Radīf
        best_radif = self._select_best_radif(radif_candidates, lines)

        # Safety net: discard "radifs" that occur on fewer than 2 lines.
        if best_radif:
            occurrence = sum(1 for line in lines if self._ends(line, best_radif))
            if occurrence < 2:
                best_radif = ""

        # 3. Remove Radīf and prepare cleaned lines for meter analysis
        if best_radif:
            cleaned_lines = self._remove_radif(lines, best_radif)
            radif_frequency = self._calculate_radif_frequency(lines, best_radif)
            
            # Find which lines have the radif
            lines_with_radif_indices = [
                i for i, line in enumerate(lines) 
                if self._ends(line, best_radif)
            ]
            
            lines_without_radif_indices = [
                i for i, line in enumerate(lines) 
                if not self._ends(line, best_radif)
            ]
            
            self.logger.info(f"Detected Radīf: '{best_radif}' in {radif_frequency:.0%} of lines")
        
            return RadifAnalysis(
                radif_present=True,
                radif_text=best_radif,
                radif_words=best_radif.split(),
                radif_frequency=radif_frequency,
                qafiya_pattern="",
                lines_with_radif=lines_with_radif_indices,
                lines_without_radif=lines_without_radif_indices,
                cleaned_lines=cleaned_lines
            )
        
        # No radif found - return empty radif analysis
        return self._empty_radif_analysis(lines)

    def _empty_radif_analysis(self, lines: List[str]) -> RadifAnalysis:
        """Return empty Radīf analysis with original lines as cleaned lines."""
        return RadifAnalysis(
            radif_present=False,
            radif_text="",
            radif_words=[],
            radif_frequency=0.0,
            qafiya_pattern="",
            lines_with_radif=[],
            lines_without_radif=list(range(len(lines))),
            cleaned_lines=lines  # Use original lines when no radif
        )
    
    def _find_common_endings(self, lines: List[str]) -> Dict[str, int]:
        """Find frequent endings in the last 1-3 words."""
        endings = Counter()
        
        for line in lines:
            words = re.findall(r'[\wӣӯ]+', line)
            if not words:
                continue
            
            for length in range(1, min(4, len(words) + 1)):
                ending = " ".join(words[-length:])
                endings[ending] += 1
        
        # A radif is by definition a repetition across verses: require at
        # least 2 occurrences regardless of poem length (fixes false
        # positives on free verse, where a single line ending was reported
        # as a radif).
        min_count = max(2, int(len(lines) * self.min_radif_frequency))
        significant = {e: c for e, c in endings.items() if c >= min_count}
        
        return significant
    
    def _select_best_radif(self, candidates: Dict[str, int], lines: List[str]) -> str:
        """Select the best Radīf from candidates."""
        if not candidates:
            return ""
        
        best_radif = ""
        best_score = 0
        
        for radif, count in candidates.items():
            word_count = len(radif.split())
            score = count / len(lines) * (1.5 / word_count)
            
            line_end_count = sum(1 for line in lines if self._ends(line, radif))
            line_end_bonus = line_end_count / len(lines)
            score += line_end_bonus
            
            if score > best_score:
                best_score = score
                best_radif = radif
        
        if best_score < 0.4:
            return ""
        
        return best_radif
    
    def _remove_radif(self, lines: List[str], radif: str) -> List[str]:
        """Remove Radīf from lines for correct meter analysis."""
        cleaned_lines = []
        
        for line in lines:
            line = line.strip()
            if self._ends(line, radif):
                bare = self._bare(line)
                cleaned = bare[:-len(radif)].rstrip(' ,;:!?.—–-')
                cleaned_lines.append(cleaned.strip())
            else:
                cleaned_lines.append(line)
        
        return cleaned_lines
    
    def _calculate_radif_frequency(self, lines: List[str], radif: str) -> float:
        """Calculate frequency of Radīf appearance."""
        if not lines or not radif:
            return 0.0
        count = sum(1 for line in lines if self._ends(line, radif))
        return count / len(lines)


# =============================================================================
# STRUCTURAL ANALYZER
# =============================================================================

class StructuralAnalyzer:
    """Enhanced structural analyzer with Radīf detection"""

    def __init__(self, config: Optional[AnalysisConfig] = None):
        self.config = config or AnalysisConfig()
        self.aruz_analyzer = AruzMeterAnalyzer(self.config)
        self.rhyme_analyzer = RhymeRadifAnalyzer()
        self.phonetics = PersianTajikPhonetics()
        self.radif_detector = EnhancedRadifDetector()  # Radīf detection
        self.stanza_detector = StanzaFormDetector()

    def analyze(self, poem_content: str) -> StructuralAnalysis:
        """Comprehensive structural analysis with proper preprocessing"""
        poem_content = angleichen(poem_content)
    
        # PREPROCESSING STEP - Remove titles/dedications
        preprocessor = PoemPreprocessor()
        processed_data = preprocessor.extract_poem_body(poem_content)
        
        # Use cleaned content for analysis (titles removed)
        clean_content = processed_data['body']
        clean_lines = processed_data['body_lines']
        
        if not clean_lines:
            raise ValueError("No valid lines found in poem after preprocessing")

        # Detect Radīf pattern first for accurate meter analysis
        radif_analysis = self.radif_detector.detect_radif_pattern(clean_content)
        has_radif = radif_analysis.radif_present
        radif_text = radif_analysis.radif_text

        # Use cleaned lines (Radif removed) for meter analysis to avoid interference
        analysis_lines = radif_analysis.cleaned_lines

        if has_radif:
            logger.info(f"Radīf detected: '{radif_text}' - using cleaned lines for meter analysis")

        line_analyses = []
        symbolzeilen = []
        syllable_counts = []
        syllable_patterns = []
        rhyme_analyses = []

        # Analyze with original lines for rhyme, cleaned lines for meter
        for i, original_line in enumerate(clean_lines):
            # The radif is part of the metre and is scanned with the line (removing it shortens
            # every hemistich and pushes the scansion towards wrong metres). Old behaviour:
            # TPA_METER_OHNE_RADIF=1.
            if os.environ.get("TPA_METER_OHNE_RADIF") == "1":
                meter_line = analysis_lines[i] if i < len(analysis_lines) else original_line
            else:
                meter_line = original_line
            
            # Analyze meter with cleaned line
            aruz_analysis_for_line = self.aruz_analyzer.analyze_meter(meter_line)
            symbolzeilen.append(list(self.aruz_analyzer._letzte_symbole))
            
            # Extract syllables and count from the AruzAnalysis result
            syllables = aruz_analysis_for_line.line_scansion
            syllable_count_for_line = len(syllables)
            
            syllable_patterns.append(syllables)
            syllable_counts.append(syllable_count_for_line)

            # Use original line for rhyme analysis
            rhyme = self.rhyme_analyzer.analyze_rhyme(original_line)
            # Update radif field if global Radīf detected
            if has_radif and not rhyme.radif:
                rhyme = RhymeAnalysis(
                    qafiya=rhyme.qafiya,
                    radif=radif_text,
                    rawi=rhyme.rawi,
                    phonetic_rhyme=rhyme.phonetic_rhyme,
                    rhyme_type=rhyme.rhyme_type,
                    rhyme_position=rhyme.rhyme_position,
                    confidence=rhyme.confidence
                )
            rhyme_analyses.append(rhyme)

            line_analyses.append({
                'syllables': syllables,
                'rhyme': rhyme,
                'aruz': aruz_analysis_for_line,
                'has_radif': has_radif,
                'radif_text': radif_text if has_radif else ''
            })

        # Use correct line count from preprocessing
        actual_line_count = len(clean_lines)
        rhyme_pattern = self._generate_rhyme_pattern(rhyme_analyses, radif_text if has_radif else '')
        
        # Detect stanza structure
        stanza_structure, _ = self.stanza_detector.detect_form(
            clean_lines, rhyme_pattern, radif_analysis, syllable_counts
        )
        
        avg_syllables = sum(syllable_counts) / len(syllable_counts) if syllable_counts else 0
        syllable_std_dev = statistics.stdev(syllable_counts) if len(syllable_counts) > 1 else 0

        meters = [la['aruz'] for la in line_analyses]
        from wazan.versgliederung import aktiv as _versgliederung_aktiv
        if os.environ.get("TPA_OHNE_ZEILENVERBUND") != "1" and not _versgliederung_aktiv():
            # Printed verse is often broken typographically ("staircase"): a line that starts
            # with a lowercase letter continues the previous one. Scan the joined hemistichs
            # for the poem's metre.
            joined = []
            for l in clean_lines:
                first = next((c for c in l if c.isalpha()), "")
                if joined and first and first.islower():
                    joined[-1] = joined[-1].rstrip() + " " + l.strip()
                else:
                    joined.append(l.strip())
            if len(joined) < len(clean_lines):
                meters = [self.aruz_analyzer.analyze_meter(l) for l in joined]
        overall_aruz = self._determine_overall_meter(meters)
        if overall_aruz.identified_meter == "unknown" and _versgliederung_aktiv() \
                and os.environ.get("TPA_OHNE_FUSSMASS") != "1":
            # Verses that repeat one foot a fixed number of times outside the classical patterns (e.g. hazaj with
            # five feet) are bound: the measure is the foot and its count (decided 2026-12-28, P20123).
            fussmass = self._fussmass(clean_lines)
            if fussmass:
                overall_aruz = fussmass
        if overall_aruz.identified_meter == "unknown" and os.environ.get("TPA_OHNE_PAARE") != "1" \
                and not _versgliederung_aktiv() \
                and len(clean_lines) >= 6 and syllable_counts \
                and statistics.median(syllable_counts) <= 8:
            # Short-line strophes: two printed lines often form one hemistich. Scan pairs.
            paare = [clean_lines[i].strip() + " " + clean_lines[i + 1].strip()
                     for i in range(0, len(clean_lines) - 1, 2)]
            versuch = self._determine_overall_meter([self.aruz_analyzer.analyze_meter(l) for l in paare])
            if versuch.identified_meter != "unknown":
                overall_aruz = versuch
            else:
                self._meter_anteil = 1.0

        from wazan.persian_meters import fussbasis
        foot_base, foot_share = fussbasis(symbolzeilen)
        return StructuralAnalysis(
            lines=actual_line_count,  # CORRECTED LINE COUNT
            syllables_per_line=syllable_counts,
            syllable_patterns=syllable_patterns,
            aruz_analysis=overall_aruz,
            rhyme_scheme=rhyme_analyses,
            rhyme_pattern=rhyme_pattern,
            radif_analysis=radif_analysis,
            stanza_structure=stanza_structure,
            avg_syllables=round(avg_syllables, 2),
            syllable_std_dev=syllable_std_dev,
            meter_confidence=overall_aruz.confidence,
            foot_base=foot_base,
            foot_share=foot_share
        )


    def _generate_rhyme_pattern(self, rhyme_analyses: List[RhymeAnalysis], global_radif: str = '') -> str:
        """Generate rhyme scheme pattern with Radīf awareness"""
        if not rhyme_analyses:
            return ""

        pattern = []
        rhyme_groups = {}
        next_label = 'A'

        for rhyme in rhyme_analyses:
            # For poems with global Radīf, focus on Qāfiyeh similarity
            if global_radif:
                rhyme_key = (rhyme.qafiya, global_radif, rhyme.phonetic_rhyme)
            else:
                rhyme_key = (rhyme.qafiya, rhyme.radif, rhyme.phonetic_rhyme)
            matched = False

            for prev_key, label in rhyme_groups.items():
                prev_rhyme = RhymeAnalysis(
                    qafiya=prev_key[0],
                    radif=prev_key[1],
                    rawi="", # Not needed for comparison
                    phonetic_rhyme=prev_key[2],
                    rhyme_type="",
                    rhyme_position="end",
                    confidence=0.0
                )
                similarity = self._calculate_rhyme_similarity(rhyme, prev_rhyme)
                # Higher threshold for Radīf poems (they often rhyme consistently)
                threshold = 0.6 if global_radif else 0.7
                if similarity > threshold:
                    pattern.append(label)
                    matched = True
                    break

            if not matched:
                pattern.append(next_label)
                rhyme_groups[rhyme_key] = next_label
                next_label = chr(ord(next_label) + 1)

        return ''.join(pattern)

    def _calculate_rhyme_similarity(self, rhyme1: RhymeAnalysis, rhyme2: RhymeAnalysis) -> float:
        """Calculate phonetic similarity between two rhymes"""
        if not rhyme1.phonetic_rhyme or not rhyme2.phonetic_rhyme:
            return 0.0

        phone1, phone2 = rhyme1.phonetic_rhyme, rhyme2.phonetic_rhyme
        matches = sum(1 for a, b in zip(phone1, phone2) if a == b)
        max_len = max(len(phone1), len(phone2))

        if max_len == 0:
            return 1.0

        radif_bonus = 0.2 if rhyme1.radif == rhyme2.radif and rhyme1.radif else 0.0
        return min(1.0, (matches / max_len) + radif_bonus)


    def _fussmass(self, lines: List[str]) -> Optional["AruzAnalysis"]:
        """A metre of one repeated foot: >= 4 verses, >= 75 % of them repetitions of the same foot, and >= 75 % of
        those with the same number of feet. Returns the overall analysis or None."""
        from collections import Counter
        from wazan.persian_meters import fuss_der_zeile
        from wazan.versgliederung import FUSS_FAMILIE
        fuesse = []
        for l in lines:
            if not l.strip():
                continue
            self.aruz_analyzer.analyze_meter(l)
            sym = list(getattr(self.aruz_analyzer, "_letzte_symbole", None) or [])
            fuesse.append(fuss_der_zeile(sym) if sym else None)
        if len(fuesse) < 4:
            return None
        treffer = [f for f in fuesse if f]
        if not treffer:
            return None
        name, n = Counter(f[0] for f in treffer).most_common(1)[0]
        if n / len(fuesse) < 0.75:
            return None
        zahl, m = Counter(f[2] for f in treffer if f[0] == name).most_common(1)[0]
        if m / n < 0.75 or zahl < 2:
            return None
        genau = sum(f[1] for f in treffer if f[0] == name and f[2] == zahl) / m
        self._meter_anteil = m / len(fuesse)
        k = int(zahl) if zahl == int(zahl) else zahl
        # A count with a half foot is a sliding fit of the foot, not a measure: compound metres outside the list
        # (e.g. mafʿūlu fāʿilātu faʿūlun) fit 2.5×mustafʿilun. The verses are bound, the name is not certain.
        familie = FUSS_FAMILIE.get(name, name) if k == int(k) else "Maß unsicher"
        return AruzAnalysis(identified_meter=f"{familie} {k}×{name}", meter_arabic="",
                            pattern_match=" ".join([name] * int(zahl)), full_pattern="",
                            confidence=MeterConfidence.HIGH if genau >= 0.9 else MeterConfidence.MEDIUM,
                            pattern_accuracy=round(genau, 3), variations_detected=[], line_scansion=[])

    def _determine_overall_meter(self, meters: List[AruzAnalysis]) -> AruzAnalysis:
        """Determine overall meter"""
        self._meter_anteil = 1.0
        if not meters:
            return AruzAnalysis(
                identified_meter="unknown",
                meter_arabic="غير معروف",
                pattern_match="",
                full_pattern="",
                confidence=MeterConfidence.NONE,
                pattern_accuracy=0.0,
                variations_detected=[],
                line_scansion=[],
                caesura_positions=[],
                feet_breakdown=[],
                alternative_meters=[]
            )

        if os.environ.get("TPA_ALTE_GESAMTWERTUNG") != "1":
            # A poem has a metre only if at least 40 % of its lines carry the same metre with
            # >= 85 % pattern accuracy; single chance matches in free verse do not count.
            if os.environ.get("TPA_OHNE_GRUNDMASS") != "1":
                from wazan.persian_meters import grundmass
                zaehl, gewicht = Counter(), Counter()
                for m in meters:
                    namen = {m.identified_meter: m.pattern_accuracy} if m.identified_meter != "unknown" \
                        and m.pattern_accuracy >= 0.85 else {}
                    for a in (m.alternative_meters or []):
                        if isinstance(a, (list, tuple)) and len(a) == 2 and isinstance(a[1], float) \
                                and a[1] >= 0.85:
                            namen[a[0]] = max(namen.get(a[0], 0.0), a[1])
                    beste = {}
                    for x, acc in namen.items():
                        b = grundmass(x)
                        beste[b] = max(beste.get(b, 0.0), acc)
                    # TPA_ZAEHL_ANTEILIG=1: a line that several basic measures accept counts for each
                    # by a share (1/n), so chance matches of prose in many measures add up less
                    teil = 1 / len(beste) if beste and os.environ.get("TPA_ZAEHL_ANTEILIG") == "1" else 1
                    for b, acc in beste.items():
                        zaehl[b] += teil
                        gewicht[b] += acc - 0.8      # sichere Zeilen zaehlen mehr als knappe
                schwelle = max(2, 0.4 * len(meters))
                moeglich = [b for b, _ in gewicht.most_common(1) if zaehl[b] >= schwelle]
                if moeglich and os.environ.get("TPA_ZEILENLAENGE") != "0":
                    # The 40 % holds in syllables too: the lines that carry the measure must make up 40 % of
                    # the poem's syllables, so that short chance matches between long or uneven lines do not
                    # bind a poem (DT15). Even-length poems are unaffected. TPA_ZEILENLAENGE=0 switches it off.
                    def _hat(m, b):
                        if m.identified_meter != "unknown" and m.pattern_accuracy >= 0.85 and grundmass(m.identified_meter) == b:
                            return True
                        return any(isinstance(a, (list, tuple)) and len(a) == 2 and isinstance(a[1], float)
                                   and a[1] >= 0.85 and grundmass(a[0]) == b for a in (m.alternative_meters or []))
                    alle = sum(len(m.line_scansion or []) for m in meters) or 1
                    mit = sum(len(m.line_scansion or []) for m in meters if _hat(m, moeglich[0]))
                    if mit / alle < 0.4:
                        moeglich = []
                if moeglich:
                    basis = moeglich[0]
                    # das Rubai-Schema ist dehnbar; passt das feste Dubaiti-Mass (hazaj musaddas)
                    # auf ebenso viele Zeilen, gilt dieses
                    silben = sorted(len(m.line_scansion or []) for m in meters)
                    median = silben[len(silben) // 2] if silben else 0
                    if basis == "rubāʿī" and (zaehl.get("hazaj musaddas", 0) >= zaehl[basis] or median <= 10):
                        # Rubai-Halbverse haben fast immer 12-13 Silben, Dubaiti-Zeilen 10-11
                        rest = [b for b, _ in gewicht.most_common() if b != "rubāʿī"
                                and zaehl[b] >= max(2, 0.4 * len(meters))]
                        basis = "hazaj musaddas" if zaehl.get("hazaj musaddas", 0) >= max(2, 0.4 * len(meters)) \
                            else (rest[0] if rest else basis)
                        if basis == "rubāʿī" and median <= 10 and len(meters) > 4 and os.environ.get("TPA_RUBAI_ALT") != "1":
                            # Zeilen um 10 Silben sind keine Rubai-Halbverse. Ohne anderes Mass mit genug
                            # Zeilen gilt das verwandte Masnawi-Mass mafʿūlu mafāʿilun faʿūlun (hazaj
                            # musaddas akhrab), wenn es mit den Rubai-Zeilen zusammen die Schwelle erreicht;
                            # sonst hat das Gedicht kein Mass (freie Kurzzeilen, z. B. Gulnoz „Пиразанӣ“).
                            # Vierzeiler bleiben unberuehrt (Rubai/Dubaiti, Silbenzahl dort unsicher).
                            ha = zaehl.get("hazaj musaddas akhrab", 0)
                            if ha >= 2 and ha + zaehl[basis] >= max(2, 0.4 * len(meters)) and gewicht.get("hazaj musaddas akhrab", 0) > 0:
                                basis = "hazaj musaddas akhrab"
                            else:
                                return self._determine_overall_meter([])
                    grenze = float(os.environ.get("TPA_GEDICHTPASSUNG", "-0.95"))
                    if grenze > -9 and len(meters) >= int(os.environ.get("TPA_GEDICHTPASSUNG_AB", "5")):
                        # The lines together must fit the measure better than chance matches do: mean learned
                        # log-probability per syllable (lernabgleich.passung_gedicht). Otherwise no metre is
                        # named. Not for up to four lines: without a metre they would count as free verse, and
                        # 43 quatrains of the corpus, most of them rubāʿīs and dubaytīs with a misprint or an
                        # irregular line, would turn free. TPA_GEDICHTPASSUNG=-9 switches it off.
                        from wazan.lernabgleich import passung_gedicht
                        wert = passung_gedicht([m.raster or m.full_pattern for m in meters], basis)
                        if wert is not None and wert < grenze:
                            return self._determine_overall_meter([])
                    k = zaehl[basis]
                    self._meter_anteil = k / len(meters)
                    treffer = [m for m in meters if m.identified_meter != "unknown"
                               and grundmass(m.identified_meter) == basis]
                    if treffer:
                        top = Counter(m.identified_meter for m in treffer).most_common(1)[0][0]
                        return max((m for m in treffer if m.identified_meter == top),
                                   key=lambda m: m.pattern_accuracy)
                    kand = Counter(a[0] for m in meters for a in (m.alternative_meters or [])
                                   if isinstance(a, (list, tuple)) and len(a) == 2
                                   and grundmass(a[0]) == basis).most_common(1)[0][0]
                    beste = max(meters, key=lambda m: m.pattern_accuracy)
                    from dataclasses import replace
                    return replace(beste, identified_meter=kand)
                return self._determine_overall_meter([])
            sicher = Counter(m.identified_meter for m in meters
                             if m.identified_meter != "unknown" and m.pattern_accuracy >= 0.85)
            if not sicher or sicher.most_common(1)[0][1] < max(2, 0.4 * len(meters)):
                return self._determine_overall_meter([])
            top = sicher.most_common(1)[0][0]
            self._meter_anteil = sicher[top] / len(meters)
            return max((m for m in meters if m.identified_meter == top), key=lambda m: m.pattern_accuracy)
        meter_counts = Counter(m.identified_meter for m in meters)
        most_common = meter_counts.most_common(1)[0][0]

        return max(
            (m for m in meters if m.identified_meter == most_common),
            key=lambda m: m.pattern_accuracy
        )


# =============================================================================
# CONTENT ANALYZER (Lexicon, Neologisms, Themes)
# =============================================================================

class ContentAnalyzer:
    """Enhanced content analyzer with lexicon support and neologism detection"""

    def __init__(self, config: Optional[AnalysisConfig] = None):
        self.config = config or AnalysisConfig()
        self.lexicon = self._load_lexicon()
        
        # Define archaic words (classical Persian/Tajik)
        self.archaisms = {
            'зи', 'ки', 'чу', 'зеро', 'балки', 'андар', 'бар', 'аз-ан-ки',
            'ҳамана', 'бадин', 'бад-он', 'з-он', 'к-он', 'чунон', 'чунин',
            'инак', 'онак', 'биҳишт', 'дӯзах', 'фалак', 'қазо', 'қадар'
        }
        
        # Modern/neologistic patterns
        self.modern_patterns = [
            r'\w+изм$',  # -ism words
            r'\w+ция$',  # -tion words (Russian influence)
            r'\w+логӣ$',  # -logy words
        ]
        
        # Persian/Arabic loanword patterns
        self.arabic_patterns = [
            r'^ал-',  # Arabic definite article
            r'ият$',  # -iyyat suffix
            r'ӣ$',   # Persian/Arabic -ī suffix
        ]
        
        logger.info(f"ContentAnalyzer initialized with {len(self.lexicon)} lexicon entries")

    def _load_lexicon(self) -> Set[str]:
        """Load lexicon from configured file path"""
        try:
            lexicon_path = Path(self.config.lexicon_path)
            if not lexicon_path.is_absolute() and not lexicon_path.exists():
                from wazan import WURZEL
                lexicon_path = WURZEL / lexicon_path      # started from another folder
            if lexicon_path.exists():
                with open(lexicon_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    # Handle both list and dict formats
                    if isinstance(data, list):
                        return set(word.lower() for word in data)
                    elif isinstance(data, dict):
                        return set(word.lower() for word in data.keys())
                    else:
                        logger.warning(f"Unexpected lexicon format in {lexicon_path}. Expected list or dict.")
                        return set()
            else:
                logger.warning(f"Lexicon file not found at: {lexicon_path}")
        except json.JSONDecodeError as e:
            logger.error(f"Error decoding JSON from lexicon file {self.config.lexicon_path}: {e}")
        except Exception as e:
            logger.error(f"Error loading lexicon from {self.config.lexicon_path}: {e}")
        return set() # Return empty set on any failure

    def _calculate_mtld(self, words: List[str], threshold: float = 0.72) -> float:
        """Calculate MTLD (Measure of Textual Lexical Diversity) - McCarthy & Jarvis 2010"""
        if len(words) < 10:
            return 0.0
        
        def mtld_forward(word_list):
            factors = 0.0
            start = 0
            for i in range(1, len(word_list) + 1):
                segment = word_list[start:i]
                ttr = len(set(segment)) / len(segment)
                if ttr <= threshold:
                    factors += 1
                    start = i
            if start < len(word_list):
                remaining = word_list[start:]
                ttr = len(set(remaining)) / len(remaining)
                factors += (1 - ttr) / (1 - threshold) if threshold < 1 else 0
            return factors
        
        forward = mtld_forward(words)
        backward = mtld_forward(words[::-1])
        if os.environ.get("TPA_ALTE_MTLD") == "1":
            avg_factors = (forward + backward) / 2
            return len(words) / avg_factors if avg_factors > 0 else float(len(words))
        # McCarthy & Jarvis 2010: MTLD forward and backward separately, then the mean of both values
        n = len(words)
        f = n / forward if forward > 0 else float(n)
        b = n / backward if backward > 0 else float(n)
        return (f + b) / 2

    def analyze(self, poem_content: str) -> ContentAnalysis:
        """Comprehensive content analysis"""
        # Extract words
        words = re.findall(r'[\wӣӯ]+', poem_content.lower())
        word_freq = Counter(words)
        
        # Find neologisms and archaisms
        neologisms = self._find_neologisms(words)
        archaisms = self._find_archaisms(words)
        
        # Calculate lexical diversity using MTLD (McCarthy & Jarvis 2010)
        total_words = len(words)
        unique_words = len(set(words))
        lexical_diversity = self._calculate_mtld(words)
        
        # Persian/Arabic ratio
        persian_arabic_ratio = self._calculate_persian_arabic_ratio(words)
        
        return ContentAnalysis(
            word_frequencies=word_freq.most_common(20),
            neologisms=neologisms[:self.config.max_neologisms],
            # in order of first occurrence: a set's order depends on PYTHONHASHSEED
            archaisms=[w for w in dict.fromkeys(words) if w in archaisms],
            lexical_diversity=round(lexical_diversity, 3),
            total_words=total_words,
            unique_words=unique_words,
            persian_arabic_ratio=persian_arabic_ratio
        )

    # Tajik nominal suffixes, longest first: plural+izofat combinations,
    # plural, possessive enclitics, object marker, izofat, indefinite -e.
    _STRIP_SUFFIXES = (
        'ҳоямон', 'ҳоятон', 'ҳояшон',
        'ҳоям', 'ҳоят', 'ҳояш', 'ҳои', 'ҳоро', 'ҳое', 'ҳо',
        'амон', 'атон', 'ашон',
        'ям', 'ят', 'яш', 'ам', 'ат', 'аш',
        'еро', 'ро', 'ии', 'и', 'е',
    )

    def _lexicon_forms(self, word: str) -> Set[str]:
        """Generate candidate base forms by iteratively stripping nominal
        suffixes (izofat, plural, possessives, object marker). Surface forms
        like 'ғамгини' (ғамгин + izofat) or 'гумкардаҳои' (гумкарда + plural
        + izofat) previously produced false-positive neologisms because only
        the inflected form was checked against the lexicon."""
        forms = {word}
        frontier = {word}
        for _ in range(3):  # at most 3 stacked suffixes
            next_frontier = set()
            for w in frontier:
                for suf in self._STRIP_SUFFIXES:
                    if w.endswith(suf) and len(w) - len(suf) >= 3:
                        stem = w[: -len(suf)]
                        if stem not in forms:
                            forms.add(stem)
                            next_frontier.add(stem)
            if not next_frontier:
                break
            frontier = next_frontier
        return forms

    def _find_neologisms(self, words: List[str]) -> List[str]:
        """Find neologisms (words whose base form is not in the lexicon)"""
        if not self.lexicon:
            logger.warning("No lexicon loaded - neologism detection disabled")
            return []
        
        neologisms = []
        for word in set(words):
            if word.isdigit() or len(word) <= 2:
                continue
            # Known if any candidate base form is in lexicon or archaisms
            forms = self._lexicon_forms(word)
            if any(f in self.lexicon or f in self.archaisms for f in forms):
                continue
            neologisms.append(word)
        
        return sorted(neologisms)

    def _find_archaisms(self, words: List[str]) -> Set[str]:
        """Find archaic words"""
        return set(word for word in words if word in self.archaisms)

    def _calculate_persian_arabic_ratio(self, words: List[str]) -> float:
        """Calculate ratio of Persian/Arabic loanwords"""
        arabic_count = 0
        
        for word in words:
            for pattern in self.arabic_patterns:
                if re.search(pattern, word):
                    arabic_count += 1
                    break
        
        return arabic_count / len(words) if words else 0.0


# =============================================================================
# LITERARY ASSESSOR
# =============================================================================


# =============================================================================
# ENHANCED TAJIK POEM ANALYZER
# =============================================================================

def _vg_aktiv() -> bool:
    from wazan.versgliederung import aktiv
    return aktiv()


class EnhancedTajikPoemAnalyzer:
    """
    Enhanced analyzer with free verse detection and modern metrics
    Works in parallel with classical TajikPoemAnalyzer
    """

    def __init__(self, config: Optional[AnalysisConfig] = None, enable_corpus: bool = True):
        self.config = config or AnalysisConfig()
        self.structural_analyzer = StructuralAnalyzer(self.config)
        self.content_analyzer = ContentAnalyzer(self.config)
        self.modern_analyzer = ModernVerseAnalyzer()
        self.enable_corpus = enable_corpus

        logger.info("EnhancedTajikPoemAnalyzer initialized with free verse detection")

    def analyze_poem(self, poem_content: str, verse=None, _gliedern=None) -> ComprehensiveAnalysis:
        """Perform enhanced analysis of a single poem with proper preprocessing.

        verse: the read verse structure of the poem (field ``verse``, see versgliederung.py), or None."""
        
        # Input validation
        if not isinstance(poem_content, str):
            raise TypeError("poem_content must be a string")
        
        if not poem_content or len(poem_content.strip()) < self.config.min_poem_length:
            raise ValueError(f"Poem content is too short. Minimum length is {self.config.min_poem_length} characters.")

        poem_content = angleichen(poem_content)  # ў for ӯ etc.; the stored text is not changed
        from wazan import versgliederung as VG
        if verse:
            poem_content = VG.nach_gruppen(poem_content, verse)
            # Layer A: the read verses are the units, so the pair rule does not join them again. A reading often
            # names only the few broken verses; where the pair rule on the read verses still finds a metre that
            # the read verses alone lose (or a bound poem would turn free), the reading must not make it worse.
            ra = self.analyze_poem(poem_content, None, _gliedern="gelesen")
            rb = self.analyze_poem(poem_content, None, _gliedern=False)
            ma = getattr(ra.structural.aruz_analysis, "identified_meter", "unknown")
            mb = getattr(rb.structural.aruz_analysis, "identified_meter", "unknown")
            frei_a = getattr(ra.structural, "is_free_verse", False)
            frei_b = getattr(rb.structural, "is_free_verse", False)
            if (ma == "unknown" and mb != "unknown") or (frei_a and not frei_b and mb != "unknown"):
                return rb
            return ra
        if not verse and _gliedern is None and VG.schalter():
            # Computed verse structure only as a second attempt (decided 2026-12-28): the printed lines first;
            # a found metre carried by >= 90 % of evenly long verses stays as it is. Otherwise the joined verses
            # are taken only if clearly better: metre found instead of none, or the same basic measure with a
            # share at least 15 points higher, and at least half as many verses. A found metre is never given up.
            r0 = self.analyze_poem(poem_content, None, _gliedern=False)
            s0 = r0.structural
            m0 = getattr(s0.aruz_analysis, "identified_meter", "unknown")
            if m0 != "unknown" and s0.meter_share >= 0.9 and s0.line_deviation <= 0.15:
                return r0
            r1 = self.analyze_poem(poem_content, None, _gliedern=True)
            s1 = r1.structural
            m1 = getattr(s1.aruz_analysis, "identified_meter", "unknown")
            if m1 == "unknown" or s1.lines < s0.lines / 2:
                return r0
            if getattr(s0, "is_free_verse", False) and s1.meter_share < 0.85:
                # A free-verse finding on the printed lines (often Nimāʾī: one foot, changing counts) outranks a
                # joining that only partly fits a measure: joined lines can even out changing foot counts.
                return r0
            if m0 == "unknown" or (m0.split()[0] == m1.split()[0] and s1.meter_share >= s0.meter_share + 0.15):
                return r1
            return r0
        VG._AKTIV = bool(verse) or bool(_gliedern)

        # PREPROCESSING STEP - Remove titles/dedications BEFORE analysis
        preprocessor = PoemPreprocessor()
        processed_data = preprocessor.extract_poem_body(poem_content)
        clean_content = processed_data['body']  # This excludes titles/dedications
        if not verse and _gliedern is True:
            clean_content = VG.errechnen(clean_content, self.structural_analyzer.aruz_analyzer)
        
        # Perform basic analysis on cleaned content
        fehler_vorher = self.structural_analyzer.aruz_analyzer.fehler
        structural = self.structural_analyzer.analyze(clean_content)
        content = self.content_analyzer.analyze(clean_content)

        # Analyze modern metrics
        modern_metrics = self.modern_analyzer.analyze(
            clean_content,  # Use cleaned content
            structural.syllables_per_line
        )

        # Free verse, by explicit rules (no weighted score). See ansichten/erklaerung.py (method page).
        # With a metre (>= 40 % of lines in one basic measure): Nimaʾi = lines of strongly
        # varying length (>= 20 % deviate > 30 % from the median vowel count, after re-joining
        # staircase lines) and the measure covers < 75 % of the lines.
        # Without a metre: free verse if >= 10 % of lines deviate, else detection failed.
        # A reading check (data/validierung) overrides both, see corpus_core.apply_reading_check.
        abw = self._laengen_abweichung(clean_content)
        kurz = self._kurzzeilen(clean_content)
        if structural.aruz_analysis.identified_meter not in ("unknown", "", None):
            anteil = getattr(self.structural_analyzer, "_meter_anteil", 1.0)
            # Nimaʾi also shows as interspersed short lines (< 60 % of the median length)
            is_free_verse = (abw >= 0.2 and anteil < 0.75) or \
                (kurz >= 0.15 and anteil < 0.9)
            if not is_free_verse and anteil < 0.7 and os.environ.get("TPA_OHNE_KURZGEDICHT") != "1":
                # 3-4 lines: too few for the two shares above. Uneven lines of which only two carry the
                # metre are short free verse (decided 2026-12-19). TPA_OHNE_KURZGEDICHT=1: off.
                is_free_verse = self._kurzgedicht_ungleich(clean_content)
        else:
            is_free_verse = abw >= 0.1
        if not is_free_verse and structural.aruz_analysis.identified_meter not in ("unknown", "", None) \
                and os.environ.get("TPA_OHNE_FUSSZAHL") != "1" and not self._einreimig(structural.rhyme_pattern) \
                and self._fusszahl_wechselt(clean_content):
            # Nimaʾi keeps one foot and frees the number of feet per line: most lines are repetitions
            # of the same foot, but in several different counts.
            is_free_verse = nimai = True
        else:
            nimai = False
        # The two exceptions below presuppose otherwise regular lines; they do not undo a finding
        # of changing foot counts (Nimaʾi).
        if is_free_verse and not nimai and os.environ.get("TPA_OHNE_KURZZEILENMUSTER") != "1" \
                and self._kurzzeilen_im_muster(clean_content):
            # Short lines at fixed intervals and of equal length (mustazād, stanza with a short
            # tail or refrain line) are a bound form, not free verse.
            is_free_verse = False
        if is_free_verse and not nimai and structural.aruz_analysis.identified_meter not in ("unknown", "", None) \
                and os.environ.get("TPA_OHNE_KEHRREIM") != "1" and self._kehrreim_strophen(clean_content):
            # A refrain line repeated after strophes of a fixed metre (Kehrreimstrophe) is a bound
            # form: without the refrain the lines are regular (convention, decided 2026-12-17).
            is_free_verse = False

        # Enhance structural analysis
        enhanced_structural = self._enhance_structural_analysis(
            structural,
            modern_metrics,
            is_free_verse
        )
        enhanced_structural.line_deviation = round(abw, 3)
        enhanced_structural.short_lines = round(kurz, 3)
        enhanced_structural.meter_share = (
            round(getattr(self.structural_analyzer, "_meter_anteil", 0.0), 3)
            if structural.aruz_analysis.identified_meter not in ("unknown", "", None) else 0.0)

        # Create enhanced analysis
        analysis = ComprehensiveAnalysis(
            structural=enhanced_structural,
            content=content,
            quality_metrics={},
            corpus_ready=self.enable_corpus,
            contribution_id=None
        )

        # Enhanced quality validation
        validation = self._enhance_quality_metrics(
            analysis,
            modern_metrics
        )
        analysis.quality_metrics = validation
        # a program error in the metre analysis reads like 'no metre': count it, so it cannot pass as free verse unseen
        analysis.quality_metrics["meter_errors"] = self.structural_analyzer.aruz_analyzer.fehler - fehler_vorher
        # end rhyme as a feature beside the classification, which it does not change (src/wazan/endreim.py)
        from wazan.endreim import endreim
        analysis.quality_metrics["end_rhyme"] = endreim(clean_content)

        return analysis


    @staticmethod
    def _vokalzahlen(text: str) -> list:
        """Vowel count of every line, lowercase continuation lines joined to the line before; empty
        lines left out."""
        vok = set("аеиоуӯӣяюёэ")
        joined = []
        for l in (x.strip() for x in text.split("\n")):
            if not l:
                continue
            f = next((c for c in l if c.isalpha()), "")
            if joined and f and f.islower() and not _vg_aktiv():
                joined[-1] += " " + l
            else:
                joined.append(l)
        n = [sum(c in vok for c in l.lower()) for l in joined]
        return [x for x in n if x]

    @staticmethod
    def _kurzzeilen(text: str) -> float:
        """Share of (re-joined) lines with fewer than 60 % of the median vowel count."""
        n = EnhancedTajikPoemAnalyzer._vokalzahlen(text)
        if len(n) < 5:
            return 0.0
        med = sorted(n)[len(n) // 2]
        return sum(x < 0.6 * med for x in n) / len(n)

    @staticmethod
    def _kurzgedicht_ungleich(text: str) -> bool:
        """3 or 4 lines (continuation lines joined) of which at least one deviates > 30 % from the median
        vowel count. Not if long and short lines alternate with equal lengths (a b a b, mustazād): that
        is a bound form, with the limits of _kurzzeilen_im_muster."""
        n = EnhancedTajikPoemAnalyzer._vokalzahlen(text)
        if len(n) not in (3, 4):
            return False
        med = statistics.median(n)
        if not any(abs(x - med) > 0.3 * med for x in n):
            return False
        if len(n) == 4:
            kurz, lang = sorted((n[0::2], n[1::2]), key=sum)
            if (max(kurz) < 0.65 * min(lang) and statistics.pstdev(kurz) <= 1.2 and statistics.pstdev(lang) <= 1.7
                    and statistics.mean(kurz) >= 4 and statistics.mean(lang) >= 10):
                return False
        return True

    @staticmethod
    def _einreimig(muster) -> bool:
        """One rhyme on >= 40 % of the lines (ghazal, qasida): a classical form, whose broken
        printed lines must not be read as Nimaʾi."""
        from collections import Counter
        buchstaben = [c for c in (muster or "") if c.isalpha() and c.isupper()]
        if len(buchstaben) < 4 or not (muster or "").isupper():
            return False
        return Counter(buchstaben).most_common(1)[0][1] / len(buchstaben) >= 0.4

    def _fusszahl_wechselt(self, text):
        """Nimaʾi by foot count: at least 8 verses (printed lines, a line starting in lower case joined
        to the one before), >= 70 % of them are repetitions of one foot (persian_meters.fuss_der_zeile),
        and among those >= 20 % differ by at least one foot from the most common count, in at least
        three different counts. Classical hemistichs keep one count; a mixed metre fits no single foot."""
        from collections import Counter
        from wazan.persian_meters import fuss_der_zeile
        verse = []
        for z in (z.strip() for z in text.split("\n")):
            if not z:
                continue
            if verse and z[:1].islower() and not _vg_aktiv():
                verse[-1] += " " + z
            else:
                verse.append(z)
        if len(verse) < 8:
            return False
        ar = self.structural_analyzer.aruz_analyzer
        fuesse = []
        for v in verse:
            ar.analyze_meter(v)
            sym = list(getattr(ar, "_letzte_symbole", None) or [])
            fuesse.append(fuss_der_zeile(sym) if sym else None)
        treffer = [f for f in fuesse if f]
        if not treffer:
            return False
        name, n = Counter(f[0] for f in treffer).most_common(1)[0]
        if n / len(verse) < 0.7:
            return False
        zahlen = [int(f[2]) for f in treffer if f[0] == name]
        haeufig = Counter(zahlen).most_common(1)[0][0]
        return sum(abs(k - haeufig) >= 1 for k in zahlen) / len(zahlen) >= 0.2 and len(set(zahlen)) >= 3

    @staticmethod
    def _kurzzeilen_im_muster(text: str) -> bool:
        """Short lines that recur at a fixed interval with an equal length, the other lines also equal.

        Counts vowels per printed line (no re-joining: the short line of a mustazād often starts
        lowercase). Short = fewer than 65 % of the upper-quartile length. Bound if there are at
        least 4 short lines, at most half of all lines, the most common gap between them (2-6
        lines) makes up >= 75 % of the gaps, and both groups vary little (standard deviation
        <= 1.2 vowels for the short lines, <= 1.7 for the others), the short lines carry at least
        a foot (mean >= 4 vowels) and the other lines have the length of a full verse (mean >= 10
        vowels). Free verse with short lines has them at
        irregular places or of unequal length; a regular pattern of short lines only (e.g.
        2 + 6 + 6 vowels) is left to the other rules."""
        vok = set("аеиоуӯӣяюёэ")
        n = [sum(c in vok for c in l.lower()) for l in text.split("\n") if l.strip()]
        n = [x for x in n if x]
        if len(n) < 6:
            return False
        ref = sorted(n)[(3 * len(n)) // 4]
        k = [i for i, x in enumerate(n) if x < 0.65 * ref]
        if len(k) < 4 or 2 * len(k) > len(n) + 1:
            return False
        kurz = [n[i] for i in k]
        rest = [x for i, x in enumerate(n) if i not in set(k)]
        abst = [b - a for a, b in zip(k, k[1:])]
        g = max(set(abst), key=abst.count)
        return (2 <= g <= 6 and abst.count(g) >= 0.75 * len(abst)
                and statistics.pstdev(kurz) <= 1.2 and statistics.pstdev(rest) <= 1.7
                and statistics.mean(kurz) >= 4 and statistics.mean(rest) >= 10)

    def _kehrreim_strophen(self, text: str) -> bool:
        """Refrain strophes: short lines (< 65 % of the upper-quartile length) that recur word for
        word (letters only compared, so punctuation and case do not count) at least 3 times in all,
        are at most a third of the lines, close the poem and do not open it. Bound if the remaining lines are regular by the same
        measures as the free-verse rule: deviation < 20 % and short lines < 15 %. A free poem with
        a repeated short line keeps irregular lines around it and stays free."""
        vok = set("аеиоуӯӣяюёэ")
        zeilen = [l.strip() for l in text.split("\n") if l.strip()]
        if len(zeilen) < 6:
            return False
        def schluessel(l):
            return "".join(c for c in l.lower() if c.isalpha())
        anzahl = Counter(schluessel(l) for l in zeilen)
        n = [sum(c in vok for c in l.lower()) for l in zeilen]
        ref = sorted(n)[(3 * len(n)) // 4]
        kehr = {i for i, l in enumerate(zeilen)
                if anzahl[schluessel(l)] >= 2 and 0 < n[i] < 0.65 * ref and schluessel(l)}
        if len(kehr) < 3 or 3 * len(kehr) > len(zeilen) or 0 in kehr or len(zeilen) - 1 not in kehr:
            return False  # a refrain closes the strophes: the poem ends with it and does not open with it
        rest = "\n".join(l for i, l in enumerate(zeilen) if i not in kehr)
        return self._laengen_abweichung(rest) < 0.2 and self._kurzzeilen(rest) < 0.15

    @staticmethod
    def _laengen_abweichung(text: str) -> float:
        """Share of (re-joined) lines whose vowel count deviates > 30 % from the median."""
        vok = set("аеиоуӯӣяюёэ")
        joined = []
        for l in (x.strip() for x in text.split("\n")):
            if not l:
                continue
            f = next((c for c in l if c.isalpha()), "")
            if joined and f and f.islower() and not _vg_aktiv():
                joined[-1] += " " + l
            else:
                joined.append(l)
        roh = [l.strip() for l in text.split("\n") if l.strip()]
        if len(joined) < 2 <= len(roh) and os.environ.get("TPA_OHNE_ROHZEILEN") != "1":
            joined = roh  # a short poem in lowercase continuation lines is not one line
        n = [sum(c in vok for c in l.lower()) for l in joined]
        n = [x for x in n if x]
        if len(n) < 5:
            # Too few lines for a median. 2-4 lines count as deviating (0.1): without a metre such a
            # short poem is free verse, with a metre it stays bound (0.1 < 0.2; exception for 3-4
            # uneven lines: _kurzgedicht_ungleich). One line: 0.0, so
            # without a metre 'detection_failed'. Documented in README (Method) and paper.md.
            return 0.0 if len(n) < 2 else 0.1
        med = sorted(n)[len(n) // 2]
        return sum(abs(x - med) > 0.3 * med for x in n) / len(n)

    def _enhance_structural_analysis(self, structural: StructuralAnalysis,
                                   modern_metrics: ModernVerseMetrics,
                                   is_free_verse: bool) -> EnhancedStructuralAnalysis:
        """Enhance structural analysis for free verse"""
        
        # Simplify rhyme pattern for free verse
        rhyme_pattern = structural.rhyme_pattern
        if is_free_verse and len(rhyme_pattern) > 20:
            unique_rhymes = len(set(rhyme_pattern))
            rhyme_pattern = f"free_rhyme_{unique_rhymes}unique"
        
        meter_confidence = structural.meter_confidence

        return EnhancedStructuralAnalysis(
            lines=structural.lines,
            syllables_per_line=structural.syllables_per_line,
            syllable_patterns=structural.syllable_patterns,
            aruz_analysis=structural.aruz_analysis,
            rhyme_scheme=structural.rhyme_scheme,
            rhyme_pattern=rhyme_pattern,
            radif_analysis=structural.radif_analysis,
            stanza_structure=structural.stanza_structure,
            avg_syllables=structural.avg_syllables,
            syllable_std_dev=structural.syllable_std_dev,
            meter_confidence=meter_confidence,
            foot_base=structural.foot_base,
            foot_share=structural.foot_share,
            modern_metrics=modern_metrics,
            is_free_verse=is_free_verse
        )

    def _enhance_quality_metrics(self, analysis: ComprehensiveAnalysis,
                               modern_metrics: ModernVerseMetrics) -> Dict[str, Any]:
        """Enjambement and line variation, kept for free verse only (features enjambment_score,
        line_variation_score)."""
        if not analysis.structural.is_free_verse:
            return {}
        return {"free_verse_analysis": {
            "enjambement_score": modern_metrics.enjambement_ratio,
            "line_variation_score": modern_metrics.line_length_variation,
        }}

