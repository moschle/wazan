"""No test may touch the keychain or the research folder of the computer it runs on."""
import pytest


@pytest.fixture(autouse=True)
def eigener_schluesselort(tmp_path, monkeypatch):
    from wazan import forschungszugang
    monkeypatch.setattr(forschungszugang, "_schluesselbund", lambda: None)
    monkeypatch.setenv("WAZAN_FORSCHUNG", str(tmp_path / "forschung"))
