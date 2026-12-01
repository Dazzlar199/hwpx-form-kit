"""Fill an HWPX form by editing its XML directly.

The Mac version of Hancom Office is a viewer and cannot save, so this edits
``Contents/section0.xml`` inside the hwpx (a zip) and writes a copy.
If your form is a legacy ``.hwp``, convert it first with ``hwp2hwpx``.

    from hwpx_form_kit import Doc, load_applicant, today
    A = load_applicant("applicant.yaml")
    d = Doc("form.hwpx")
    d.cell("<hp:t>성  명</hp:t>", 1, 0, [A.name])   # first (col,row) cell after the anchor
    d.sub("<hp:t>2026년    월    일</hp:t>", f"<hp:t>{today()}</hp:t>")
    d.check("동의")                                  # '□ 동의' -> '■ 동의' ('동의하지 않음' untouched)
    d.flow_tables()                                  # inline tables -> flowing tables (no clipping)
    d.page_break_before("<hp:t>유의사항</hp:t>")
    d.save("out/form_filled.hwpx")

After filling, print the form to PDF (see scripts/hprint.sh) and check every page.
"""
import re
import zipfile
from html import escape
from pathlib import Path


def run(cp, text):
    return f'<hp:run charPrIDRef="{cp}"><hp:t>{escape(text, quote=False)}</hp:t></hp:run>'


class Doc:
    def __init__(self, path, section="Contents/section0.xml"):
        self.path, self.section = Path(path), section
        with zipfile.ZipFile(self.path) as z:
            self.xml = z.read(section).decode("utf-8")
        self.log = []

    def _find(self, anchor, nth=0, start=0):
        a = start - 1
        for _ in range(nth + 1):
            a = self.xml.find(anchor, a + 1)
        assert a >= 0, f"anchor not found: {anchor}"
        return a

    def cell(self, anchor, col, row, lines, cp=None, nth=0, para=None, start=0):
        """Replace the contents of the first (col,row) cell after the nth ``anchor`` with ``lines``
        (one line = one paragraph).
        Without ``cp`` the cell's first run character shape is reused. If that is a hint style
        (grey, italic, bold blue), pass a body-text ``cp``.
        ``para`` overrides the paragraph shape (e.g. a justified one for long text in a centred cell)."""
        x = self.xml
        a = self._find(anchor, nth, start)
        ca = x.find(f'<hp:cellAddr colAddr="{col}" rowAddr="{row}"/>', a)
        assert ca > 0, f"cell not found: {anchor} c{col}r{row}"
        tc = x.rfind("<hp:tc ", 0, ca)
        s0 = x.find("<hp:subList", tc)
        s1 = x.find(">", s0) + 1
        e = x.find("</hp:subList>", s1)
        p0 = re.sub(r'id="\d+"', 'id="0"', x[s1:x.find(">", s1) + 1])
        if para is not None:
            p0 = re.sub(r'paraPrIDRef="\d+"', f'paraPrIDRef="{para}"', p0)
        if cp is None:
            m = re.search(r'charPrIDRef="(\d+)"', x[s1:e])
            cp = m.group(1) if m else "0"
        self.xml = x[:s1] + "".join(f"{p0}{run(cp, ln)}</hp:p>" for ln in lines) + x[e:]
        self.log.append(f"cell {anchor[:12]} c{col}r{row}")

    def sub(self, old, new, count=1):
        assert old in self.xml, f"not found: {old}"
        self.xml = self.xml.replace(old, new, count)
        self.log.append(old[:24])

    def check(self, label, box_from="□", box_to="■"):
        """Tick boxes like '□ 동의', '□동의', '□ 동의합니다'. Negative options ('동의하지 않음', '미동의')
        are left alone. Works whether the box and the label share one <hp:t> or are split across runs.
        Returns the number of boxes ticked."""
        neg = r"(?!\s*하지|\s*안\s*함|\s*않)"
        gap = r"(?:\s|</hp:t>(?:<[^>]+>)*<hp:t>)*"  # spaces, or tags only (label split into another run)
        pat = re.compile(re.escape(box_from) + "(" + gap + ")" + re.escape(label) + neg)
        n = 0

        def rep(m):
            nonlocal n
            n += 1
            return box_to + m.group(1) + label

        self.xml = pat.sub(rep, self.xml)
        assert n, f"checkbox not found: □ {label}"
        self.log.append(f"■ {label} x{n}")
        return n

    def flow_tables(self, anchors=None):
        """Hancom cannot split a table that is 'treated as a character' (treatAsChar=1) across pages and
        silently clips the overflow. Turn such tables into flowing tables. Without ``anchors``, all tables."""
        if anchors is None:
            idx = [m.start() for m in re.finditer(r"<hp:tbl ", self.xml)]
        else:
            idx = [self.xml.rfind("<hp:tbl ", 0, self._find(a)) for a in anchors]
        for i in idx:
            j = self.xml.find("<hp:pos ", i)
            k = self.xml.find("/>", j)
            pos = self.xml[j:k].replace('treatAsChar="1"', 'treatAsChar="0"').replace('horzRelTo="PARA"', 'horzRelTo="COLUMN"')
            self.xml = self.xml[:j] + pos + self.xml[k:]
        self.log.append(f"flow tables {len(idx)}")

    def page_break_before(self, anchor, nth=0):
        """Start the paragraph holding ``anchor`` (or the paragraph holding its table) on a new page.
        Use when only a heading line is left at the bottom of the previous page."""
        a = self._find(anchor, nth)
        t = self.xml.rfind("<hp:tbl ", 0, a)
        pp = self.xml.rfind("<hp:p ", 0, t if t > 0 and self.xml.find("</hp:tbl>", t) > a else a)
        e = self.xml.find(">", pp)
        self.xml = self.xml[:pp] + self.xml[pp:e].replace('pageBreak="0"', 'pageBreak="1"') + self.xml[e:]
        self.log.append(f"page break {anchor[:12]}")

    def text(self):
        """All visible text runs joined by spaces."""
        return " ".join(re.findall(r"<hp:t>([^<]*)</hp:t>", self.xml))

    def blanks(self):
        """Leftover placeholders (empty date, '[사용자 입력]', unticked '□ 동의'). Printed by save()."""
        hits = re.findall(r"20\d\d\s*년\s{2,}월|년\s+월\s+일|\[사용자 입력\]|□\s*동의(?!\s*하지|\s*않)", self.text())
        return hits

    def save(self, out):
        out = Path(out)
        out.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(self.path) as zin, zipfile.ZipFile(out, "w") as zout:
            for it in zin.infolist():
                data = zin.read(it.filename)
                if it.filename == self.section:
                    data = self.xml.encode("utf-8")
                zi = zipfile.ZipInfo(it.filename, date_time=it.date_time)
                zi.compress_type = it.compress_type
                zi.external_attr = it.external_attr
                zout.writestr(zi, data)
        b = self.blanks()
        print(f"{out.name}: {len(self.log)} edits" + (f"  WARNING blanks left {b}" if b else ""))
        return out
