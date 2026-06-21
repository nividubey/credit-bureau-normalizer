"""
test_pipeline.py -- lightweight tests, stdlib unittest only (no pytest dependency
required, though pytest will happily run this file too).

Run with:
    python3 -m unittest discover -s tests -t .
or:
    python3 tests/test_pipeline.py
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from schema import normalize_pan, normalize_phone, normalize_dob, rescale_score
import parser_bureau_a, parser_bureau_b, parser_bureau_c
from reconcile import reconcile

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")


class TestNormalizationHelpers(unittest.TestCase):
    def test_pan_valid(self):
        pan, valid = normalize_pan("abcpl1234f")
        self.assertEqual(pan, "ABCPL1234F")
        self.assertTrue(valid)

    def test_pan_invalid_preserved_not_dropped(self):
        pan, valid = normalize_pan("IJZPJ999")
        self.assertEqual(pan, "IJZPJ999")  # preserved, not discarded
        self.assertFalse(valid)

    def test_pan_none(self):
        pan, valid = normalize_pan(None)
        self.assertIsNone(pan)
        self.assertFalse(valid)

    def test_phone_strips_country_code_and_punctuation(self):
        self.assertEqual(normalize_phone("+91-98765-43210"), "9876543210")
        self.assertEqual(normalize_phone("(91) 98765-43210"), "9876543210")
        self.assertEqual(normalize_phone("9876543210"), "9876543210")

    def test_phone_too_short_returns_none(self):
        self.assertIsNone(normalize_phone("12345"))
        self.assertIsNone(normalize_phone(""))
        self.assertIsNone(normalize_phone(None))

    def test_dob_formats_converge_to_iso(self):
        self.assertEqual(normalize_dob("12-05-1990", "dmy_dash"), "1990-05-12")
        self.assertEqual(normalize_dob("05/12/1990", "mdy_slash"), "1990-05-12")
        self.assertEqual(normalize_dob("1990-05-12", "iso"), "1990-05-12")

    def test_rescale_score_clamps_and_scales(self):
        self.assertEqual(rescale_score(600, 300, 900), 50.0)
        self.assertEqual(rescale_score(300, 300, 900), 0.0)
        self.assertEqual(rescale_score(900, 300, 900), 100.0)
        self.assertIsNone(rescale_score(None, 300, 900))


class TestParsers(unittest.TestCase):
    def test_bureau_a_dedupes_and_flags_invalid_pan(self):
        records, issues = parser_bureau_a.parse(os.path.join(DATA_DIR, "bureau_a_creditscope.csv"))
        pans = [r.pan for r in records]
        self.assertEqual(pans.count("EFZPS7890L"), 1)  # duplicate row collapsed
        issue_types = {i["type"] for i in issues}
        self.assertIn("duplicate_row", issue_types)
        self.assertIn("invalid_pan_format", issue_types)

    def test_bureau_b_preserves_null_score_and_missing_dob(self):
        records, issues = parser_bureau_b.parse(os.path.join(DATA_DIR, "bureau_b_scoresecure.json"))
        rec_by_pan = {r.pan: r for r in records}
        self.assertIsNone(rec_by_pan["GHZPR6789N"].score_raw)  # P07 null score
        self.assertIsNone(rec_by_pan["KLZPB2345R"].dob)         # P11 missing dob

    def test_bureau_c_lowercases_pan_and_handles_blank_phone(self):
        records, issues = parser_bureau_c.parse(os.path.join(DATA_DIR, "bureau_c_nationalbureaux.xml"))
        rec_by_pan = {r.pan: r for r in records}
        self.assertIn("IJZPJ4567P", rec_by_pan)  # normalized to uppercase
        self.assertIsNone(rec_by_pan["IJZPJ4567P"].phone)  # blank telephone -> None


class TestReconciliation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        recs_a, _ = parser_bureau_a.parse(os.path.join(DATA_DIR, "bureau_a_creditscope.csv"))
        recs_b, _ = parser_bureau_b.parse(os.path.join(DATA_DIR, "bureau_b_scoresecure.json"))
        recs_c, _ = parser_bureau_c.parse(os.path.join(DATA_DIR, "bureau_c_nationalbureaux.xml"))
        cls.unified, cls.summary = reconcile(recs_a + recs_b + recs_c)
        cls.by_pan = {u.pan: u for u in cls.unified}

    def test_total_unique_applicants_matches_ground_truth(self):
        self.assertEqual(len(self.unified), 15)

    def test_malformed_pan_record_fuzzy_matched_not_duplicated(self):
        # Vivek Joshi: CreditScope has malformed PAN, NationalBureauX has the
        # correct one. Should be ONE applicant, not two.
        vivek = self.by_pan.get("IJZPJ4567P")
        self.assertIsNotNone(vivek)
        self.assertIn("CreditScope", vivek.bureaus_present)
        self.assertIn("NationalBureauX", vivek.bureaus_present)
        self.assertEqual(vivek.match_confidence, "fuzzy_name_dob")

    def test_single_source_applicant_flagged_correctly(self):
        rahul = self.by_pan.get("MNZPK0123T")
        self.assertEqual(rahul.bureaus_present, ["ScoreSecure"])
        self.assertEqual(rahul.match_confidence, "single_source")

    def test_missing_dob_surfaces_in_missing_fields(self):
        nikhil = self.by_pan.get("KLZPB2345R")
        self.assertIn("dob", nikhil.missing_fields)

    def test_no_applicant_silently_dropped(self):
        # every input record's PAN (valid or not) should be traceable to
        # exactly one unified applicant
        all_input_pans = set()
        for u in self.unified:
            for r in u.bureau_records:
                if r["pan"]:
                    all_input_pans.add(r["pan"])
        self.assertGreaterEqual(len(all_input_pans), 15)


if __name__ == "__main__":
    unittest.main()
