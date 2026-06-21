"""
parser_bureau_c.py -- "NationalBureauX" bureau, XML format, score range 280-850.

Quirks handled:
  - TaxID (PAN) furnished lower-case
  - DOB is MM/DD/YYYY (US-style export from a legacy mainframe job)
  - Telephone can be an empty string (not missing element, just blank)
  - Single "Name" field (not split first/last) -- different shape to
    every other bureau
"""
import xml.etree.ElementTree as ET
from schema import BureauRecord, normalize_pan, normalize_phone, normalize_name, normalize_dob, rescale_score

SCALE_MIN, SCALE_MAX = 280, 850


def _text(node, tag):
    el = node.find(tag)
    return el.text.strip() if el is not None and el.text else None


def parse(path: str) -> tuple[list[BureauRecord], list[dict]]:
    records: list[BureauRecord] = []
    issues: list[dict] = []

    tree = ET.parse(path)
    root = tree.getroot()
    record_nodes = root.find("Records").findall("Record")

    for i, node in enumerate(record_nodes):
        pan_raw = _text(node, "TaxID")
        pan_norm, pan_valid = normalize_pan(pan_raw)
        if not pan_valid:
            issues.append({
                "bureau": "NationalBureauX", "type": "invalid_pan_format",
                "detail": f"record {i}: TaxID '{pan_raw}' does not match standard PAN format",
            })

        phone_raw = _text(node, "Telephone")
        phone_norm = normalize_phone(phone_raw)
        if not phone_norm:
            issues.append({
                "bureau": "NationalBureauX", "type": "missing_phone",
                "detail": f"record {i} (PAN {pan_norm}): Telephone blank or unusable",
            })

        score_text = _text(node, "RiskScore")
        score_raw = float(score_text) if score_text else None

        rec = BureauRecord(
            source_bureau="NationalBureauX",
            bureau_record_id=f"nbx_record_{i}",
            pan_raw=pan_raw,
            pan=pan_norm,
            pan_valid_format=pan_valid,
            name=normalize_name(_text(node, "Name")),
            dob=normalize_dob(_text(node, "DateOfBirth"), fmt="mdy_slash"),
            phone=phone_norm,
            gender=None,  # NationalBureauX doesn't furnish gender at all
            score_raw=score_raw,
            score_scale_min=SCALE_MIN,
            score_scale_max=SCALE_MAX,
            score_normalized=rescale_score(score_raw, SCALE_MIN, SCALE_MAX),
            num_accounts=int(_text(node, "AccountsCount")) if _text(node, "AccountsCount") else None,
            total_outstanding=float(_text(node, "TotalDebt")) if _text(node, "TotalDebt") else None,
            enquiries_recent=int(_text(node, "InquiryCount6M")) if _text(node, "InquiryCount6M") else None,
            report_date=None,  # only a file-level AsOfDate exists, not per-record
            raw_payload={child.tag: child.text for child in node},
        )
        records.append(rec)

    return records, issues
