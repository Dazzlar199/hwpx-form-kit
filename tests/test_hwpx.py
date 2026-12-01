import zipfile

from hwpx_form_kit import Doc, load_applicant, today
from hwpx_form_kit.precheck import hwpx_text


def test_fill_save_reload(sample_hwpx, applicant_yaml, tmp_path):
    A = load_applicant(applicant_yaml)
    d = Doc(sample_hwpx)
    assert d.blanks(), "fresh form should have blanks"
    d.cell("<hp:t>성  명</hp:t>", 1, 0, [A.name])
    d.cell("<hp:t>성  명</hp:t>", 1, 1, [A.birth("{y}. {m}. {d}.")])
    d.cell("<hp:t>성  명</hp:t>", 1, 2, [A.phone])
    d.cell("<hp:t>성  명</hp:t>", 1, 3, [A.email])
    d.cell("<hp:t>성  명</hp:t>", 1, 4, [A.address, "(두 번째 줄)"])
    assert d.check("동의") == 1
    d.sub("<hp:t>2026년    월    일</hp:t>", f"<hp:t>{today()}</hp:t>")
    d.flow_tables()
    out = d.save(tmp_path / "out" / "filled.hwpx")

    again = Doc(out)
    t = again.text()
    for v in (A.name, "1990. 01. 02.", A.phone, A.email, A.address, "(두 번째 줄)", today()):
        assert v in t
    assert "■ 동의" in t and "□ 동의하지 않음" in t
    assert 'treatAsChar="1"' not in again.xml
    assert again.blanks() == []
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
        assert names[0] == "mimetype" and z.getinfo("mimetype").compress_type == zipfile.ZIP_STORED
    assert set(names) == set(zipfile.ZipFile(sample_hwpx).namelist())


def test_check_handles_split_runs(sample_hwpx):
    d = Doc(sample_hwpx)
    d.xml = d.xml.replace("<hp:t>□ 동의    □ 동의하지 않음</hp:t>",
                          '<hp:t>□</hp:t></hp:run><hp:run charPrIDRef="0"><hp:t>동의합니다</hp:t>')
    assert d.check("동의") == 1
    assert "■</hp:t>" in d.xml


def test_page_break_and_escape(sample_hwpx):
    d = Doc(sample_hwpx)
    d.page_break_before("<hp:t>개인정보")
    assert 'pageBreak="1"' in d.xml
    d.cell("<hp:t>성  명</hp:t>", 1, 0, ["A & B <C>"])
    assert "A &amp; B &lt;C&gt;" in d.xml


def test_hwpx_text(sample_hwpx):
    assert "(서명 또는 인)" in hwpx_text(sample_hwpx)
