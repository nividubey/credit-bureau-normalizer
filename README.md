# Credit Bureau Normalizer

A normalization layer that transforms credit reports from multiple bureaus into a single, clean, and consistent applicant profile.

Built as part of a fintech assignment to solve the problem of dealing with inconsistent data formats from different credit bureaus.

## Features

- Parses three different credit bureau formats (A, B, and C)
- Normalizes data into a unified applicant profile
- Handles different scoring ranges and field mappings
- Generates a reconciliation summary
- Clean, modular Python codebase

## Project Structure

```
credit-bureau-normalizer/
├── data/                    # Raw bureau files (synthetic)
├── output/                  # Generated unified profiles + summary
├── scripts/                 # Utility scripts
├── src/
│   ├── parsers/             # Individual bureau parsers
│   ├── schema.py            # Unified data schema
│   ├── reconcile.py         # Reconciliation logic
│   └── main.py
├── tests/
├── README.md
└── requirements.txt
```

## How to Run

1. Clone the repository:
   ```bash
   git clone https://github.com/nividubey/credit-bureau-normalizer.git
   cd credit-bureau-normalizer
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Run the pipeline:
   ```bash
   python src/main.py
   ```

Output files will be generated in the `output/` folder.

## Schema Decisions

I designed the unified schema to be **simple, extensible, and practical** for risk and product teams:

- Used `snake_case` for all field names
- Standardized credit score to a 300-850 range (common FICO-like scale)
- Kept core fields like `name`, `pan`, `credit_score`, `total_debt`, `dpd_30`, `dpd_90`, etc.
- Used `None` for missing values instead of magic numbers
- Added metadata fields like `bureau_source` and `ingestion_date`

**Trade-off**: Sacrificed some bureau-specific fields to keep the unified profile clean and easy to query.

## Extending for a New Bureau

Adding support for a new bureau is straightforward:

1. Create a new parser: `src/parsers/parser_bureau_d.py`
2. Implement the `parse()` method following existing patterns
3. Add mapping logic in `src/schema.py`
4. Update `src/main.py` to include the new parser

The modular design makes this easy.

## What I'm Not Happy With

The reconciliation logic currently only does basic field matching. In a real production system, I would implement more sophisticated fuzzy matching for applicant identification and better conflict resolution when data differs across bureaus.

## Future Improvements

- Add data validation using Pydantic
- Implement proper logging
- Add comprehensive unit tests for each parser
- Support for more complex bureau-specific fields

---
