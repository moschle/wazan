"""The update on start: published release only, never past it, never over a local file."""
import os
import shutil
import subprocess

import pytest

import wazan_app

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git missing")


def sh(ordner, *args):
    subprocess.run(["git", "-C", str(ordner), *args], check=True, capture_output=True,
                   env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@t", "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1"})


@pytest.fixture
def repos(tmp_path, monkeypatch):
    up = tmp_path / "up"
    up.mkdir()
    sh(up, "init", "-q", "-b", "main")
    (up / ".gitignore").write_text("daten/\n")
    (up / "a.txt").write_text("1")
    sh(up, "add", ".")
    sh(up, "commit", "-qm", "1")
    sh(up, "tag", "v1")
    sh(tmp_path, "clone", "-q", str(up), "lokal")
    lokal = tmp_path / "lokal"
    monkeypatch.setattr(wazan_app, "W", lokal)
    monkeypatch.delenv("WAZAN_KEIN_UPDATE", raising=False)
    # both sides without the system config: Git for Windows sets core.autocrlf=true there, which
    # sh() (no HOME, so no global config) would apply and wazan_app (global autocrlf=false) not
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    return up, lokal


def kopf(ordner):
    return subprocess.run(["git", "-C", str(ordner), "rev-parse", "HEAD"], capture_output=True,
                          text=True).stdout.strip()


def test_springt_auf_veroeffentlichtes_release(repos, monkeypatch):
    up, lokal = repos
    (up / "a.txt").write_text("2")
    sh(up, "commit", "-qam", "2")
    sh(up, "tag", "v2")
    v2 = kopf(up)
    (up / "a.txt").write_text("3")
    sh(up, "commit", "-qam", "3")
    sh(up, "tag", "v3-test")  # not published
    monkeypatch.setattr(wazan_app, "neuestes_release", lambda: "v2")
    wazan_app.aktualisieren()
    assert kopf(lokal) == v2


def test_ueberschreibt_keine_lokale_datei(repos, monkeypatch):
    up, lokal = repos
    (lokal / "daten").mkdir()
    (lokal / "daten" / "korpus.json").write_text("lokal")
    (up / "daten").mkdir()
    (up / "daten" / "korpus.json").write_text("fremd")
    sh(up, "add", "-f", "daten/korpus.json")
    sh(up, "commit", "-qm", "2")
    sh(up, "tag", "v2")
    vorher = kopf(lokal)
    monkeypatch.setattr(wazan_app, "neuestes_release", lambda: "v2")
    wazan_app.aktualisieren()
    assert (lokal / "daten" / "korpus.json").read_text() == "lokal"
    assert kopf(lokal) == vorher


def test_ohne_release_keine_aenderung(repos, monkeypatch):
    up, lokal = repos
    vorher = kopf(lokal)
    monkeypatch.setattr(wazan_app, "neuestes_release", lambda: "")
    wazan_app.aktualisieren()
    assert kopf(lokal) == vorher


def test_lokaler_tag_bleibt(repos, monkeypatch):
    up, lokal = repos
    (up / "a.txt").write_text("2")
    sh(up, "commit", "-qam", "2")
    sh(up, "tag", "v2")
    (lokal / "a.txt").write_text("geaendert")  # blocks the update
    eigen = kopf(lokal)
    sh(lokal, "tag", "v2")
    monkeypatch.setattr(wazan_app, "neuestes_release", lambda: "v2")
    wazan_app.aktualisieren()
    tag = subprocess.run(["git", "-C", str(lokal), "rev-parse", "v2^{commit}"], capture_output=True,
                         text=True).stdout.strip()
    assert tag == eigen and kopf(lokal) == eigen


def test_nur_pruefen_aendert_nichts(repos, monkeypatch):
    """Without confirmation the checkout stays where it is; the tag is only reported."""
    up, lokal = repos
    vorher = kopf(lokal)
    (up / "a.txt").write_text("2")
    sh(up, "commit", "-qam", "2")
    sh(up, "tag", "v2")
    monkeypatch.setattr(wazan_app, "neuestes_release", lambda: "v2")
    assert wazan_app.aktualisieren(nur_pruefen=True) == "v2"
    assert kopf(lokal) == vorher
    assert wazan_app.aktualisieren() == "v2"
    assert kopf(lokal) == kopf(up)


def test_nur_das_bestaetigte_release(repos, monkeypatch):
    """If a newer release appeared after the offer, the confirmed one is not replaced by it."""
    up, lokal = repos
    vorher = kopf(lokal)
    for n in ("2", "3"):
        (up / "a.txt").write_text(n)
        sh(up, "commit", "-qam", n)
        sh(up, "tag", f"v{n}")
    v3 = kopf(up)
    monkeypatch.setattr(wazan_app, "neuestes_release", lambda: "v3")
    assert wazan_app.aktualisieren(nur_tag="v2", nur_commit=v3) == ""  # valid commit, but not the confirmed tag
    assert kopf(lokal) == vorher


def test_verschobener_tag_wird_nicht_eingespielt(repos, monkeypatch):
    """The offer carries the commit: if the tag is moved afterwards, nothing is applied."""
    up, lokal = repos
    vorher = kopf(lokal)
    (up / "a.txt").write_text("2")
    sh(up, "commit", "-qam", "2")
    sh(up, "tag", "v2")
    monkeypatch.setattr(wazan_app, "neuestes_release", lambda: "v2")
    assert wazan_app.aktualisieren(nur_pruefen=True) == "v2"
    angeboten = wazan_app.ZIEL
    assert angeboten == kopf(up)
    (up / "a.txt").write_text("3")
    sh(up, "commit", "-qam", "3")
    sh(up, "tag", "-f", "v2")
    assert wazan_app.aktualisieren(nur_tag="v2", nur_commit=angeboten) == ""
    assert kopf(lokal) == vorher


def test_pruefen_laesst_origin_main(repos, monkeypatch):
    """Checking for an update moves neither origin/main nor FETCH_HEAD and leaves no refs behind."""
    up, lokal = repos

    def ref(name):
        return subprocess.run(["git", "-C", str(lokal), "rev-parse", "-q", "--verify", name],
                              capture_output=True, text=True).stdout.strip()
    vorher = ref("origin/main")
    (up / "a.txt").write_text("2")
    sh(up, "commit", "-qam", "2")
    sh(up, "tag", "v2")
    monkeypatch.setattr(wazan_app, "neuestes_release", lambda: "v2")
    assert wazan_app.aktualisieren(nur_pruefen=True) == "v2"
    assert ref("origin/main") == vorher
    assert not (lokal / ".git" / "FETCH_HEAD").exists()
    reste = subprocess.run(["git", "-C", str(lokal), "for-each-ref", "refs/wazan"], capture_output=True,
                           text=True).stdout.strip()
    assert reste == ""


def test_bestaetigung_braucht_commit(repos, monkeypatch):
    """A confirmed update without the offered commit is not applied."""
    up, lokal = repos
    vorher = kopf(lokal)
    (up / "a.txt").write_text("2")
    sh(up, "commit", "-qam", "2")
    sh(up, "tag", "v2")
    monkeypatch.setattr(wazan_app, "neuestes_release", lambda: "v2")
    assert wazan_app.aktualisieren(nur_tag="v2") == ""
    assert kopf(lokal) == vorher
    assert wazan_app.aktualisieren(nur_tag="v2", nur_commit=kopf(up)) == "v2"
    assert kopf(lokal) == kopf(up)


def test_daten_kommen_ohne_release(repos, monkeypatch):
    """Commits on main that change only data are applied by fast-forward."""
    up, lokal = repos
    (up / "data").mkdir()
    (up / "data" / "zahlen.json").write_text("1")
    (up / "README.md").write_text("Stand 1")
    sh(up, "add", ".")
    sh(up, "commit", "-qm", "Daten 1")
    (up / "data" / "zahlen.json").write_text("2")
    sh(up, "commit", "-qam", "Daten 2")
    assert wazan_app.daten_nachziehen() == 2
    assert kopf(lokal) == kopf(up) and (lokal / "data" / "zahlen.json").read_text() == "2"
    assert wazan_app.daten_nachziehen() == 0
    refs = subprocess.run(["git", "-C", str(lokal), "for-each-ref", "refs/wazan"], capture_output=True, text=True)
    assert refs.stdout == ""


def test_daten_kommen_auch_hinter_code(repos, monkeypatch):
    """Behind an unreleased change to the app the data still arrive; app, rule data and everything else wait."""
    up, lokal = repos
    (up / "data").mkdir()
    (up / "data" / "zahlen.json").write_text("1")
    (up / "data" / "ФАРЗОНА alt.tsv").write_text("weg")
    sh(up, "add", ".")
    sh(up, "commit", "-qm", "Daten 1")
    daten1 = kopf(up)
    (up / "a.txt").write_text("App")
    (up / "data" / "zahlen.json").write_text("3")
    (up / "data" / "vokallaengen.json").write_text("Regeln 2")
    sh(up, "add", ".")
    sh(up, "commit", "-qm", "App, Regeln und Daten")
    (up / "data" / "zahlen.json").write_text("4")
    (up / "data" / "ФАРЗОНА neu.tsv").write_text("neu")
    sh(up, "rm", "-q", "data/ФАРЗОНА alt.tsv")
    sh(up, "add", ".")
    sh(up, "commit", "-qm", "Daten 4")
    assert wazan_app.daten_nachziehen() == 2          # one fast-forward, one local commit on top
    assert (lokal / "data" / "zahlen.json").read_text() == "4" and (lokal / "a.txt").read_text() == "1"
    assert not (lokal / "data" / "vokallaengen.json").exists()  # rule data come with the release
    assert (lokal / "data" / "ФАРЗОНА neu.tsv").read_text() == "neu" and not (lokal / "data" / "ФАРЗОНА alt.tsv").exists()
    assert wazan_app.grundlage() == (kopf(lokal), daten1)
    status = subprocess.run(["git", "-C", str(lokal), "status", "--porcelain"], capture_output=True, text=True)
    assert status.stdout == ""
    assert wazan_app.daten_nachziehen() == 0
    (up / "data" / "zahlen.json").write_text("5")
    sh(up, "commit", "-qam", "Daten 5")
    assert wazan_app.daten_nachziehen() == 1 and (lokal / "data" / "zahlen.json").read_text() == "5"
    assert wazan_app.grundlage()[1] == daten1
    # the release that carries the app change is still offered and applied; the data follow again
    sh(up, "tag", "v2", "HEAD~1")
    monkeypatch.setattr(wazan_app, "neuestes_release", lambda: "v2")
    assert wazan_app.aktualisieren(nur_pruefen=True) == "v2"
    assert wazan_app.aktualisieren() == "v2"
    assert (lokal / "a.txt").read_text() == "App" and (lokal / "data" / "vokallaengen.json").read_text() == "Regeln 2"
    assert (lokal / "data" / "zahlen.json").read_text() == "4" and wazan_app.aktualisieren() == ""
    assert wazan_app.daten_nachziehen() == 1 and kopf(lokal) == kopf(up)


def test_daten_in_neuem_format_warten(repos):
    up, lokal = repos
    (up / "data").mkdir()
    (up / "data" / "zahlen.json").write_text("neu")
    (up / "data" / "datenformat").write_text(str(wazan_app.DATENFORMAT + 1))
    (up / "a.txt").write_text("App")
    sh(up, "add", ".")
    sh(up, "commit", "-qm", "App und Daten in neuem Format")
    vorher = kopf(lokal)
    assert wazan_app.daten_nachziehen() == 0 and kopf(lokal) == vorher


def test_daten_hinter_code_nie_ueber_lokale_datei(repos):
    up, lokal = repos
    (up / "data").mkdir()
    (up / "data" / "zahlen.json").write_text("1")
    (up / "a.txt").write_text("App")
    sh(up, "add", ".")
    sh(up, "commit", "-qm", "App und Daten")
    vorher = kopf(lokal)
    (lokal / "data").mkdir()
    (lokal / "data" / "zahlen.json").write_text("lokal")
    assert wazan_app.daten_nachziehen() == 0
    assert (lokal / "data" / "zahlen.json").read_text() == "lokal" and kopf(lokal) == vorher


def test_regeldaten_wie_im_kern():
    from wazan.corpus_core import REGEL_DATEN
    assert wazan_app.REGELDATEN == tuple(f"data/{n}" for n in REGEL_DATEN)
    assert not wazan_app.nur_daten("data/vokallaengen.json")


def test_daten_nie_ueber_lokale_aenderung(repos, monkeypatch):
    up, lokal = repos
    (up / "data").mkdir()
    (up / "data" / "zahlen.json").write_text("1")
    sh(up, "add", ".")
    sh(up, "commit", "-qm", "Daten 1")
    vorher = kopf(lokal)
    (lokal / "a.txt").write_text("geaendert")
    assert wazan_app.daten_nachziehen() == 0 and kopf(lokal) == vorher
    sh(lokal, "checkout", "-q", "a.txt")
    (lokal / "data").mkdir()
    (lokal / "data" / "zahlen.json").write_text("lokal")  # untracked file in the way
    assert wazan_app.daten_nachziehen() == 0
    assert (lokal / "data" / "zahlen.json").read_text() == "lokal" and kopf(lokal) == vorher
    monkeypatch.setenv("WAZAN_KEIN_UPDATE", "1")
    (lokal / "data" / "zahlen.json").unlink()
    assert wazan_app.daten_nachziehen() == 0


def test_daten_nicht_ueber_codepfade(repos):
    assert wazan_app.nur_daten("data/wortindex/gedichte.tsv") and wazan_app.nur_daten("docs/daten.json")
    assert not wazan_app.nur_daten("docs/index.html") and not wazan_app.nur_daten("src/wazan/app.py")
    assert not wazan_app.nur_daten("database/x") and not wazan_app.nur_daten("requirements.txt")


def test_eigene_lesung_haelt_kein_release_auf(repos, monkeypatch):
    """Eine Lesung von Hand ändert data/validierung/review.jsonl; das Release kommt trotzdem an."""
    up, lokal = repos
    (up / "data" / "validierung").mkdir(parents=True)
    (up / "data" / "validierung" / "review.jsonl").write_text("a\n")
    sh(up, "add", ".")
    sh(up, "commit", "-qm", "lesungen")
    sh(up, "tag", "v2")
    monkeypatch.setattr(wazan_app, "neuestes_release", lambda: "v2")
    wazan_app.aktualisieren()
    (lokal / "data" / "validierung" / "review.jsonl").write_text("a\neigene\n")
    (up / "a.txt").write_text("3")
    sh(up, "commit", "-qam", "3")
    sh(up, "tag", "v3")
    monkeypatch.setattr(wazan_app, "neuestes_release", lambda: "v3")
    assert wazan_app.aktualisieren() == "v3" and kopf(lokal) == kopf(up)
    assert (lokal / "data" / "validierung" / "review.jsonl").read_text() == "a\neigene\n"


def test_release_nie_ueber_eigene_lesung(repos, monkeypatch):
    """Ändert das Release dieselbe Datei, bleibt alles stehen, und der Grund wird genannt."""
    up, lokal = repos
    (up / "data" / "validierung").mkdir(parents=True)
    (up / "data" / "validierung" / "review.jsonl").write_text("a\n")
    sh(up, "add", ".")
    sh(up, "commit", "-qm", "lesungen")
    sh(up, "tag", "v2")
    monkeypatch.setattr(wazan_app, "neuestes_release", lambda: "v2")
    wazan_app.aktualisieren()
    v2 = kopf(lokal)
    (lokal / "data" / "validierung" / "review.jsonl").write_text("a\neigene\n")
    (up / "data" / "validierung" / "review.jsonl").write_text("a\nfremde\n")
    sh(up, "commit", "-qam", "3")
    sh(up, "tag", "v3")
    monkeypatch.setattr(wazan_app, "neuestes_release", lambda: "v3")
    monkeypatch.setattr(wazan_app, "GESPERRT", [])
    assert wazan_app.aktualisieren() == "" and kopf(lokal) == v2
    assert (lokal / "data" / "validierung" / "review.jsonl").read_text() == "a\neigene\n"
    assert any("review.jsonl" in g for g in wazan_app.GESPERRT)
