"""Build a small, made-up application form as .hwpx (for tests and examples).

    python -m hwpx_form_kit.sample sample_form.hwpx

The form has an applicant table (name / birth date / phone / email / address), a consent line with
'□ 동의  □ 동의하지 않음', an empty date line and a '(서명 또는 인)' signature marker.
It is a minimal package; every field is fictional and it is not modelled on any real organisation's form.
"""
import sys
import zipfile
from pathlib import Path

from .hwp2hwpx import CONTAINER, CONTENT_HPF, DEFAULT_VERSION, MANIFEST, NSDECL, SETTINGS, XMLHEAD

LANGS = ("HANGUL", "LATIN", "HANJA", "JAPANESE", "OTHER", "SYMBOL", "USER")


def _lang_attrs(v):
    return " ".join(f'{k}="{v}"' for k in ("hangul", "latin", "hanja", "japanese", "other", "symbol", "user"))


def _char_pr(i, height, bold=False):
    return (f'<hh:charPr id="{i}" height="{height}" textColor="#000000" shadeColor="none" useFontSpace="0" useKerning="0" '
            f'symMark="NONE" borderFillIDRef="1"><hh:fontRef {_lang_attrs(0)}/><hh:ratio {_lang_attrs(100)}/>'
            f'<hh:spacing {_lang_attrs(0)}/><hh:relSz {_lang_attrs(100)}/><hh:offset {_lang_attrs(0)}/>'
            + ("<hh:bold/>" if bold else "") + "</hh:charPr>")


def _para_pr(i, align):
    return (f'<hh:paraPr id="{i}" tabPrIDRef="0" condense="0" fontLineHeight="0" snapToGrid="1" suppressLineNumbers="0" checked="0">'
            f'<hh:align horizontal="{align}" vertical="BASELINE"/><hh:heading type="NONE" idRef="0" level="0"/>'
            '<hh:breakSetting breakLatinWord="KEEP_WORD" breakNonLatinWord="KEEP_WORD" widowOrphan="0" keepWithNext="0" keepLines="0" pageBreakBefore="0" lineWrap="BREAK"/>'
            '<hh:autoSpacing eAsianEng="0" eAsianNum="0"/>'
            '<hh:margin><hc:intent value="0" unit="HWPUNIT"/><hc:left value="0" unit="HWPUNIT"/><hc:right value="0" unit="HWPUNIT"/>'
            '<hc:prev value="0" unit="HWPUNIT"/><hc:next value="0" unit="HWPUNIT"/></hh:margin>'
            '<hh:lineSpacing type="PERCENT" value="160" unit="HWPUNIT"/>'
            '<hh:border borderFillIDRef="1" offsetLeft="0" offsetRight="0" offsetTop="0" offsetBottom="0" connect="0" ignoreMargin="0"/></hh:paraPr>')


def _border_fill(i, stroke):
    sides = "".join(f'<hh:{s}Border type="{stroke}" width="0.12 mm" color="#000000"/>' for s in ("left", "right", "top", "bottom"))
    return (f'<hh:borderFill id="{i}" threeD="0" shadow="0" centerLine="NONE" breakCellSeparateLine="0">'
            '<hh:slash type="NONE" Crooked="0" isCounter="0"/><hh:backSlash type="NONE" Crooked="0" isCounter="0"/>'
            f'{sides}<hh:diagonal type="SOLID" width="0.1 mm" color="#000000"/></hh:borderFill>')


def header_xml():
    fonts = "".join(f'<hh:fontface lang="{lang}" fontCnt="1"><hh:font id="0" face="함초롬바탕" type="TTF" isEmbedded="0"/></hh:fontface>'
                    for lang in LANGS)
    return (XMLHEAD + f'<hh:head {NSDECL} version="1.2" secCnt="1">'
            '<hh:beginNum page="1" footnote="1" endnote="1" pic="1" tbl="1" equation="1"/><hh:refList>'
            f'<hh:fontfaces itemCnt="7">{fonts}</hh:fontfaces>'
            f'<hh:borderFills itemCnt="2">{_border_fill(1, "NONE")}{_border_fill(2, "SOLID")}</hh:borderFills>'
            f'<hh:charProperties itemCnt="2">{_char_pr(0, 1000)}{_char_pr(1, 1600, bold=True)}</hh:charProperties>'
            '<hh:tabProperties itemCnt="1"><hh:tabPr id="0" autoTabLeft="0" autoTabRight="0"/></hh:tabProperties>'
            '<hh:numberings itemCnt="0"/>'
            f'<hh:paraProperties itemCnt="2">{_para_pr(0, "JUSTIFY")}{_para_pr(1, "CENTER")}</hh:paraProperties>'
            '<hh:styles itemCnt="1"><hh:style id="0" type="PARA" name="바탕글" engName="Normal" paraPrIDRef="0" charPrIDRef="0" '
            'nextStyleIDRef="0" langID="1042" lockForm="0"/></hh:styles>'
            '</hh:refList><hh:compatibleDocument targetProgram="HWP201X"><hh:layoutCompatibility/></hh:compatibleDocument>'
            '<hh:docOption><hh:linkinfo path="" pageInherit="0" footnoteInherit="0"/></hh:docOption><hh:trackchageConfig flags="56"/></hh:head>')


def _p(text, cp=0, para=0, extra=""):
    t = f"<hp:t>{text}</hp:t>" if text else ""
    return (f'<hp:p id="0" paraPrIDRef="{para}" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">'
            f'<hp:run charPrIDRef="{cp}">{extra}{t}</hp:run></hp:p>')


def _tc(col, row, text, width):
    return ('<hp:tc name="" header="0" hasMargin="0" protect="0" editable="0" dirty="0" borderFillIDRef="2">'
            '<hp:subList id="" textDirection="HORIZONTAL" lineWrap="BREAK" vertAlign="CENTER" linkListIDRef="0" '
            'linkListNextIDRef="0" textWidth="0" textHeight="0" hasTextRef="0" hasNumRef="0">'
            f'{_p(text)}</hp:subList><hp:cellAddr colAddr="{col}" rowAddr="{row}"/><hp:cellSpan colSpan="1" rowSpan="1"/>'
            f'<hp:cellSz width="{width}" height="2000"/><hp:cellMargin left="510" right="510" top="141" bottom="141"/></hp:tc>')


ROWS = ["성  명", "생년월일", "연 락 처", "이 메 일", "주  소"]


def table_xml():
    rows = "".join(f"<hp:tr>{_tc(0, r, label, 10000)}{_tc(1, r, '', 32000)}</hp:tr>" for r, label in enumerate(ROWS))
    return ('<hp:tbl id="1000001" zOrder="0" numberingType="TABLE" textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" lock="0" '
            f'dropcapstyle="None" pageBreak="CELL" repeatHeader="0" rowCnt="{len(ROWS)}" colCnt="2" cellSpacing="0" borderFillIDRef="2" noAdjust="0">'
            f'<hp:sz width="42000" widthRelTo="ABSOLUTE" height="{2000 * len(ROWS)}" heightRelTo="ABSOLUTE" protect="0"/>'
            '<hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0" holdAnchorAndSO="0" vertRelTo="PARA" '
            'horzRelTo="PARA" vertAlign="TOP" horzAlign="LEFT" vertOffset="0" horzOffset="0"/>'
            '<hp:outMargin left="0" right="0" top="0" bottom="0"/><hp:inMargin left="510" right="510" top="141" bottom="141"/>'
            f'{rows}</hp:tbl><hp:t/>')


SEC_PR = ('<hp:secPr id="" textDirection="HORIZONTAL" spaceColumns="1134" tabStop="8000" outlineShapeIDRef="1" memoShapeIDRef="0" '
          'textVerticalWidthHead="0" masterPageCnt="0"><hp:grid lineGrid="0" charGrid="0" wonggojiFormat="0"/>'
          '<hp:startNum pageStartsOn="BOTH" page="0" pic="0" tbl="0" equation="0"/>'
          '<hp:pagePr landscape="WIDELY" width="59528" height="84188" gutterType="LEFT_ONLY">'
          '<hp:margin header="4252" footer="4252" gutter="0" left="8504" right="8504" top="5668" bottom="4252"/></hp:pagePr>'
          '</hp:secPr><hp:ctrl><hp:colPr id="" type="NEWSPAPER" layout="LEFT" colCount="1" sameSz="1" sameGap="0"/></hp:ctrl>')


def section_xml():
    body = [
        _p("참가 신청서 (예시)", cp=1, para=1, extra=SEC_PR),
        _p(""),
        f'<hp:p id="0" paraPrIDRef="0" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0"><hp:run charPrIDRef="0">{table_xml()}</hp:run></hp:p>',
        _p(""),
        _p("개인정보 수집·이용에 동의합니까?"),
        _p("□ 동의    □ 동의하지 않음"),
        _p(""),
        _p("2026년    월    일", para=1),
        _p("신청인                (서명 또는 인)", para=1),
    ]
    return XMLHEAD + f'<hs:sec {NSDECL}>' + "".join(body) + "</hs:sec>"


def make_sample_hwpx(out):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/hwp+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("version.xml", DEFAULT_VERSION, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("Contents/header.xml", header_xml(), compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("Contents/section0.xml", section_xml(), compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("settings.xml", SETTINGS, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("META-INF/container.xml", CONTAINER, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("META-INF/manifest.xml", MANIFEST, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("Contents/content.hpf", CONTENT_HPF % (NSDECL, ""), compress_type=zipfile.ZIP_DEFLATED)
    return out


if __name__ == "__main__":
    print(make_sample_hwpx(sys.argv[1] if len(sys.argv) > 1 else "sample_form.hwpx"))
