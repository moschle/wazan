"""Unseen comparison set from printed editions (data/goldmenge_drucke): matching of the two scripts, files."""
import hashlib
import json
import sys
from pathlib import Path

W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W / "scripts" / "pruefung"))

import druckmenge_bauen as db

G = W / "data" / "goldmenge_drucke"


def test_same_line_same_skeleton_in_both_scripts():
    paare = [("Фориғ зи умеди раҳмату бими азоб", "فارغ ز امید رحمت و بیم عذاب"),
             ("Эй дил, ҳама рафтанду ту мондӣ дар роҳ,", "ای دل همه رفتند و تو ماندی در راه"),
             ("Ҳар ки об аз Замзами миллат нахӯрд,", "هر که آب از زمزم ملت نخورد")]
    for kyr, fa in paare:
        assert db.geruest_kyr(kyr) == db.geruest_fa(fa) != ""


def test_legacy_letters_and_doubled_consonants():
    assert db.geruest_kyr("муњаббат") == db.geruest_kyr("муҳаббат") == db.geruest_fa("محبت")
    assert db.geruest_kyr("ќалам") == db.geruest_fa("قلم")


def test_cleaning_removes_footnote_numbers_only():
    assert db.sauber("Ба х,ариме задаам пои сарири33 иззат,") == "Ба х,ариме задаам пои сарири иззат,"
    assert db.sauber("  Соли 1938  ") == "Соли 1938"


def test_neighbour_decides_between_poems():
    a, b = db.geruest_kyr("дил бар сари кӯи ту ниҳодам"), db.geruest_kyr("ҷон дар раҳи ишқи ту супурдам")
    idx = {a: [(0, 4), (1, 0)], b: [(1, 1)]}
    zu = db.zuordnen(["дил бар сари кӯи ту ниҳодам", "ҷон дар раҳи ишқи ту супурдам"], idx)
    assert [(g, v) for _, _, g, v in zu] == [(1, 0), (1, 1)]


def test_files_match_their_hashes_and_leave_out_doubtful_labels():
    q = json.loads((G / "quellen.json").read_text(encoding="utf-8"))
    for name, sha in q["sha256"].items():
        assert hashlib.sha256((G / name).read_bytes()).hexdigest() == sha, name
    zweifel = {z.split("\t")[0] for z in (G / "etikett_zweifel.tsv").read_text(encoding="utf-8").splitlines()[1:]}
    assert len(zweifel) == q["etikett_zweifel"]["gedichte"]
    zeilen = (G / "halbverse.tsv").read_text(encoding="utf-8").splitlines()
    assert len(zeilen) - 1 == q["halbverse"]
    lern = set(q["ausgeschlossen"]["dichter_im_lernstoff"]) | set(q["ausgeschlossen"]["geschuetzt"])
    for z in zeilen[1:]:
        t = z.split("\t")
        assert t[1] not in lern and t[2] not in zweifel
