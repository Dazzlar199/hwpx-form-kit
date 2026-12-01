"""Pre-submission check. Machine-checks what is easy to miss: signature, consent boxes, dates,
applicant name, file size, character count.
Any warning should be fixed, or explained in one line in your notes.

    hwpx-precheck out/                                   # every pdf/hwpx/txt/md/zip in the folder
    hwpx-precheck out/ --limit-mb 10 --name 'Field-Name.zip'
    hwpx-precheck statement.txt --chars 4000             # character limit (chars and cp949 bytes)
    hwpx-precheck signed.pdf --sheet ./sheets            # contact sheet png to eyeball every page
    hwpx-precheck out/ --expect-name "Hong Gildong"      # name must appear in PDF text

For PDFs it also checks that every signature field has an image over it (if the marker
'(서명 또는 인)' is still there with no image nearby, that is a warning).
Exit code is 1 when there are warnings.
"""
import argparse
import re
import sys
import tempfile
import zipfile
from pathlib import Path

BLANK = [
    (re.compile(r"20\d\d\s*년\s{2,}월|년\s+월\s+일|\.\s{3,}\.\s{3,}\."), "empty date"),
    (re.compile(r"\[사용자 입력\]|TODO|TBD|○○○|OOO|홍길동"), "placeholder left"),
    (re.compile(r"□\s*동의(?!\s*하지|\s*않|\s*거부)"), "consent box not ticked"),
    (re.compile(r"\d{6}\s*-\s*[1-4]\d{6}"), "looks like a resident registration number (must not be included)"),
]
# Same rows that sign.py leaves unsigned; consent boxes on those rows are not flagged either.
SKIP = re.compile(r"대리인|보호자|법정|공동|팀\s*원|추천인|지도교사|확인자")


def text_checks(name, text, warn, pdf=False):
    for pat, what in BLANK:
        if pdf and what == "empty date":
            continue  # printed PDFs scramble glyph order, so '년 월 일' shows up alone; check dates in the hwpx
        for m in pat.finditer(text):
            ctx = text[max(0, m.start() - 15):m.end() + 5].replace("\n", " ")
            if what.startswith("consent") and SKIP.search(ctx):
                continue
            warn(f"{name}: {what} ... {ctx}")


def pdf_checks(p, warn, info, sheet=None, expect_name=None):
    import pymupdf
    from .sign import find_slots
    doc = pymupdf.open(p)
    full = ""
    for i, page in enumerate(doc):
        full += page.get_text()
        imgs = [b for b in (page.get_image_bbox(im) for im in page.get_images(full=True)) if b.is_valid]
        for mk, r, left in find_slots(page):
            if SKIP.search(left):
                continue
            near = pymupdf.Rect(r.x0 - 8, r.y0 + 2, r.x1 + 8, r.y1 - 2)  # sign.py places the image over the marker
            below = pymupdf.Rect(r.x0, r.y1, r.x1, r.y1 + 40)  # signed in the cell below a '서명 또는 날인' header
            if not any(near.intersects(b) or below.intersects(b) for b in imgs):
                warn(f"{p.name} p{i + 1}: signature field without image ... {left.strip()[-12:]} ({mk})")
    if expect_name and expect_name not in full:
        warn(f"{p.name}: applicant name not found in PDF text (ignore for image-only PDFs)")
    text_checks(p.name, full, warn, pdf=True)
    info(f"{p.name}: {len(doc)} pages")
    if sheet:
        from PIL import Image
        ims = [Image.frombytes("RGB", (pm.width, pm.height), pm.samples)
               for pm in (pg.get_pixmap(dpi=50) for pg in doc)]
        cols = min(6, len(ims))
        w, h = max(i.width for i in ims), max(i.height for i in ims)
        s = Image.new("RGB", (w * cols, h * ((len(ims) + cols - 1) // cols)), "white")
        for k, im in enumerate(ims):
            s.paste(im, ((k % cols) * w, (k // cols) * h))
        Path(sheet).mkdir(parents=True, exist_ok=True)
        out = Path(sheet) / f"sheet_{p.stem}.png"
        s.save(out)
        info(f"  contact sheet: {out}  <- open it and look for clipped tables, blank pages, signature position")


def hwpx_text(p):
    with zipfile.ZipFile(p) as z:
        xs = [z.read(n).decode("utf-8") for n in z.namelist() if n.startswith("Contents/section")]
    return " ".join(" ".join(re.findall(r"<hp:t>([^<]*)</hp:t>", x)) for x in xs)


def run_checks(paths, limit_mb=None, chars=None, name_rule=None, sheet=None, expect_name=None):
    """Returns (warnings, infos)."""
    files = []
    for s in paths:
        p = Path(s)
        files += sorted(f for f in p.rglob("*") if f.is_file() and not f.name.startswith(".")) if p.is_dir() else [p]
    warns, infos = [], []
    for f in files:
        mb = f.stat().st_size / 1e6
        if limit_mb and mb > limit_mb:
            warns.append(f"{f.name}: {mb:.1f}MB > {limit_mb}MB")
        ext = f.suffix.lower()
        if ext == ".pdf":
            pdf_checks(f, warns.append, infos.append, sheet, expect_name)
        elif ext == ".hwpx":
            text_checks(f.name, hwpx_text(f), warns.append)
            infos.append(f"{f.name}: hwpx (also check the printed PDF)")
        elif ext in (".txt", ".md"):
            t = f.read_text(encoding="utf-8")
            try:
                cp = len(t.encode("cp949"))
            except UnicodeEncodeError as e:
                cp = None
                warns.append(f"{f.name}: '{t[e.start]}' is not in cp949 (web forms may break or reject it)")
            nospace = len(re.sub(r"\s", "", t))
            infos.append(f"{f.name}: {len(t)} chars (with spaces) / {nospace} without / cp949 {cp} bytes")
            if chars and (len(t) > chars or (cp or 0) > chars):
                warns.append(f"{f.name}: limit {chars} - over it if the site counts bytes ({cp})" if len(t) <= chars
                             else f"{f.name}: {len(t)} chars > {chars}")
            text_checks(f.name, t, warns.append)
        elif ext == ".zip":
            with zipfile.ZipFile(f) as z:
                infos.append(f"{f.name}: {mb:.1f}MB, {len(z.namelist())} files - {', '.join(z.namelist()[:6])}")
        else:
            infos.append(f"{f.name}: {mb:.1f}MB")
    if name_rule:
        infos.append(f"file name rule: {name_rule}  <- compare with the names above")
    return warns, infos


def main(argv=None):
    ap = argparse.ArgumentParser(description="Pre-submission checks for filled forms.")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--limit-mb", type=float, help="max size per file")
    ap.add_argument("--chars", type=int, help="max characters for txt/md (cp949 bytes are checked too)")
    ap.add_argument("--name", help="file naming rule from the call for entries (printed only)")
    ap.add_argument("--sheet", nargs="?", const=tempfile.gettempdir(), help="folder for contact sheet png")
    ap.add_argument("--expect-name", help="applicant name that must appear in PDF text")
    ap.add_argument("--applicant", help="applicant YAML; its name is used as --expect-name")
    a = ap.parse_args(argv)
    expect = a.expect_name
    if not expect and a.applicant:
        from .applicant import load_applicant
        expect = load_applicant(a.applicant).name
    warns, infos = run_checks(a.paths, a.limit_mb, a.chars, a.name, a.sheet, expect)
    print("\n".join(infos))
    print(f"\nWARNINGS {len(warns)}" if warns else "\nno warnings")
    print("\n".join("! " + w for w in warns))
    sys.exit(1 if warns else 0)


if __name__ == "__main__":
    main()
