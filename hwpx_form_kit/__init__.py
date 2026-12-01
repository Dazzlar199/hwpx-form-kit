"""Fill Korean HWPX forms without Hancom's save feature, sign the printed PDF, and pre-check before submitting."""
from .applicant import Applicant, load_applicant, today
from .hwpx import Doc

__all__ = ["Applicant", "Doc", "load_applicant", "today"]
__version__ = "0.1.0"
