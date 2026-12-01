"""End-to-end demo with made-up data: build a sample form, fill it, check it, sign a stand-in PDF.

    python examples/demo.py            # writes into examples/out/

Steps that need Hancom Office (printing the hwpx to PDF) are replaced by a PDF drawn with PyMuPDF.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from hwpx_form_kit import Doc, load_applicant, today  # noqa: E402
from hwpx_form_kit.precheck import run_checks  # noqa: E402
from hwpx_form_kit.sample import make_sample_hwpx  # noqa: E402

OUT = HERE / "out"
OUT.mkdir(exist_ok=True)

# 1) applicant values come from a YAML file, never from the script
A = load_applicant(HERE.parent / "applicant.example.yaml")

# 2) a blank sample form (stand-in for the form you downloaded)
form = make_sample_hwpx(OUT / "sample_form.hwpx")
print("blank form warnings:", len(run_checks([form])[0]))

# 3) fill it
d = Doc(form)
anchor = "<hp:t>성  명</hp:t>"
for row, value in enumerate([A.name, A.birth(), A.phone, A.email, A.address]):
    d.cell(anchor, 1, row, [value])
d.check("동의")
d.sub("<hp:t>2026년    월    일</hp:t>", f"<hp:t>{today()}</hp:t>")
d.flow_tables()
filled = d.save(OUT / "filled_form.hwpx")
warns, _ = run_checks([filled])
print("filled form warnings:", warns or 0, "(the example name is a placeholder, so it is flagged on purpose)")

# 4) sign a stand-in for the printed PDF (requires: pip install pymupdf pillow)
try:
    import pymupdf
    from PIL import Image, ImageDraw
except ImportError:
    sys.exit("pymupdf/pillow not installed - skipping the PDF part")
from hwpx_form_kit.sign import sign_pdf  # noqa: E402

sig = OUT / "fake_signature.png"
im = Image.new("RGBA", (244, 104), (0, 0, 0, 0))
ImageDraw.Draw(im).line([(10 + i * 8, 52 + (25 if i % 2 else -25)) for i in range(29)], fill=(20, 20, 120, 255), width=5)
im.save(sig)

pdf = pymupdf.open()
pg = pdf.new_page()
pg.insert_text((72, 100), "참가 신청서 (예시)", fontname="korea", fontsize=16)
pg.insert_text((72, 160), f"신청인  {A.name}        (서명 또는 인)", fontname="korea", fontsize=11)
pdf.save(OUT / "print.pdf")

print("\n".join(sign_pdf(OUT / "print.pdf", OUT / "signed.pdf", sig)))
print("signed PDF warnings:", run_checks([OUT / "signed.pdf"], expect_name=A.name)[0] or 0, "(placeholder name again; no signature warning)")
