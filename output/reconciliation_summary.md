# Reconciliation Summary

## Input volumes

- Total raw records across all bureaus: **26**
  - CreditScope: 9
  - ScoreSecure: 9
  - NationalBureauX: 8

## Matching outcome

- Unified applicant profiles produced: **15**
- Matched across 2+ bureaus (exact PAN or fuzzy): **9**
- Single-source only (seen by exactly one bureau): **6**
- Of the multi-bureau matches, resolved via fallback name+DOB matching (PAN missing/invalid on at least one side): **1**

## Data quality

- Applicants with conflicting field values across bureaus (e.g. name spelling, phone): **0**
- Applicants with no usable score from any bureau: **0**
- Applicants missing DOB: **1**
- Applicants missing phone: **0**
- Average profile completeness across core fields: **95.5%**
- Parser-level issues logged (dupes, bad PAN, nulls, etc.): **5**

## Parse-time issues

- `[CreditScope]` **duplicate_row** -- PAN EFZPS7890L appears more than once; row 5 supersedes earlier row 4
- `[CreditScope]` **invalid_pan_format** -- row 9: PAN 'IJZPJ999' does not match standard PAN format
- `[ScoreSecure]` **null_score** -- record 4 (PAN GHZPR6789N): credit_score is null (thin file)
- `[ScoreSecure]` **missing_dob** -- record 6 (PAN KLZPB2345R): no date_of_birth furnished
- `[NationalBureauX]` **missing_phone** -- record 4 (PAN IJZPJ4567P): Telephone blank or unusable

## Applicants with field conflicts (needs review)

- None

## Incomplete profiles (missing core fields)

- **APP0009** (Nikhil Bansal, bureaus: ScoreSecure): missing ['dob']
- **APP0013** (Anjali Desai, bureaus: NationalBureauX): missing ['gender']
- **APP0014** (Divya Menon, bureaus: NationalBureauX): missing ['gender']
- **APP0015** (Suresh Pillai, bureaus: NationalBureauX): missing ['gender']
