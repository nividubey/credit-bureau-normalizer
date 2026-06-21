"""
reconcile.py

Matches BureauRecord objects (one per bureau per applicant) into a single
UnifiedApplicant per real-world person, then computes data completeness
and a reconciliation summary.

Matching strategy (in priority order):
  1. Exact match on normalized, valid-format PAN. PAN is the only field
     bureaus all claim to report on the *same* underlying identity scheme
     (India's permanent account number), so it's the highest-trust key.
  2. Fallback fuzzy match on (normalized name, DOB) when PAN is missing or
     invalid on one side. This is needed because real bureau files do
     contain malformed PANs (see Bureau A's IJZPJ999 case) and we don't
     want to silently create a duplicate "ghost" applicant just because
     one bureau botched the PAN field.
  3. Anything left over becomes a single-source profile -- not an error,
     just an applicant only one bureau has ever seen.

This is intentionally a relatively simple, explainable matching strategy
(no probabilistic record linkage / weighted scoring library) -- see the
README for why, and what I'd reach for at higher volume.
"""
from dataclasses import dataclass, field
from typing import Optional
from schema import BureauRecord, normalize_name


@dataclass
class UnifiedApplicant:
    applicant_id: str
    pan: Optional[str]
    name: Optional[str]
    dob: Optional[str]
    gender: Optional[str]
    phone: Optional[str]
    match_confidence: str           # "exact_pan" | "fuzzy_name_dob" | "single_source"
    bureaus_present: list = field(default_factory=list)
    bureau_records: list = field(default_factory=list)   # raw BureauRecord.to_dict()
    composite_score_0_100: Optional[float] = None
    score_count: int = 0
    total_accounts: Optional[int] = None
    total_outstanding: Optional[float] = None
    total_enquiries_recent: Optional[int] = None
    missing_fields: list = field(default_factory=list)
    completeness_pct: float = 0.0
    field_conflicts: list = field(default_factory=list)   # e.g. differing names/DOBs across bureaus

    def to_dict(self):
        d = self.__dict__.copy()
        return d


CORE_FIELDS = ["pan", "name", "dob", "gender", "phone"]


def _best_value(records: list[BureauRecord], field_name: str):
    """First non-null value across records, preferring the bureau with the
    most complete record overall (simple heuristic: order of arrival,
    since callers pass records in a stable, deliberate bureau order)."""
    for r in records:
        val = getattr(r, field_name)
        if val:
            return val
    return None


def _detect_conflicts(records: list[BureauRecord], field_name: str) -> list[str]:
    values = {getattr(r, field_name) for r in records if getattr(r, field_name)}
    if len(values) > 1:
        return sorted(values)
    return []


def reconcile(all_records: list[BureauRecord]) -> tuple[list[UnifiedApplicant], dict]:
    # Step 1: group by valid PAN
    by_pan: dict[str, list[BureauRecord]] = {}
    unmatched: list[BureauRecord] = []

    for rec in all_records:
        if rec.pan and rec.pan_valid_format:
            by_pan.setdefault(rec.pan, []).append(rec)
        else:
            unmatched.append(rec)

    # Step 2: fuzzy-match the unmatched (bad/missing PAN) records onto
    # existing PAN groups using (name, dob), or group amongst themselves.
    fuzzy_key_to_pan: dict[tuple, str] = {}
    for pan, recs in by_pan.items():
        for r in recs:
            key = (normalize_name(r.name), r.dob)
            if key[0] and key[1]:
                fuzzy_key_to_pan[key] = pan

    still_unmatched: list[BureauRecord] = []
    fuzzy_matched_count = 0
    for rec in unmatched:
        key = (normalize_name(rec.name), rec.dob)
        if key[0] and key[1] and key in fuzzy_key_to_pan:
            target_pan = fuzzy_key_to_pan[key]
            by_pan[target_pan].append(rec)
            fuzzy_matched_count += 1
        else:
            still_unmatched.append(rec)

    # Step 3: group the remaining truly-orphaned records amongst themselves
    # by (name, dob), so two bureaus that BOTH botched the PAN for the same
    # person still end up as one applicant rather than two ghosts.
    orphan_groups: dict[tuple, list[BureauRecord]] = {}
    no_key_records: list[BureauRecord] = []
    for rec in still_unmatched:
        key = (normalize_name(rec.name), rec.dob)
        if key[0] and key[1]:
            orphan_groups.setdefault(key, []).append(rec)
        else:
            no_key_records.append(rec)

    # Step 4: build UnifiedApplicant objects
    unified: list[UnifiedApplicant] = []
    counter = 1

    def build(records: list[BureauRecord], confidence: str) -> UnifiedApplicant:
        nonlocal counter
        aid = f"APP{counter:04d}"
        counter += 1

        pan = _best_value(records, "pan")
        name = _best_value(records, "name")
        dob = _best_value(records, "dob")
        gender = _best_value(records, "gender")
        phone = _best_value(records, "phone")

        scores = [r.score_normalized for r in records if r.score_normalized is not None]
        composite = round(sum(scores) / len(scores), 2) if scores else None

        accounts = [r.num_accounts for r in records if r.num_accounts is not None]
        outstanding = [r.total_outstanding for r in records if r.total_outstanding is not None]
        enquiries = [r.enquiries_recent for r in records if r.enquiries_recent is not None]

        conflicts = []
        for f in ["name", "dob", "phone"]:
            c = _detect_conflicts(records, f)
            if c:
                conflicts.append({"field": f, "values": c})

        u = UnifiedApplicant(
            applicant_id=aid,
            pan=pan,
            name=name,
            dob=dob,
            gender=gender,
            phone=phone,
            match_confidence=confidence if len(records) > 1 else "single_source",
            bureaus_present=sorted({r.source_bureau for r in records}),
            bureau_records=[r.to_dict() for r in records],
            composite_score_0_100=composite,
            score_count=len(scores),
            total_accounts=max(accounts) if accounts else None,   # max, not sum: bureaus often overlap on same tradelines
            total_outstanding=max(outstanding) if outstanding else None,
            total_enquiries_recent=max(enquiries) if enquiries else None,
            field_conflicts=conflicts,
        )

        missing = [f for f in CORE_FIELDS if not getattr(u, f)]
        if u.composite_score_0_100 is None:
            missing.append("score")
        u.missing_fields = missing
        tracked_fields = CORE_FIELDS + ["score"]
        u.completeness_pct = round(100 * (len(tracked_fields) - len(missing)) / len(tracked_fields), 1)

        return u

    for pan, records in by_pan.items():
        confidence = "exact_pan"
        if any(not r.pan_valid_format for r in records) or any(r.pan != pan for r in records):
            confidence = "fuzzy_name_dob"  # this PAN group includes a record that arrived via fallback matching
        unified.append(build(records, confidence))

    for key, records in orphan_groups.items():
        unified.append(build(records, "fuzzy_name_dob"))

    for rec in no_key_records:
        unified.append(build([rec], "single_source"))

    # Step 5: reconciliation summary stats
    summary = {
        "total_input_records": len(all_records),
        "by_bureau_input_counts": _count_by_bureau(all_records),
        "unified_applicants": len(unified),
        "matched_multi_bureau": sum(1 for u in unified if len(u.bureaus_present) > 1),
        "single_source_only": sum(1 for u in unified if len(u.bureaus_present) == 1),
        "fuzzy_matched_via_name_dob": fuzzy_matched_count,
        "exact_pan_matches": sum(1 for u in unified if u.match_confidence == "exact_pan"),
        "applicants_with_field_conflicts": sum(1 for u in unified if u.field_conflicts),
        "applicants_missing_score": sum(1 for u in unified if u.composite_score_0_100 is None),
        "applicants_missing_dob": sum(1 for u in unified if not u.dob),
        "applicants_missing_phone": sum(1 for u in unified if not u.phone),
        "avg_completeness_pct": round(sum(u.completeness_pct for u in unified) / len(unified), 1) if unified else 0,
    }

    return unified, summary


def _count_by_bureau(records: list[BureauRecord]) -> dict:
    out: dict[str, int] = {}
    for r in records:
        out[r.source_bureau] = out.get(r.source_bureau, 0) + 1
    return out
