"""Fixtures that build every test input in code: a fake hwpx form, a fake signature and a fake printed PDF.
No real forms, names or signatures are used."""
import pytest

from hwpx_form_kit.sample import make_sample_hwpx

FAKE_NAME = "김예시"


@pytest.fixture
def sample_hwpx(tmp_path):
    return make_sample_hwpx(tmp_path / "form.hwpx")


@pytest.fixture
def applicant_yaml(tmp_path, signature_png):
    p = tmp_path / "applicant.yaml"
    p.write_text(
        f"name: {FAKE_NAME}\n"
        "birth: 1990-01-02\n"
        "phone: 010-0000-0000\n"
        "email: applicant@example.com   # comment is ignored\n"
        "address: '예시시 예시구 예시로 1'\n"
        "sex: 여\n"
        "org: 예시상점\n"
        f"signature: {signature_png.name}\n",
        encoding="utf-8",
    )
    return p


@pytest.fixture
def signature_png(tmp_path):
    """A squiggle drawn in code on a transparent background (not anyone's signature)."""
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (244, 104), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pts = [(10 + i * 8, 52 + (25 if i % 2 else -25)) for i in range(29)]
    d.line(pts, fill=(20, 20, 120, 255), width=5)
    p = tmp_path / "signature.png"
    im.save(p)
    return p


@pytest.fixture
def printed_pdf(tmp_path):
    """Stand-in for a form printed from Hancom: an applicant row and a guardian row with signature markers."""
    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 100), "참가 신청서 (예시)", fontname="korea", fontsize=16)
    page.insert_text((72, 160), f"신청인  {FAKE_NAME}        (서명 또는 인)", fontname="korea", fontsize=11)
    page.insert_text((72, 200), "법정대리인            (서명 또는 인)", fontname="korea", fontsize=11)
    doc.new_page().insert_text((72, 100), "유의사항 (서명란 없음)", fontname="korea", fontsize=11)
    p = tmp_path / "print.pdf"
    doc.save(p)
    return p
