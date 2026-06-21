"""
schema.py

Defines the COMMON INTERMEDIATE RECORD that every bureau-specific parser
must produce, plus the shared normalisation helpers (PAN, phone, date)
used so that matching logic later doesn't have to know anything about
where a field came from.

Design note: parsers do NOT drop or "fix" bad data -- they normalise
formatting (case, separators) but preserve whatever the bureau actually
sent, including nulls and invalid-looking values. Validity flags are
attached instead of silently discarding rows, because in a risk context
silently dropping an applicant is worse than flagging them as suspect.
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field, asdict
from typing import Optional

PAN_REGEX = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")


def normalize_pan(raw: Optional[str]) -> tuple[Optional[str], bool]:
    """Returns (normalized_pan, is_valid_format). Upper-cases and strips
    whitespace but does not invent or correct characters."""
    if not raw:
        return None, False
    cleaned = raw.strip().upper()
    return cleaned, bool(PAN_REGEX.match(cleaned))


def normalize_phone(raw: Optional[str]) -> Optional[str]:
    """Reduces any bureau's phone formatting down to the bare 10-digit
    Indian mobile number (drops +91, spaces, hyphens, parentheses).
    Returns None if fewer than 10 digits remain (can't be a valid mobile)."""
    if not raw:
        return None
    digits = re.sub(r"\D", "", raw)
    if len(digits) >= 10:
        return digits[-10:]
    return None


def normalize_name(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    return re.sub(r"\s+", " ", raw.strip()).title()


def normalize_dob(raw: Optional[str], fmt: str) -> Optional[str]:
    """fmt is one of 'dmy_dash' (DD-MM-YYYY), 'iso' (YYYY-MM-DD),
    'mdy_slash' (MM/DD/YYYY). Always returns ISO YYYY-MM-DD or None."""
    if not raw:
        return None
    raw = raw.strip()
    try:
        if fmt == "dmy_dash":
            d, m, y = raw.split("-")
        elif fmt == "mdy_slash":
            m, d, y = raw.split("/")
        elif fmt == "iso":
            return raw  # already YYYY-MM-DD
        else:
            return None
        return f"{y}-{int(m):02d}-{int(d):02d}"
    except (ValueError, AttributeError):
        return None  # malformed date -- preserve as missing, don't guess


@dataclass
class BureauRecord:
    """One applicant record as furnished by ONE bureau, after format
    parsing but before cross-bureau reconciliation."""
    source_bureau: str
    bureau_record_id: str          # row/record identifier within the source file, for traceability
    pan_raw: Optional[str]
    pan: Optional[str]             # normalized (upper, stripped)
    pan_valid_format: bool
    name: Optional[str]
    dob: Optional[str]             # ISO format or None
    phone: Optional[str]           # normalized 10-digit or None
    gender: Optional[str]
    score_raw: Optional[float]
    score_scale_min: int
    score_scale_max: int
    score_normalized: Optional[float]   # rescaled to 0-100 for cross-bureau comparison
    num_accounts: Optional[int]
    total_outstanding: Optional[float]
    enquiries_recent: Optional[int]
    report_date: Optional[str]
    raw_payload: dict = field(default_factory=dict)  # original record, for audit/debug

    def to_dict(self):
        return asdict(self)


def rescale_score(raw_score: Optional[float], lo: int, hi: int) -> Optional[float]:
    """Min-max rescale a bureau-specific score onto a common 0-100 band so
    scores from different bureaus are comparable. Not a substitute for a
    real score-mapping table from a credit risk team -- see README."""
    if raw_score is None:
        return None
    try:
        raw_score = float(raw_score)
    except (TypeError, ValueError):
        return None
    pct = (raw_score - lo) / (hi - lo) * 100
    return round(max(0.0, min(100.0, pct)), 2)
