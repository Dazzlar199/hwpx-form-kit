"""hwp2hwpx on a tiny hand-written stand-in for a pyhwp XML dump (no real .hwp needed)."""
import zipfile

import pytest

pytest.importorskip("lxml")

from hwpx_form_kit import Doc  # noqa: E402
from hwpx_form_kit.hwp2hwpx import main  # noqa: E402

L7 = 'ko="{0}" en="{0}" cn="{0}" jp="{0}" other="{0}" symbol="{0}" user="{0}"'
BORDER = "".join(f'<Border attribute-name="{s}" stroke-type="{t}" width="0.1mm" color="#000000"/>'
                 for s, t in (("left", "solid"), ("right", "solid"), ("top", "solid"), ("bottom", "solid"), ("diagonal", "none")))
PLAIN = BORDER.replace('"solid"', '"none"')
CHAR = (f'<CharShape basesize="1000" text-color="#000000" shade-color="#ffffff" italic="0" bold="0" underline="none" underline-color="#000000">'
        f'<FontFace {L7.format(0)}/><LetterWidthExpansion {L7.format(100)}/><LetterSpacing {L7.format(0)}/>'
        f'<RelativeSize {L7.format(100)}/><Position {L7.format(0)}/></CharShape>')
PARA = ('<ParaShape tabdef-id="0" minimum-space="0" lineheight-along-fontsize="0" use-paper-grid="0" align="both" valign="font" '
        'head-shape="none" numbering-bullet-id="0" level="0" linebreak-alphabet="word" linebreak-hangul="word" protect-single-line="0" '
        'with-next-paragraph="0" protect="0" start-new-page="0" autospace-alphabet="0" autospace-number="0" indent="0" '
        'doubled-margin-left="0" doubled-margin-right="0" doubled-margin-top="0" doubled-margin-bottom="0" linespacing-type="ratio" '
        'linespacing="160" borderfill-id="1" border-left="0" border-right="0" border-top="0" border-bottom="0" linked-border="0" ignore-margin="0"/>')


def para(text):
    return (f'<Paragraph parashape-id="0" style-id="0" new-page="0" new-column="0"><LineSeg height-text="1000">'
            f'<Text charshape-id="0">{text}</Text><ControlChar code="13" charshape-id="0"/></LineSeg></Paragraph>')


def cell(col, text):
    return (f'<TableCell col="{col}" row="0" colspan="1" rowspan="1" width="10000" height="2000" valign="middle" borderfill-id="2" '
            f'padding-left="510" padding-right="510" padding-top="141" padding-bottom="141">{para(text)}</TableCell>')


TABLE = ('<Paragraph parashape-id="0" style-id="0" new-page="0" new-column="0"><LineSeg height-text="1000">'
         '<TableControl z-order="0" width="20000" height="2000" inline="1" margin-left="0" margin-right="0" margin-top="0" margin-bottom="0">'
         '<TableBody rows="1" cols="2" cellspacing="0" borderfill-id="2" split-page="split" repeat-header="0" '
         'padding-left="510" padding-right="510" padding-top="141" padding-bottom="141">'
         f'<TableRow>{cell(0, "성  명")}{cell(1, "")}</TableRow></TableBody></TableControl>'
         '<ControlChar code="13" charshape-id="0"/></LineSeg></Paragraph>')

DUMP = f'''<HwpDoc><DocInfo>
<IdMappings ko-fonts="1" en-fonts="1" cn-fonts="1" jp-fonts="1" other-fonts="1" symbol-fonts="1" user-fonts="1"/>
{"".join('<FaceName name="Example Serif"/>' for _ in range(7))}
<BorderFill effect-3d="0" effect-shadow="0">{PLAIN}</BorderFill>
<BorderFill effect-3d="0" effect-shadow="0">{BORDER}<FillColorPattern background-color="#ffffff"/></BorderFill>
{CHAR}<TabDef autotab-left="0" autotab-right="0"/>{PARA}
<Style kind="para" local-name="바탕글" name="Normal" parashape-id="0" charshape-id="0" next-style-id="0" lang-id="1042"/>
</DocInfo><BodyText><SectionDef><PageDef orientation="portrait" width="59528" height="84188" header-offset="4252" footer-offset="4252"
 bookbinding-offset="0" left-offset="8504" right-offset="8504" top-offset="5668" bottom-offset="4252"/>
<ColumnSet>{para("예시 신청서")}{TABLE}{para("□ 동의  □ 동의하지 않음")}</ColumnSet></SectionDef></BodyText></HwpDoc>'''


def test_convert_and_fill(tmp_path):
    src = tmp_path / "dump.xml"
    src.write_text(DUMP, encoding="utf-8")
    out = tmp_path / "converted.hwpx"
    main([str(src), str(out)])
    with zipfile.ZipFile(out) as z:
        assert z.namelist()[0] == "mimetype"
        assert "Contents/header.xml" in z.namelist()
    d = Doc(out)
    assert "예시 신청서" in d.text()
    d.cell("<hp:t>성  명</hp:t>", 1, 0, ["김예시"])
    d.check("동의")
    filled = d.save(tmp_path / "filled.hwpx")
    assert "김예시" in Doc(filled).text() and "■ 동의" in Doc(filled).text()
