"""Applicant values (name, birth date, phone, email, address, sex, organisation, signature image)
read at run time from a small YAML file, so personal data never ends up in scripts or output folders.

    from hwpx_form_kit import load_applicant, today
    A = load_applicant("applicant.yaml")        # or $HWPX_APPLICANT, or ./applicant.yaml
    A.name, A.phone, A.email, A.address, A.sex, A.org, A.birth("{y}. {m}. {d}."), today()

Keep resident registration numbers and bank accounts out of this file and out of forms:
leave those fields for the applicant to fill in by hand.

The file is a flat ``key: value`` mapping (see applicant.example.yaml). PyYAML is used when installed;
otherwise a minimal built-in parser handles the flat form.
"""
import datetime
import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_PATH = "applicant.yaml"
FIELDS = ("name", "birth", "phone", "email", "address", "sex", "org", "signature")


def _parse_flat(text):
    out = {}
    for raw in text.splitlines():
        line = raw.split(" #", 1)[0].rstrip()
        if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
            v = v[1:-1]
        out[k.strip()] = v
    return out


def _read(path):
    text = Path(path).read_text(encoding="utf-8")
    try:
        import yaml
    except ImportError:
        return _parse_flat(text)
    data = yaml.safe_load(text) or {}
    return {k: ("" if v is None else str(v)) for k, v in data.items()}


@dataclass
class Applicant:
    name: str
    birth_date: str = ""   # YYYY-MM-DD
    phone: str = ""
    email: str = ""
    address: str = ""
    sex: str = ""
    org: str = ""
    signature: str = ""    # path to a transparent PNG signature

    def birth(self, fmt="{y}. {m}. {d}."):
        y, m, d = self.birth_date.split("-")
        return fmt.format(y=y, m=m, d=d)


def load_applicant(path=None):
    """Load an Applicant from ``path``, ``$HWPX_APPLICANT`` or ``./applicant.yaml``.
    A relative ``signature`` path is resolved against the YAML file's folder."""
    p = Path(path or os.environ.get("HWPX_APPLICANT") or DEFAULT_PATH)
    d = _read(p)
    assert d.get("name"), f"{p}: 'name' is required"
    sig = d.get("signature", "")
    if sig and not Path(sig).is_absolute():
        sig = str((p.parent / sig).resolve())
    return Applicant(
        name=d["name"],
        birth_date=str(d.get("birth", "")),
        phone=d.get("phone", ""),
        email=d.get("email", ""),
        address=d.get("address", ""),
        sex=d.get("sex", ""),
        org=d.get("org", ""),
        signature=sig,
    )


def today(fmt="{y}년 {m}월 {d}일"):
    """Date for form date fields. Re-run on the day you submit so the form is not back-dated."""
    t = datetime.date.today()
    return fmt.format(y=t.year, m=t.month, d=t.day)
