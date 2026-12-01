"""HWP (5.x) -> HWPX converter for simple form documents (text, tables, styles).

Hancom Office for Mac is a viewer (no Save As), so convert from the pyhwp XML dump:
    hwp5proc xml form.hwp > form.xml          # pyhwp (pip install pyhwp)
    hwp2hwpx form.xml out.hwpx [skeleton_dir]
skeleton_dir (optional): an unzipped hwpx to borrow version.xml from. A generic one is used otherwise.
Handles: fonts, borderFills, charPr, paraPr, styles, tabPr, numbering, page def, paragraphs, tables (nested).
Skips: NewNumbering, line segments (Hancom relayouts), images, headers/footers, fields.
"""
import os
import re
import sys
import zipfile
from xml.sax.saxutils import escape, quoteattr

NSDECL = ('xmlns:ha="http://www.hancom.co.kr/hwpml/2011/app" xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph" '
          'xmlns:hp10="http://www.hancom.co.kr/hwpml/2016/paragraph" xmlns:hs="http://www.hancom.co.kr/hwpml/2011/section" '
          'xmlns:hc="http://www.hancom.co.kr/hwpml/2011/core" xmlns:hh="http://www.hancom.co.kr/hwpml/2011/head" '
          'xmlns:hhs="http://www.hancom.co.kr/hwpml/2011/history" xmlns:hm="http://www.hancom.co.kr/hwpml/2011/master-page" '
          'xmlns:hpf="http://www.hancom.co.kr/schema/2011/hpf" xmlns:dc="http://purl.org/dc/elements/1.1/" '
          'xmlns:opf="http://www.idpf.org/2007/opf/" xmlns:ooxmlchart="http://www.hancom.co.kr/hwpml/2016/ooxmlchart" '
          'xmlns:epub="http://www.idpf.org/2007/ops" xmlns:config="urn:oasis:names:tc:opendocument:xmlns:config:1.0"')
XMLHEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>'
LANGS = [('ko', 'HANGUL', 'hangul'), ('en', 'LATIN', 'latin'), ('cn', 'HANJA', 'hanja'), ('jp', 'JAPANESE', 'japanese'),
         ('other', 'OTHER', 'other'), ('symbol', 'SYMBOL', 'symbol'), ('user', 'USER', 'user')]
STROKE = {'none': 'NONE', 'solid': 'SOLID', 'dotted': 'DOT', 'dashed': 'DASH', 'dash': 'DASH', 'dot': 'DOT', 'double': 'DOUBLE_SLIM'}
ALIGN = {'both': 'JUSTIFY', 'left': 'LEFT', 'right': 'RIGHT', 'center': 'CENTER', 'distribute': 'DISTRIBUTE', 'divide': 'DISTRIBUTE_SPACE'}
LSTYPE = {'ratio': 'PERCENT', 'fixed': 'FIXED', 'spaceonly': 'BETWEEN_LINES', 'minimum': 'AT_LEAST'}
VALIGN = {'font': 'BASELINE', 'top': 'TOP', 'middle': 'CENTER', 'bottom': 'BOTTOM'}
HEAD = {'none': 'NONE', 'outline': 'OUTLINE', 'number': 'NUMBER', 'bullet': 'BULLET'}
CVALIGN = {'top': 'TOP', 'middle': 'CENTER', 'bottom': 'BOTTOM'}


def A(**kw):
    return ' '.join('%s=%s' % (k.rstrip('_'), quoteattr(str(v))) for k, v in kw.items())


def width(w):
    return w.replace('mm', ' mm') if ' ' not in w else w


def color(c):
    return c.upper() if c else '#000000'


def header_xml(r):
    out = [XMLHEAD, '<hh:head %s version="1.2" secCnt="1">' % NSDECL,
           '<hh:beginNum page="1" footnote="1" endnote="1" pic="1" tbl="1" equation="1"/><hh:refList>']
    idm = r.find('.//IdMappings')
    faces = list(r.iter('FaceName'))
    out.append('<hh:fontfaces itemCnt="7">')
    pos = 0
    for key, lang, _ in LANGS:
        n = int(idm.get(key + '-fonts'))
        out.append('<hh:fontface lang="%s" fontCnt="%d">' % (lang, n))
        for i, f in enumerate(faces[pos:pos + n]):
            out.append('<hh:font id="%d" face=%s type="TTF" isEmbedded="0"/>' % (i, quoteattr(f.get('name'))))
        out.append('</hh:fontface>')
        pos += n
    out.append('</hh:fontfaces>')
    bfs = list(r.iter('BorderFill'))
    bfs = [b for b in bfs if b.getparent().tag != 'PageBorderFill']
    out.append('<hh:borderFills itemCnt="%d">' % len(bfs))
    for i, b in enumerate(bfs, 1):
        bd = {x.get('attribute-name'): x for x in b.findall('Border')}
        s = ['<hh:borderFill id="%d" threeD="%s" shadow="%s" centerLine="NONE" breakCellSeparateLine="0">'
             % (i, b.get('effect-3d'), b.get('effect-shadow')),
             '<hh:slash type="NONE" Crooked="0" isCounter="0"/><hh:backSlash type="NONE" Crooked="0" isCounter="0"/>']
        for side in ('left', 'right', 'top', 'bottom'):
            x = bd[side]
            s.append('<hh:%sBorder type="%s" width="%s" color="%s"/>' % (side, STROKE[x.get('stroke-type')], width(x.get('width')), color(x.get('color'))))
        x = bd.get('diagonal')
        s.append('<hh:diagonal type="%s" width="%s" color="%s"/>' % (STROKE.get(x.get('stroke-type'), 'SOLID'), width(x.get('width')), color(x.get('color'))))
        fp = b.find('FillColorPattern')
        if fp is not None:
            bg = fp.get('background-color').lower()
            s.append('<hc:fillBrush><hc:winBrush faceColor="%s" hatchColor="#FF000000" alpha="0"/></hc:fillBrush>' % ('none' if bg == '#ffffff' else color(bg)))
        s.append('</hh:borderFill>')
        out.append(''.join(s))
    out.append('</hh:borderFills>')
    # Character borders must point at a borderFill without strokes, otherwise every glyph gets a box.
    plain = next((i for i, b in enumerate(bfs, 1)
                  if all(b2.get('stroke-type') == 'none' for b2 in b.findall('Border') if b2.get('attribute-name') in ('left', 'right', 'top', 'bottom'))), 1)
    cs = list(r.iter('CharShape'))
    cs_start = len(out)
    out.append('<hh:charProperties itemCnt="%d">' % len(cs))
    for i, c in enumerate(cs):
        def grp(tag, name):
            e = c.find(tag)
            return '<hh:%s %s/>' % (name, ' '.join('%s="%s"' % (h, e.get(k)) for k, _, h in LANGS))
        shade = c.get('shade-color')
        shade = 'none' if shade.lower() == '#ffffff' else color(shade)
        s = ['<hh:charPr id="%d" height="%s" textColor="%s" shadeColor="%s" useFontSpace="0" useKerning="0" symMark="NONE" borderFillIDRef="%d">'
             % (i, c.get('basesize'), color(c.get('text-color')), shade, plain),
             grp('FontFace', 'fontRef'), grp('LetterWidthExpansion', 'ratio'), grp('LetterSpacing', 'spacing'),
             grp('RelativeSize', 'relSz'), grp('Position', 'offset')]
        if c.get('italic') == '1':
            s.append('<hh:italic/>')
        if c.get('bold') == '1':
            s.append('<hh:bold/>')
        if c.get('underline') not in (None, 'none', 'line_through'):  # pyhwp misreads a newer char-shape flag as line_through
            s.append('<hh:underline type="BOTTOM" shape="SOLID" color="%s"/>' % color(c.get('underline-color')))
        s.append('</hh:charPr>')
        out.append(''.join(s))
    for h, nid in sorted(EXTRA.items(), key=lambda x: x[1]):
        x = out[cs_start + 1]
        x = x.replace('id="0"', 'id="%d"' % nid, 1)
        x = re.sub(r'height="\d+"', 'height="%s"' % h, x, count=1)
        out.append(x)
    out[cs_start] = '<hh:charProperties itemCnt="%d">' % (len(cs) + len(EXTRA))
    out.append('</hh:charProperties>')
    tds = list(r.iter('TabDef'))
    out.append('<hh:tabProperties itemCnt="%d">' % len(tds))
    for i, t in enumerate(tds):
        tabs = t.findall('.//Tab')
        if tabs:
            out.append('<hh:tabPr id="%d" autoTabLeft="%s" autoTabRight="%s">' % (i, t.get('autotab-left'), t.get('autotab-right'))
                       + ''.join('<hh:tabItem pos="%s" type="%s" leader="NONE"/>' % (tb.get('pos'), tb.get('kind').upper()) for tb in tabs)
                       + '</hh:tabPr>')
        else:
            out.append('<hh:tabPr id="%d" autoTabLeft="%s" autoTabRight="%s"/>' % (i, t.get('autotab-left'), t.get('autotab-right')))
    out.append('</hh:tabProperties>')
    fmts = ['DIGIT', 'HANGUL_SYLLABLE', 'DIGIT', 'HANGUL_SYLLABLE', 'DIGIT', 'HANGUL_SYLLABLE', 'CIRCLED_DIGIT']
    nums = list(r.iter('Numbering'))
    out.append('<hh:numberings itemCnt="%d">' % len(nums))
    for i, n in enumerate(nums, 1):
        out.append('<hh:numbering id="%d" start="0">' % i)
        for lv, nl in enumerate(n.iter('NumberingLevel'), 1):
            out.append('<hh:paraHead start="1" level="%d" align="LEFT" useInstWidth="1" autoIndent="1" widthAdjust="0" textOffsetType="PERCENT" textOffset="50" numFormat="%s" charPrIDRef="4294967295" checkable="0">%s</hh:paraHead>'
                       % (lv, fmts[(lv - 1) % 7], escape(nl.get('numbering-format') or '')))
        out.append('</hh:numbering>')
    out.append('</hh:numberings>')
    ps = list(r.iter('ParaShape'))
    out.append('<hh:paraProperties itemCnt="%d">' % len(ps))
    for i, p in enumerate(ps):
        g = p.get
        s = ['<hh:paraPr id="%d" tabPrIDRef="%s" condense="%s" fontLineHeight="%s" snapToGrid="%s" suppressLineNumbers="0" checked="0">'
             % (i, g('tabdef-id'), g('minimum-space'), g('lineheight-along-fontsize'), g('use-paper-grid')),
             '<hh:align horizontal="%s" vertical="%s"/>' % (ALIGN[g('align')], VALIGN.get(g('valign'), 'BASELINE')),
             '<hh:heading type="%s" idRef="%s" level="%s"/>' % (HEAD.get(g('head-shape'), 'NONE'), g('numbering-bullet-id'), g('level')),
             '<hh:breakSetting breakLatinWord="%s" breakNonLatinWord="%s" widowOrphan="%s" keepWithNext="%s" keepLines="%s" pageBreakBefore="%s" lineWrap="BREAK"/>'
             % ('KEEP_WORD' if g('linebreak-alphabet') == 'word' else 'BREAK_WORD',
                'KEEP_WORD' if g('linebreak-hangul') == 'word' else 'BREAK_WORD',
                g('protect-single-line'), g('with-next-paragraph'), g('protect'), g('start-new-page')),
             '<hh:autoSpacing eAsianEng="%s" eAsianNum="%s"/>' % (g('autospace-alphabet'), g('autospace-number')),
             '<hh:margin><hc:intent value="%s" unit="HWPUNIT"/><hc:left value="%s" unit="HWPUNIT"/><hc:right value="%s" unit="HWPUNIT"/><hc:prev value="%s" unit="HWPUNIT"/><hc:next value="%s" unit="HWPUNIT"/></hh:margin>'
             % (g('indent'), g('doubled-margin-left'), g('doubled-margin-right'), g('doubled-margin-top'), g('doubled-margin-bottom')),
             '<hh:lineSpacing type="%s" value="%s" unit="HWPUNIT"/>' % (LSTYPE[g('linespacing-type')], g('linespacing')),
             '<hh:border borderFillIDRef="%s" offsetLeft="%s" offsetRight="%s" offsetTop="%s" offsetBottom="%s" connect="%s" ignoreMargin="%s"/>'
             % (g('borderfill-id'), g('border-left'), g('border-right'), g('border-top'), g('border-bottom'), g('linked-border'), g('ignore-margin')),
             '</hh:paraPr>']
        out.append(''.join(s))
    out.append('</hh:paraProperties>')
    sts = list(r.iter('Style'))
    out.append('<hh:styles itemCnt="%d">' % len(sts))
    for i, st in enumerate(sts):
        out.append('<hh:style id="%d" type="%s" name=%s engName=%s paraPrIDRef="%s" charPrIDRef="%s" nextStyleIDRef="%s" langID="%s" lockForm="0"/>'
                   % (i, 'CHAR' if st.get('kind') == 'char' else 'PARA', quoteattr(st.get('local-name')), quoteattr(st.get('name')),
                      st.get('parashape-id'), st.get('charshape-id'), st.get('next-style-id'), st.get('lang-id')))
    out.append('</hh:styles>')
    out.append('</hh:refList><hh:compatibleDocument targetProgram="HWP201X"><hh:layoutCompatibility/></hh:compatibleDocument>'
               '<hh:docOption><hh:linkinfo path="" pageInherit="0" footnoteInherit="0"/></hh:docOption><hh:trackchageConfig flags="56"/></hh:head>')
    return ''.join(out)


def sec_pr(r):
    pd = r.find('.//PageDef')
    g = pd.get
    return ('<hp:secPr id="" textDirection="HORIZONTAL" spaceColumns="1134" tabStop="8000" outlineShapeIDRef="1" memoShapeIDRef="0" textVerticalWidthHead="0" masterPageCnt="0">'
            '<hp:grid lineGrid="0" charGrid="0" wonggojiFormat="0"/><hp:startNum pageStartsOn="BOTH" page="0" pic="0" tbl="0" equation="0"/>'
            '<hp:visibility hideFirstHeader="0" hideFirstFooter="0" hideFirstMasterPage="0" border="SHOW_ALL" fill="SHOW_ALL" hideFirstPageNum="0" hideFirstEmptyLine="0" showLineNumber="0"/>'
            '<hp:lineNumberShape restartType="0" countBy="0" distance="0" startNumber="0"/>'
            '<hp:pagePr landscape="%s" width="%s" height="%s" gutterType="LEFT_ONLY"><hp:margin header="%s" footer="%s" gutter="%s" left="%s" right="%s" top="%s" bottom="%s"/></hp:pagePr>'
            '<hp:footNotePr><hp:autoNumFormat type="DIGIT" userChar="" prefixChar="" suffixChar=")" supscript="0"/><hp:noteLine length="-1" type="SOLID" width="0.12 mm" color="#000000"/><hp:noteSpacing betweenNotes="283" belowLine="567" aboveLine="850"/><hp:numbering type="CONTINUOUS" newNum="1"/><hp:placement place="EACH_COLUMN" beneathText="0"/></hp:footNotePr>'
            '<hp:endNotePr><hp:autoNumFormat type="DIGIT" userChar="" prefixChar="" suffixChar=")" supscript="0"/><hp:noteLine length="14692344" type="SOLID" width="0.12 mm" color="#000000"/><hp:noteSpacing betweenNotes="0" belowLine="567" aboveLine="850"/><hp:numbering type="CONTINUOUS" newNum="1"/><hp:placement place="END_OF_DOCUMENT" beneathText="0"/></hp:endNotePr>'
            '<hp:pageBorderFill type="BOTH" borderFillIDRef="1" textBorder="PAPER" headerInside="0" footerInside="0" fillArea="PAPER"><hp:offset left="1417" right="1417" top="1417" bottom="1417"/></hp:pageBorderFill>'
            '<hp:pageBorderFill type="EVEN" borderFillIDRef="1" textBorder="PAPER" headerInside="0" footerInside="0" fillArea="PAPER"><hp:offset left="1417" right="1417" top="1417" bottom="1417"/></hp:pageBorderFill>'
            '<hp:pageBorderFill type="ODD" borderFillIDRef="1" textBorder="PAPER" headerInside="0" footerInside="0" fillArea="PAPER"><hp:offset left="1417" right="1417" top="1417" bottom="1417"/></hp:pageBorderFill>'
            '</hp:secPr><hp:ctrl><hp:colPr id="" type="NEWSPAPER" layout="LEFT" colCount="1" sameSz="1" sameGap="0"/></hp:ctrl>'
            % ('WIDELY' if g('orientation') == 'portrait' else 'NARROWLY', g('width'), g('height'), g('header-offset'), g('footer-offset'),
               g('bookbinding-offset'), g('left-offset'), g('right-offset'), g('top-offset'), g('bottom-offset')))


TBL_ID = [1000000]
CS_SIZES = []   # basesize per existing charshape, filled by convert()
EXTRA = {}      # height -> new charPr id (for empty paragraphs with no char shape in the dump)


def empty_cs(h):
    for i, b in enumerate(CS_SIZES):
        if b == h:
            return str(i)
    if h not in EXTRA:
        EXTRA[h] = len(CS_SIZES) + len(EXTRA)
    return str(EXTRA[h])


def table(tc):
    tb = tc.find('TableBody')
    TBL_ID[0] += 1
    rows = int(tb.get('rows'))
    s = ['<hp:tbl id="%d" zOrder="%s" numberingType="TABLE" textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" lock="0" dropcapstyle="None" pageBreak="%s" repeatHeader="%s" rowCnt="%d" colCnt="%s" cellSpacing="%s" borderFillIDRef="%s" noAdjust="0">'
         % (TBL_ID[0], tc.get('z-order'), 'TABLE' if tb.get('split-page') == 'split' else ('CELL' if tb.get('split-page') == 'by-cell' else 'NONE'),
            tb.get('repeat-header'), rows, tb.get('cols'), tb.get('cellspacing'), tb.get('borderfill-id')),
         '<hp:sz width="%s" widthRelTo="ABSOLUTE" height="%s" heightRelTo="ABSOLUTE" protect="0"/>' % (tc.get('width'), tc.get('height')),
         '<hp:pos treatAsChar="%s" affectLSpacing="0" flowWithText="1" allowOverlap="0" holdAnchorAndSO="0" vertRelTo="PARA" horzRelTo="%s" vertAlign="TOP" horzAlign="LEFT" vertOffset="0" horzOffset="0"/>'
         % (tc.get('inline'), 'PARA' if tc.get('inline') == '1' else 'COLUMN'),
         '<hp:outMargin left="%s" right="%s" top="%s" bottom="%s"/>' % (tc.get('margin-left'), tc.get('margin-right'), tc.get('margin-top'), tc.get('margin-bottom')),
         '<hp:inMargin left="%s" right="%s" top="%s" bottom="%s"/>' % (tb.get('padding-left'), tb.get('padding-right'), tb.get('padding-top'), tb.get('padding-bottom'))]
    for tr in tb.findall('TableRow'):
        s.append('<hp:tr>')
        for c in tr.findall('TableCell'):
            g = c.get
            s.append('<hp:tc name="" header="0" hasMargin="1" protect="0" editable="0" dirty="0" borderFillIDRef="%s">' % g('borderfill-id'))
            s.append('<hp:subList id="" textDirection="HORIZONTAL" lineWrap="BREAK" vertAlign="%s" linkListIDRef="0" linkListNextIDRef="0" textWidth="0" textHeight="0" hasTextRef="0" hasNumRef="0">'
                     % CVALIGN.get(g('valign'), 'CENTER'))
            for p in c.findall('Paragraph'):
                s.append(para(p))
            s.append('</hp:subList><hp:cellAddr colAddr="%s" rowAddr="%s"/><hp:cellSpan colSpan="%s" rowSpan="%s"/><hp:cellSz width="%s" height="%s"/><hp:cellMargin left="%s" right="%s" top="%s" bottom="%s"/></hp:tc>'
                     % (g('col'), g('row'), g('colspan'), g('rowspan'), g('width'), g('height'), g('padding-left'), g('padding-right'), g('padding-top'), g('padding-bottom')))
        s.append('</hp:tr>')
    s.append('</hp:tbl>')
    return ''.join(s)


def para(p, first=None):
    g = p.get
    out = ['<hp:p id="0" paraPrIDRef="%s" styleIDRef="%s" pageBreak="%s" columnBreak="%s" merged="0">'
           % (g('parashape-id'), g('style-id'), g('new-page'), g('new-column'))]
    runs = []  # list of [charPrID, [pieces]]

    def add(cs, piece):
        if runs and runs[-1][0] == cs:
            runs[-1][1].append(piece)
        else:
            runs.append([cs, [piece]])
    items = []
    for ls in p.findall('LineSeg'):
        items.extend(list(ls))
    first_cs = None
    for it in items:
        if it.tag == 'Text':
            first_cs = first_cs or it.get('charshape-id')
            add(it.get('charshape-id'), '<hp:t>%s</hp:t>' % escape(it.text or ''))
        elif it.tag == 'ControlChar':
            first_cs = first_cs or it.get('charshape-id')
            if it.get('code') == '13':
                if not runs:
                    add(it.get('charshape-id'), '')
            elif it.get('code') == '9':
                add(it.get('charshape-id'), '<hp:t><hp:tab width="4000" leader="0" type="1"/></hp:t>')
            elif it.get('code') == '10':
                add(it.get('charshape-id'), '<hp:t><hp:lineBreak/></hp:t>')
        elif it.tag == 'TableControl':
            add(runs[-1][0] if runs else (first_cs or '0'), table(it) + '<hp:t/>')
    if first is not None:
        cs = runs[0][0] if runs else '0'
        runs.insert(0, [cs, [first]])
    if not runs:
        ls = p.find('LineSeg')
        hgt = ls.get('height-text') if ls is not None else '1000'
        runs.append([empty_cs(hgt), ['']])
    for cs, pieces in runs:
        out.append('<hp:run charPrIDRef="%s">%s</hp:run>' % (cs, ''.join(pieces)))
    out.append('</hp:p>')
    return ''.join(out)


def section_xml(r):
    sec = r.find('BodyText/SectionDef')
    paras = [p for cs in sec.findall('ColumnSet') for p in cs.findall('Paragraph')]
    out = [XMLHEAD, '<hs:sec %s>' % NSDECL]
    for i, p in enumerate(paras):
        out.append(para(p, first=sec_pr(r) if i == 0 else None))
    out.append('</hs:sec>')
    return ''.join(out)


CONTENT_HPF = (XMLHEAD + '<opf:package %s version="" unique-identifier="" id=""><opf:metadata><opf:title/><opf:language>ko</opf:language></opf:metadata>'
               '<opf:manifest><opf:item id="header" href="Contents/header.xml" media-type="application/xml"/>'
               '<opf:item id="section0" href="Contents/section0.xml" media-type="application/xml"/>'
               '<opf:item id="settings" href="settings.xml" media-type="application/xml"/>%s</opf:manifest>'
               '<opf:spine><opf:itemref idref="header" linear="yes"/><opf:itemref idref="section0" linear="yes"/></opf:spine></opf:package>')
SETTINGS = (XMLHEAD + '<ha:HWPApplicationSetting xmlns:ha="http://www.hancom.co.kr/hwpml/2011/app" '
            'xmlns:config="urn:oasis:names:tc:opendocument:xmlns:config:1.0"><ha:CaretPosition listIDRef="0" paraIDRef="0" pos="0"/></ha:HWPApplicationSetting>')
CONTAINER = (XMLHEAD + '<ocf:container xmlns:ocf="urn:oasis:names:tc:opendocument:xmlns:container" xmlns:hpf="http://www.hancom.co.kr/schema/2011/hpf">'
             '<ocf:rootfiles><ocf:rootfile full-path="Contents/content.hpf" media-type="application/hwpml-package+xml"/></ocf:rootfiles></ocf:container>')
MANIFEST = XMLHEAD + '<odf:manifest xmlns:odf="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0"/>'


def write_hwpx(out, header, section, skel_version, bins=()):
    """bins: list of (item_id, filename_in_BinData, bytes, media_type)"""
    from lxml import etree
    for x in (header, section):
        etree.fromstring(x.encode('utf8'))  # well-formedness check
    items = ''.join('<opf:item id="%s" href="BinData/%s" media-type="%s" isEmbeded="1"/>' % (i, f, m) for i, f, _, m in bins)
    with zipfile.ZipFile(out, 'w') as z:
        z.writestr(zipfile.ZipInfo('mimetype'), 'application/hwp+zip', compress_type=zipfile.ZIP_STORED)
        z.writestr('version.xml', skel_version, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr('Contents/header.xml', header, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr('Contents/section0.xml', section, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr('settings.xml', SETTINGS, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr('META-INF/container.xml', CONTAINER, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr('META-INF/manifest.xml', MANIFEST, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr('Contents/content.hpf', CONTENT_HPF % (NSDECL, items), compress_type=zipfile.ZIP_DEFLATED)
        for _, f, data, _ in bins:
            z.writestr('BinData/' + f, data, compress_type=zipfile.ZIP_STORED)


def convert(xml_path):
    from lxml import etree
    r = etree.parse(xml_path).getroot()
    CS_SIZES[:] = [c.get('basesize') for c in r.iter('CharShape')]
    EXTRA.clear()
    TBL_ID[0] = 1000000
    sec = section_xml(r)
    return header_xml(r), sec


DEFAULT_VERSION = (XMLHEAD + '<hv:HCFVersion xmlns:hv="http://www.hancom.co.kr/hwpml/2011/version" tagetApplication="WORDPROCESSOR" '
                   'major="5" minor="1" micro="0" buildNumber="1" os="1" xmlVersion="1.4" application="Hancom Office Hangul" appVersion="10, 0, 0, 0"/>')


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) not in (2, 3):
        sys.exit('usage: hwp2hwpx form.xml out.hwpx [skeleton_dir]')
    xml_path, out = argv[0], argv[1]
    version = DEFAULT_VERSION
    if len(argv) == 3:
        with open(os.path.join(argv[2], 'version.xml'), encoding='utf8') as f:
            version = f.read()
    h, s = convert(xml_path)
    write_hwpx(out, h, s, version)
    print('wrote', out)


if __name__ == '__main__':
    main()
