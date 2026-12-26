"""The check pipeline (scripts/pruefung/pipeline.py) and the provenance it relies on."""
import importlib.util
from pathlib import Path

from wazan.corpus_core import analyse_eintragen, extract_features, regelstand

W = Path(__file__).resolve().parent.parent


def _pipeline():
    spec = importlib.util.spec_from_file_location("pipeline", W / "scripts" / "pruefung" / "pipeline.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_regelstand_haengt_nicht_am_commit(monkeypatch):
    """Same code, data and switches give the same hash, whatever the commit or version."""
    from wazan import corpus_core
    a = regelstand()
    corpus_core._regelstand.cache_clear()
    monkeypatch.setattr(corpus_core, "software_commit", lambda: "0000000")
    monkeypatch.setattr(corpus_core, "__version__", "9.9.9")
    b = regelstand()
    corpus_core._regelstand.cache_clear()
    assert a["hash"] == b["hash"] and b["commit"] == "0000000"
    assert set(a["code"]) >= {"analyzer.py", "persian_meters.py", "lernabgleich.py"}


def test_versionsnummer_aendert_den_regelstand_nicht(tmp_path):
    """A new version number in corpus_core.py alone gives the same file hash; other changes do not."""
    from wazan.corpus_core import _kurz
    a, b, c = tmp_path / "a.py", tmp_path / "b.py", tmp_path / "c.py"
    a.write_text('x = 1\n__version__ = "2.5.0"\ny = 2\n')
    b.write_bytes(b'x = 1\r\n__version__ = "2.5.1"\r\ny = 2\r\n')
    c.write_text('x = 1\n__version__ = "2.5.0"\ny = 3\n')
    assert _kurz(a) == _kurz(b) != _kurz(c)


def test_regelstand_haengt_an_schaltern(monkeypatch):
    a = regelstand()["hash"]
    monkeypatch.setenv("TPA_LEXIKON", "1")
    assert regelstand()["hash"] != a


def test_analyse_eintragen_schreibt_herkunft():
    from wazan.analyzer import EnhancedTajikPoemAnalyzer
    p = {"text": "Ман ба кӯҳсор рафтам, дар он ҷо гулҳо буд,\nДилам аз шодӣ пур шуд, ки ёрам он ҷо буд."}
    analyse_eintragen(p, EnhancedTajikPoemAnalyzer(enable_corpus=False))
    assert p["analysed_rules"] == regelstand()["hash"]
    assert p["features"]["meter_errors"] == 0
    kurz = {"text": "ОҲ"}
    analyse_eintragen(kurz, EnhancedTajikPoemAnalyzer(enable_corpus=False))
    assert "error" in kurz["analysis"] and kurz["features"]["meter_status"] == "detection_failed"


def test_fehlerzaehlung_im_metrum(monkeypatch):
    """A program error in the metre analysis of a line is counted, not passed off as 'no metre'."""
    from wazan.analyzer import EnhancedTajikPoemAnalyzer, AruzMeterAnalyzer

    def kaputt(*a, **k):
        raise RuntimeError("test")
    an = EnhancedTajikPoemAnalyzer(enable_corpus=False)
    monkeypatch.setattr(AruzMeterAnalyzer, "_match_persian", kaputt)
    r = an.analyze_poem("Ман ба кӯҳсор рафтам, дар он ҷо гулҳо буд,\nДилам аз шодӣ пур шуд, ки ёрам он ҷо буд.")
    assert r.quality_metrics["meter_errors"] >= 2
    assert extract_features({"quality_metrics": r.quality_metrics})["meter_errors"] >= 2


def test_wilson():
    m = _pipeline()
    assert m.wilson(107, 107) == (96.5, 100.0)
    assert m.wilson(0, 0) is None
    lo, hi = m.wilson(1, 80)
    assert lo < 1.25 < hi


def test_versiegelt_liest_schluessel():
    m = _pipeline()
    ids = m.versiegelt()
    schluessel = list((W / "data" / "validierung").glob("testanteil_*/schluessel.json"))
    if schluessel:
        assert ids and all(i.startswith("P") for i in ids)


def test_incipit_ist_die_erste_zeile():
    from wazan.corpus_core import Corpus, incipit
    assert incipit("\n  Erste Zeile \nZweite Zeile") == "Erste Zeile" == Corpus._incipit("Erste Zeile\nZweite")
    assert incipit("") == "" and incipit("x" * 80) == "x" * 60


def test_software_commit_ist_der_letzte_mit_programm(tmp_path, monkeypatch):
    """The software is the last commit that changed a program file or the data the rules read: data commits
    on main and the local data commit of the app on top of a release are passed over."""
    import os
    import shutil
    import subprocess

    from wazan import corpus_core
    if shutil.which("git") is None:
        return
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
           "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1"}

    def sh(*args, **mehr):
        return subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True, text=True,
                              env={**env, **mehr}).stdout.strip()

    def commit(datei, inhalt, betreff, **mehr):
        (tmp_path / datei).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / datei).write_text(inhalt)
        sh("add", ".")
        sh("commit", "-qm", betreff, **mehr)
        return sh("rev-parse", "--short", "HEAD")

    sh("init", "-q", "-b", "main")
    (tmp_path / "src").mkdir()
    release = commit("src/a.py", "1", "Release")
    monkeypatch.setattr(corpus_core, "__file__", str(tmp_path / "src" / "corpus_core.py"))
    commit("data/import/liste.tsv", "1", "Daten auf main")
    commit("docs/daten.json", "{}", "wazan: data of main at 0123456789ab", GIT_AUTHOR_EMAIL="wazan@localhost")
    assert corpus_core._git_commit() == release
    code = commit("src/a.py", "2", "Programm")
    commit("tajik_corpus/exports/features_public.json", "{}", "Daten")
    assert corpus_core._git_commit() == code
    regeln = commit("data/vokallaengen.json", "{}", "Regeldaten")              # read by the rules: software
    assert corpus_core._git_commit() == regeln


def test_weicher_zeilenumbruch_trennt_verse():
    """Aus Word oder Pages kopierter Text bricht Zeilen mit U+2028: jede Zeile ist ein Vers."""
    from wazan.poem_splitter import EnhancedPoemSplitter, zeilenumbrueche
    text = "Қатораҳои осмонӣ\u2028Туро бурд, бо хонадони дирӯзҳоят.\u2028Хоки танҳо монд\r\nва боди сард."
    assert zeilenumbrueche(text).split("\n") == ["Қатораҳои осмонӣ", "Туро бурд, бо хонадони дирӯзҳоят.",
                                                  "Хоки танҳо монд", "ва боди сард."]
    gedichte = EnhancedPoemSplitter().split_text(text)
    assert gedichte and "\u2028" not in gedichte[0].get_full_text()
