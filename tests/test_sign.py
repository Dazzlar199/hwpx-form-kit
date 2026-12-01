import pytest

pymupdf = pytest.importorskip("pymupdf")

from hwpx_form_kit.precheck import run_checks  # noqa: E402
from hwpx_form_kit.sign import find_slots, main, sign_pdf  # noqa: E402

from .conftest import FAKE_NAME  # noqa: E402


def test_sign_places_image_and_skips_guardian(printed_pdf, signature_png, tmp_path):
    out = tmp_path / "signed.pdf"
    report = sign_pdf(printed_pdf, out, signature_png)
    assert any("signed" in r for r in report)
    assert any("skipped" in r for r in report)
    doc = pymupdf.open(out)
    page = doc[0]
    assert len(page.get_images()) == 1
    assert page.get_text().count("서명 또는 인") == 1  # applicant marker erased, guardian marker kept
    img = page.get_image_bbox(page.get_images(full=True)[0])
    applicant_row = [r for mk, r, left in find_slots(pymupdf.open(printed_pdf)[0]) if "신청인" in left][0]
    assert abs((img.y0 + img.y1) / 2 - (applicant_row.y0 + applicant_row.y1) / 2) < 2
    warns, _ = run_checks([out], expect_name=FAKE_NAME)
    assert warns == []


def test_only_signed_drops_other_pages(printed_pdf, signature_png, tmp_path):
    out = tmp_path / "signed_only.pdf"
    sign_pdf(printed_pdf, out, signature_png, only_signed=True)
    assert len(pymupdf.open(out)) == 1


def test_cli_uses_applicant_signature(printed_pdf, applicant_yaml, tmp_path, capsys):
    out = tmp_path / "cli.pdf"
    main([str(printed_pdf), str(out), "--applicant", str(applicant_yaml)])
    assert out.exists() and "signed" in capsys.readouterr().out


def test_bracket_split_marker(signature_png, tmp_path):
    doc = pymupdf.open()
    page = doc.new_page()
    # Hancom printouts can emit '(', '인', ')' as separate text objects: draw them one by one, touching.
    page.insert_text((72, 100), "신청인", fontname="korea", fontsize=11)
    x = 200
    for ch in "(인)":
        page.insert_text((x, 100), ch, fontname="korea", fontsize=11)
        x += pymupdf.get_text_length(ch, fontname="korea", fontsize=11)
    src = tmp_path / "split.pdf"
    doc.save(src)
    words = [w[4] for w in pymupdf.open(src)[0].get_text("words")]
    slots = find_slots(pymupdf.open(src)[0])
    assert slots, words
    out = tmp_path / "split_signed.pdf"
    assert any("signed" in r for r in sign_pdf(src, out, signature_png))
