import pytest

from hwpx_form_kit import Doc
from hwpx_form_kit.precheck import main, run_checks


def test_blank_form_is_flagged(sample_hwpx):
    warns, _ = run_checks([sample_hwpx])
    kinds = " ".join(warns)
    assert "empty date" in kinds
    assert "consent box not ticked" in kinds


def test_filled_form_passes(sample_hwpx, tmp_path):
    d = Doc(sample_hwpx)
    d.check("동의")
    d.sub("<hp:t>2026년    월    일</hp:t>", "<hp:t>2026년 1월 2일</hp:t>")
    out = d.save(tmp_path / "ok.hwpx")
    warns, infos = run_checks([out])
    assert warns == []
    assert any("hwpx" in i for i in infos)


def test_text_limits_and_placeholders(tmp_path):
    p = tmp_path / "statement.txt"
    p.write_text("가" * 30 + " TODO 홍길동 000000-3000000", encoding="utf-8")
    warns, _ = run_checks([p], chars=40)
    s = " ".join(warns)
    assert "placeholder" in s and "resident registration" in s and "chars > 40" in s


def test_cli_exit_code(sample_hwpx):
    with pytest.raises(SystemExit) as e:
        main([str(sample_hwpx)])
    assert e.value.code == 1


def test_pdf_unsigned_field_flagged(printed_pdf, tmp_path):
    pytest.importorskip("pymupdf")
    warns, _ = run_checks([printed_pdf], expect_name="없는이름", sheet=tmp_path / "sheets")
    s = " ".join(warns)
    assert "signature field without image" in s
    assert "applicant name not found" in s
    assert len([w for w in warns if "signature field" in w]) == 1  # guardian row is not required
    assert (tmp_path / "sheets" / "sheet_print.png").exists()
