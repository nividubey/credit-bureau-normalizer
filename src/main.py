"""
main.py -- pipeline entry point.

Usage:
    python3 src/main.py

Reads the three files in data/, parses each with its bureau-specific
parser, reconciles them into unified applicant profiles, and writes:
    output/unified_applicants.json   (full detail, including per-bureau source records)
    output/unified_applicants.csv    (flat view for analysts / BI tools)
    output/reconciliation_summary.json
    output/reconciliation_summary.md (human-readable version of the same)
"""
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import parser_bureau_a
import parser_bureau_b
import parser_bureau_c
from reconcile import reconcile

ROOT = os.path.join(os.path.dirname(__file__), "..")
DATA_DIR = os.path.join(ROOT, "data")
OUT_DIR = os.path.join(ROOT, "output")
os.makedirs(OUT_DIR, exist_ok=True)


def main():
    all_records = []
    all_parse_issues = []

    recs_a, issues_a = parser_bureau_a.parse(os.path.join(DATA_DIR, "bureau_a_creditscope.csv"))
    recs_b, issues_b = parser_bureau_b.parse(os.path.join(DATA_DIR, "bureau_b_scoresecure.json"))
    recs_c, issues_c = parser_bureau_c.parse(os.path.join(DATA_DIR, "bureau_c_nationalbureaux.xml"))

    all_records.extend(recs_a + recs_b + recs_c)
    all_parse_issues.extend(issues_a + issues_b + issues_c)

    unified, summary = reconcile(all_records)
    summary["parse_issues"] = all_parse_issues
    summary["parse_issue_count"] = len(all_parse_issues)

    # ---- write JSON (full detail) ----
    json_path = os.path.join(OUT_DIR, "unified_applicants.json")
    with open(json_path, "w") as f:
        json.dump([u.to_dict() for u in unified], f, indent=2, default=str)

    # ---- write CSV (flat, analyst-friendly) ----
    csv_path = os.path.join(OUT_DIR, "unified_applicants.csv")
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "applicant_id", "pan", "name", "dob", "gender", "phone",
            "bureaus_present", "match_confidence", "composite_score_0_100",
            "score_count", "total_accounts", "total_outstanding",
            "total_enquiries_recent", "completeness_pct", "missing_fields",
            "field_conflicts",
        ])
        for u in unified:
            w.writerow([
                u.applicant_id, u.pan, u.name, u.dob, u.gender, u.phone,
                "|".join(u.bureaus_present), u.match_confidence,
                u.composite_score_0_100, u.score_count, u.total_accounts,
                u.total_outstanding, u.total_enquiries_recent,
                u.completeness_pct, "|".join(u.missing_fields),
                json.dumps(u.field_conflicts) if u.field_conflicts else "",
            ])

    # ---- write reconciliation summary (JSON + Markdown) ----
    summary_json_path = os.path.join(OUT_DIR, "reconciliation_summary.json")
    with open(summary_json_path, "w") as f:
        json.dump(summary, f, indent=2, default=str)

    summary_md_path = os.path.join(OUT_DIR, "reconciliation_summary.md")
    with open(summary_md_path, "w") as f:
        f.write(render_markdown_summary(summary, unified))

    print(f"Parsed {len(all_records)} raw bureau records "
          f"({summary['by_bureau_input_counts']})")
    print(f"Reconciled into {summary['unified_applicants']} unified applicants")
    print(f"  - exact PAN match (multi-bureau): {summary['exact_pan_matches']}")
    print(f"  - single-source only: {summary['single_source_only']}")
    print(f"  - fuzzy name+DOB matches applied: {summary['fuzzy_matched_via_name_dob']}")
    print(f"  - parse issues logged: {summary['parse_issue_count']}")
    print(f"\nWrote:\n  {csv_path}\n  {json_path}\n  {summary_json_path}\n  {summary_md_path}")


def render_markdown_summary(summary: dict, unified: list) -> str:
    lines = []
    lines.append("# Reconciliation Summary\n")
    lines.append("## Input volumes\n")
    lines.append(f"- Total raw records across all bureaus: **{summary['total_input_records']}**")
    for bureau, count in summary["by_bureau_input_counts"].items():
        lines.append(f"  - {bureau}: {count}")
    lines.append("")
    lines.append("## Matching outcome\n")
    lines.append(f"- Unified applicant profiles produced: **{summary['unified_applicants']}**")
    lines.append(f"- Matched across 2+ bureaus (exact PAN or fuzzy): **{summary['matched_multi_bureau']}**")
    lines.append(f"- Single-source only (seen by exactly one bureau): **{summary['single_source_only']}**")
    lines.append(f"- Of the multi-bureau matches, resolved via fallback "
                 f"name+DOB matching (PAN missing/invalid on at least one side): "
                 f"**{summary['fuzzy_matched_via_name_dob']}**")
    lines.append("")
    lines.append("## Data quality\n")
    lines.append(f"- Applicants with conflicting field values across bureaus "
                 f"(e.g. name spelling, phone): **{summary['applicants_with_field_conflicts']}**")
    lines.append(f"- Applicants with no usable score from any bureau: **{summary['applicants_missing_score']}**")
    lines.append(f"- Applicants missing DOB: **{summary['applicants_missing_dob']}**")
    lines.append(f"- Applicants missing phone: **{summary['applicants_missing_phone']}**")
    lines.append(f"- Average profile completeness across core fields: **{summary['avg_completeness_pct']}%**")
    lines.append(f"- Parser-level issues logged (dupes, bad PAN, nulls, etc.): **{summary['parse_issue_count']}**")
    lines.append("")
    lines.append("## Parse-time issues\n")
    if summary["parse_issues"]:
        for issue in summary["parse_issues"]:
            lines.append(f"- `[{issue['bureau']}]` **{issue['type']}** -- {issue['detail']}")
    else:
        lines.append("- None")
    lines.append("")
    lines.append("## Applicants with field conflicts (needs review)\n")
    flagged = [u for u in unified if u.field_conflicts]
    if flagged:
        for u in flagged:
            lines.append(f"- **{u.applicant_id}** ({u.pan}): {u.field_conflicts}")
    else:
        lines.append("- None")
    lines.append("")
    lines.append("## Incomplete profiles (missing core fields)\n")
    incomplete = [u for u in unified if u.missing_fields]
    if incomplete:
        for u in incomplete:
            lines.append(f"- **{u.applicant_id}** ({u.name or 'unknown name'}, "
                         f"bureaus: {','.join(u.bureaus_present)}): missing {u.missing_fields}")
    else:
        lines.append("- None")
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    main()
