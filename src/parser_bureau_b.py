"""
parser_bureau_b.py -- "ScoreSecure" bureau, JSON format, score range 1-999.

Quirks handled:
  - Name is split into first/last, needs joining
  - DOB already ISO, but can be entirely absent (None) on thin files
  - Phone comes with +91 country code and hyphens
  - credit_score can be null (thin file / no scoreable history) -- this is
    a legitimate state, not a parse error, so it's preserved as None
    rather than coerced to 0.
"""
import json
from schema import BureauRecord, normalize_pan, normalize_phone, normalize_name, normalize_dob, rescale_score

SCALE_MIN, SCALE_MAX = 1, 999


def parse(path: str) -> tuple[list[BureauRecord], list[dict]]:
    records: list[BureauRecord] = []
    issues: list[dict] = []

    with open(path) as f:
        payload = json.load(f)

    for i, row in enumerate(payload.get("records", [])):
        customer = row.get("customer", {})
        credit = row.get("credit_info", {})

        pan_raw = customer.get("pan_number")
        pan_norm, pan_valid = normalize_pan(pan_raw)
        if not pan_valid:
            issues.append({
                "bureau": "ScoreSecure", "type": "invalid_pan_format",
                "detail": f"record {i}: PAN '{pan_raw}' does not match standard PAN format",
            })

        full_name = " ".join(filter(None, [customer.get("name", {}).get("first"),
                                            customer.get("name", {}).get("last")])) or None

        dob = customer.get("date_of_birth")
        if not dob:
            issues.append({
                "bureau": "ScoreSecure", "type": "missing_dob",
                "detail": f"record {i} (PAN {pan_norm}): no date_of_birth furnished",
            })

        score_raw = credit.get("credit_score")
        if score_raw is None:
            issues.append({
                "bureau": "ScoreSecure", "type": "null_score",
                "detail": f"record {i} (PAN {pan_norm}): credit_score is null (thin file)",
            })

        rec = BureauRecord(
            source_bureau="ScoreSecure",
            bureau_record_id=f"scoresecure_rec_{i}",
            pan_raw=pan_raw,
            pan=pan_norm,
            pan_valid_format=pan_valid,
            name=normalize_name(full_name),
            dob=normalize_dob(dob, fmt="iso") if dob else None,
            phone=normalize_phone(customer.get("contact", {}).get("phone")),
            gender=customer.get("gender_code"),
            score_raw=score_raw,
            score_scale_min=SCALE_MIN,
            score_scale_max=SCALE_MAX,
            score_normalized=rescale_score(score_raw, SCALE_MIN, SCALE_MAX),
            num_accounts=credit.get("active_tradelines"),
            total_outstanding=credit.get("outstanding_balance"),
            enquiries_recent=None,  # ScoreSecure simply doesn't furnish this field
            report_date=credit.get("last_updated"),
            raw_payload=row,
        )
        records.append(rec)

    return records, issues
