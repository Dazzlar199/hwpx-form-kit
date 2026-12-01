import builtins

from hwpx_form_kit import applicant as ap


def test_load(applicant_yaml, signature_png):
    A = ap.load_applicant(applicant_yaml)
    assert A.name == "김예시"
    assert A.birth("{y}-{m}-{d}") == "1990-01-02"
    assert A.email == "applicant@example.com"
    assert A.address == "예시시 예시구 예시로 1"
    assert A.signature == str(signature_png.resolve())


def test_flat_parser_without_pyyaml(applicant_yaml, monkeypatch):
    real = builtins.__import__

    def fake(name, *a, **k):
        if name == "yaml":
            raise ImportError
        return real(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake)
    A = ap.load_applicant(applicant_yaml)
    assert A.birth() == "1990. 01. 02." and A.org == "예시상점"


def test_env_var(applicant_yaml, monkeypatch):
    monkeypatch.setenv("HWPX_APPLICANT", str(applicant_yaml))
    assert ap.load_applicant().phone == "010-0000-0000"
