"""Put a signature image into the signature fields of a printed PDF form.

Markers such as '(서명 또는 인)' are erased and the signature is placed in the same spot so it lines up.
Rows for a legal guardian, proxy, co-applicant or team member are left empty.
Prints the pages that were signed.

    hwpx-sign print.pdf signed.pdf --sig signature.png                # every page with a field
    hwpx-sign print.pdf signed.pdf --sig signature.png --only-signed  # keep only pages with a field
    hwpx-sign print.pdf signed.pdf --sig signature.png --h 24 --dy -3 # smaller / higher if it overlaps
"""
import argparse
import re
from pathlib import Path

import pymupdf

# Hancom's printed PDFs often emit brackets as separate glyphs, so markers are searched without
# brackets and the erase box is widened to cover them.
MARKERS = ["서명 또는 인", "서명 또는 확인", "인 또는 서명", "서명또는인", "서명 또는 날인", "서명/인", "인/서명", "(서명)", "(인)", "(날인)"]
PAD = 7  # bracket width in pt
# Only the applicant's own row is signed; these rows are skipped.
SKIP = re.compile(r"대리인|보호자|법정|공동|팀\s*원|추천인|지도교사|확인자")


def label_left(page, r):
    """Text on the same line to the left of a field (tells whose signature it is)."""
    clip = pymupdf.Rect(0, r.y0 - 2, r.x0, r.y1 + 2)
    # Hancom printouts sometimes encode spaces as '$'.
    return page.get_text("text", clip=clip).replace("\n", " ").replace("$", " ")


def _search(page, text):
    """Character-level search. ``search_for`` can return nothing or wrong boxes on Hancom printouts,
    so glyph boxes from ``rawdict`` are joined line by line and matched boxes are merged."""
    out = []
    for b in page.get_text("rawdict")["blocks"]:
        for ln in b.get("lines", []):
            chars = [c for s in ln["spans"] for c in s["chars"]]
            s = "".join(c["c"] for c in chars)
            i = s.find(text)
            while i >= 0:
                r = pymupdf.Rect(chars[i]["bbox"])
                for c in chars[i:i + len(text)]:
                    r |= pymupdf.Rect(c["bbox"])
                out.append(r)
                i = s.find(text, i + 1)
    return out


def find_slots(page):
    """List of (marker, rect, text_to_the_left). Also used by precheck."""
    seen, slots = [], []
    for mk in MARKERS:
        merged = []  # one match may come back as several boxes; merge boxes on the same line that touch
        for r in sorted(_search(page, mk), key=lambda r: (round(r.y0), r.x0)):
            if merged and abs(merged[-1].y0 - r.y0) < 3 and r.x0 - merged[-1].x1 < 8:
                merged[-1] |= r
            else:
                merged.append(pymupdf.Rect(r))
        for r in merged:
            if any(r.intersects(s) for s in seen):
                continue  # '(서명)' found again inside '(서명 또는 인)'
            seen.append(r)
            slots.append((mk, r, label_left(page, r)))
    # '(인)' / '(서명)' may be printed as three separate words '(' '인' ')': look for that pattern.
    words = page.get_text("words")
    for w in words:
        if w[4] not in ("인", "서명"):
            continue
        r = pymupdf.Rect(w[:4])
        lp = any(v[4] == "(" and abs(v[1] - r.y0) < 3 and abs(r.x0 - v[2]) < 2 for v in words)
        rp = any(v[4] == ")" and abs(v[1] - r.y0) < 3 and abs(v[0] - r.x1) < 2 for v in words)
        if lp and rp and not any(r.intersects(s) for s in seen):
            seen.append(r)
            slots.append((w[4], r, label_left(page, r)))
    return slots


def sign_pdf(src, out, sig, only_signed=False, h=30, dy=0):
    """Sign ``src`` into ``out`` with the image ``sig``. Returns a list of report lines."""
    doc = pymupdf.open(src)
    w, hh = pymupdf.open(sig)[0].rect.br
    pages = [i for i, p in enumerate(doc) if find_slots(p)]
    assert pages, "no signature field found - add the form's marker to MARKERS"
    if only_signed:
        target = pymupdf.open()
        for i in pages:
            target.insert_pdf(doc, from_page=i, to_page=i)
        idx = list(range(len(pages)))
    else:
        target, idx = doc, pages
    report = []
    for k, i in zip(idx, pages):
        page = target[k]
        for mk, r, left in find_slots(page):
            if SKIP.search(left):
                report.append(f"p{i + 1} skipped ({left.strip()[:12]})")
                continue
            pad = 0 if mk.startswith("(") else PAD
            box = pymupdf.Rect(r.x0 - pad, r.y0, r.x1 + pad, r.y1)
            page.add_redact_annot(box, fill=(1, 1, 1))
            page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE)
            cy = (box.y0 + box.y1) / 2 + dy
            page.insert_image(pymupdf.Rect(box.x0, cy - h / 2, box.x0 + h * w / hh, cy + h / 2),
                              filename=str(sig), overlay=True)
            report.append(f"p{i + 1} signed {mk}")
    target.save(str(out), garbage=3, deflate=True)
    report.insert(0, f"{Path(out).name} {len(target)} pages")
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description="Place a signature image on PDF signature fields.")
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--sig", help="transparent PNG signature (default: 'signature' in the applicant file)")
    ap.add_argument("--applicant", help="applicant YAML (default: $HWPX_APPLICANT or ./applicant.yaml)")
    ap.add_argument("--only-signed", action="store_true", help="keep only pages with a signature field")
    ap.add_argument("--h", type=float, default=30, help="signature height in pt (24 if it overlaps)")
    ap.add_argument("--dy", type=float, default=0, help="vertical offset in pt (-3 = up)")
    a = ap.parse_args(argv)
    sig = a.sig
    if not sig:
        from .applicant import load_applicant
        sig = load_applicant(a.applicant).signature
    assert sig and Path(sig).exists(), "signature image not found - pass --sig"
    print("\n".join(sign_pdf(a.src, a.out, sig, a.only_signed, a.h, a.dy)))


if __name__ == "__main__":
    main()
