"""
parser_bureau_a.py -- "CreditScope" bureau, CSV format, score range 300-900.

Quirks handled:
  - DOB is DD-MM-YYYY
  - Phone is bare 10-digit, no country code
  - File can contain duplicate rows for the same PAN (re-pulls on the same
    day). We keep the LAST occurrence and log the earlier one as a
    duplicate, on the assumption the most recent pull is freshest.
  - PAN field is not always a well-formed PAN (free text in some legacy
    accounts) -- we flag rather than reject.
"""
import csv
from schema import BureauRecord, normalize_pan, normalize_phone, normalize_name, normalize_dob, rescale_score

SCALE_MIN, SCALE_MAX = 300, 900


def parse(path: str) -> tuple[list[BureauRecord], list[dict]]:
    """Returns (records, parse_issues). parse_issues is a list of dicts
    describing rows that needed special handling (dupes, bad PAN, etc.)
    for the reconciliation report."""
    records: list[BureauRecord] = []
    issues: list[dict] = []
    seen_pan_rownum: dict[str, int] = {}

    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    for i, row in enumerate(rows):
        pan_raw = row["PAN"]
        pan_norm, pan_valid = normalize_pan(pan_raw)

        if pan_norm and pan_norm in seen_pan_rownum:
            issues.append({
                "bureau": "CreditScope", "type": "duplicate_row",
                "detail": f"PAN {pan_norm} appears more than once; row {i} supersedes "
                          f"earlier row {seen_pan_rownum[pan_norm]}",
            })
        if pan_norm:
            seen_pan_rownum[pan_norm] = i

        if not pan_valid:
            issues.append({
                "bureau": "CreditScope", "type": "invalid_pan_format",
                "detail": f"row {i}: PAN '{pan_raw}' does not match standard PAN format",
            })

        score_raw = float(row["Score"]) if row["Score"] not in (None, "", "NA") else None

        rec = BureauRecord(
            source_bureau="CreditScope",
            bureau_record_id=f"creditscope_row_{i}",
            pan_raw=pan_raw,
            pan=pan_norm,
            pan_valid_format=pan_valid,
            name=normalize_name(row["FullName"]),
            dob=normalize_dob(row["DOB"], fmt="dmy_dash"),
            phone=normalize_phone(row["MobileNo"]),
            gender=row.get("Gender") or None,
            score_raw=score_raw,
            score_scale_min=SCALE_MIN,
            score_scale_max=SCALE_MAX,
            score_normalized=rescale_score(score_raw, SCALE_MIN, SCALE_MAX),
            num_accounts=int(row["NumActiveLoans"]) if row.get("NumActiveLoans") else None,
            total_outstanding=float(row["TotalOutstandingINR"]) if row.get("TotalOutstandingINR") else None,
            enquiries_recent=int(row["Enquiries90Days"]) if row.get("Enquiries90Days") else None,
            report_date=normalize_dob(row["ReportDate"], fmt="dmy_dash"),
            raw_payload=row,
        )
        records.append(rec)

    # Drop earlier duplicate rows, keep latest, but the issue log above
    # already records that this happened.
    deduped: dict[str, BureauRecord] = {}
    no_pan_records = []
    for rec in records:
        if rec.pan:
            deduped[rec.pan] = rec  # last write wins
        else:
            no_pan_records.append(rec)

    final_records = list(deduped.values()) + no_pan_records
    return final_records, issues
