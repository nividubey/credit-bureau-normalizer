"""
generate_bureau_data.py

Generates three synthetic credit bureau files (CSV, JSON, XML) from a single
"ground truth" applicant list. This script is NOT part of the normalisation
pipeline -- it just produces realistic test fixtures, including deliberate
overlaps between bureaus and deliberate data-quality problems (missing
fields, bad PAN, duplicate rows, inconsistent phone/date formats) so the
parsers and reconciliation logic have something real to chew on.

Run once to (re)create data/bureau_a_creditscope.csv,
data/bureau_b_scoresecure.json, data/bureau_c_nationalbureaux.xml.
"""
import csv
import json
import os

OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
os.makedirs(OUT_DIR, exist_ok=True)

# Ground truth: 15 applicants. Not all appear in all bureaus.
# pan=None means "this bureau never furnished a PAN for this person"
# score=None means "bureau returned a null/blank score" (happens with thin files)
PEOPLE = [
    dict(id="P01", name="Rohan Mehta",        pan="ABCPL1234F", dob="1990-05-12", phone="9876543210", gender="M"),
    dict(id="P02", name="Sneha Kulkarni",      pan="BFXPK5678H", dob="1988-11-23", phone="9823456712", gender="F"),
    dict(id="P03", name="Arjun Verma",         pan="CDZPV9012J", dob="1995-02-15", phone="9988776655", gender="M"),
    dict(id="P04", name="Priya Nair",          pan="DEZPN3456K", dob="1992-07-30", phone="9000011122", gender="F"),
    dict(id="P05", name="Karan Singh",         pan="EFZPS7890L", dob="1985-01-09", phone="9112233445", gender="M"),
    dict(id="P06", name="Meera Iyer",          pan="FGZPI2345M", dob="1998-09-18", phone="9871122334", gender="F"),
    dict(id="P07", name="Aditya Rao",          pan="GHZPR6789N", dob="1991-12-02", phone="9223344556", gender="M"),
    dict(id="P08", name="Kavya Reddy",         pan="HIZPR0123O", dob="1993-04-25", phone="9334455667", gender="F"),
    dict(id="P09", name="Vivek Joshi",         pan="IJZPJ4567P", dob="1989-06-11", phone="9445566778", gender="M"),
    dict(id="P10", name="Anjali Desai",        pan="JKZPD8901Q", dob="1996-03-08", phone="9556677889", gender="F"),
    dict(id="P11", name="Nikhil Bansal",       pan="KLZPB2345R", dob="1987-10-19", phone="9667788990", gender="M"),
    dict(id="P12", name="Pooja Chawla",        pan="LMZPC6789S", dob="1994-08-27", phone="9778899001", gender="F"),
    dict(id="P13", name="Rahul Kapoor",        pan="MNZPK0123T", dob="1986-02-14", phone="9889900112", gender="M"),
    dict(id="P14", name="Divya Menon",         pan="NOZPM4567U", dob="1997-05-30", phone="9990011223", gender="F"),
    dict(id="P15", name="Suresh Pillai",       pan="OPZPP8901V", dob="1984-12-05", phone="9001122334", gender="M"),
]

# ---------------------------------------------------------------------------
# BUREAU A: "CreditScope" -- CSV, CIBIL-style score range 300-900
# Present for: P01-P10 (10 applicants). Includes one accidental duplicate row
# for P05 (re-pull on the same day, slightly different score -- happens in
# real bureau dumps) and a malformed PAN on P09.
# ---------------------------------------------------------------------------
bureau_a_rows = [
    ("ABCPL1234F", "Rohan Mehta",   "12-05-1990", "9876543210", "M", "742", "2", "185000", "01-06-2026", "1"),
    ("BFXPK5678H", "Sneha Kulkarni","23-11-1988", "9823456712", "F", "810", "1", "42000",  "01-06-2026", "0"),
    ("CDZPV9012J", "Arjun Verma",   "15-02-1995", "9988776655", "M", "655", "3", "510000", "01-06-2026", "3"),
    ("DEZPN3456K", "Priya Nair",    "30-07-1992", "9000011122", "F", "698", "2", "97000",  "01-06-2026", "1"),
    ("EFZPS7890L", "Karan Singh",   "09-01-1985", "9112233445", "M", "590", "4", "720000", "01-06-2026", "5"),
    ("EFZPS7890L", "Karan Singh",   "09-01-1985", "9112233445", "M", "588", "4", "720000", "01-06-2026", "5"),  # dup pull
    ("FGZPI2345M", "Meera Iyer",    "18-09-1998", "9871122334", "F", "760", "1", "15000",  "01-06-2026", "0"),
    ("GHZPR6789N", "Aditya Rao",    "02-12-1991", "9223344556", "M", "615", "2", "330000", "01-06-2026", "2"),
    ("HIZPR0123O", "Kavya Reddy",   "25-04-1993", "9334455667", "F", "722", "1", "60000",  "01-06-2026", "1"),
    ("IJZPJ999",   "Vivek Joshi",   "11-06-1989", "9445566778", "M", "680", "2", "210000", "01-06-2026", "0"),  # malformed PAN
]
csv_path = os.path.join(OUT_DIR, "bureau_a_creditscope.csv")
with open(csv_path, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["PAN", "FullName", "DOB", "MobileNo", "Gender", "Score",
                "NumActiveLoans", "TotalOutstandingINR", "ReportDate", "Enquiries90Days"])
    w.writerows(bureau_a_rows)

# ---------------------------------------------------------------------------
# BUREAU B: "ScoreSecure" -- JSON, score range 1-999 (different scale to A/C)
# Present for: P01, P02, P04, P06, P07, P08, P11, P12, P13 (overlaps + new
# people). P07's score is null (thin file). P11's DOB is missing entirely.
# Phone numbers come pre-formatted with country code, unlike Bureau A.
# ---------------------------------------------------------------------------
def b_phone(p):
    return f"+91-{p[:5]}-{p[5:]}"

bureau_b_people = ["P01", "P02", "P04", "P06", "P07", "P08", "P11", "P12", "P13"]
overrides_b = {
    "P07": dict(score=None),          # null score -- thin file
    "P11": dict(dob=None),            # bureau never captured DOB
    "P12": dict(name_suffix=" K"),    # slightly different name string than ground truth
}
score_map_b = {  # deliberately different numeric value than Bureau A for shared people
    "P01": 821, "P02": 905, "P04": 760, "P06": 850, "P07": None,
    "P08": 795, "P11": 640, "P12": 880, "P13": 700,
}
records_b = []
for pid in bureau_b_people:
    person = next(p for p in PEOPLE if p["id"] == pid)
    ov = overrides_b.get(pid, {})
    first, last = person["name"].split(" ", 1)
    if "name_suffix" in ov:
        last = last + ov["name_suffix"]
    rec = {
        "customer": {
            "pan_number": person["pan"],
            "name": {"first": first, "last": last},
            "date_of_birth": ov.get("dob", person["dob"]),
            "contact": {"phone": b_phone(person["phone"])},
            "gender_code": person["gender"],
        },
        "credit_info": {
            "credit_score": score_map_b[pid],
            "score_band": "EXCELLENT" if (score_map_b[pid] or 0) > 800 else
                          "GOOD" if (score_map_b[pid] or 0) > 650 else
                          "FAIR" if score_map_b[pid] else None,
            "active_tradelines": {"P01": 2, "P02": 1, "P04": 2, "P06": 1, "P07": 2,
                                   "P08": 1, "P11": 5, "P12": 1, "P13": 3}[pid],
            "outstanding_balance": {"P01": 179500, "P02": 41000, "P04": 99500, "P06": 14200,
                                     "P07": 280000, "P08": 58000, "P11": 690000, "P12": 21000,
                                     "P13": 150000}[pid],
            "last_updated": "2026-06-02",
        },
    }
    records_b.append(rec)

json_path = os.path.join(OUT_DIR, "bureau_b_scoresecure.json")
with open(json_path, "w") as f:
    json.dump({"bureau": "ScoreSecure", "extract_date": "2026-06-02", "records": records_b}, f, indent=2)

# ---------------------------------------------------------------------------
# BUREAU C: "NationalBureauX" -- XML, score range 280-850 (Equifax-style)
# Present for: P01, P03, P05, P06, P09, P10, P14, P15
# PAN is furnished lower-case (real quirk seen across bureaus). P09's
# telephone field is blank. Dates are MM/DD/YYYY (US-style export).
# ---------------------------------------------------------------------------
def c_phone(p, blank=False):
    if blank:
        return ""
    return f"(91) {p[:5]}-{p[5:]}"

bureau_c_people = ["P01", "P03", "P05", "P06", "P09", "P10", "P14", "P15"]
score_map_c = {"P01": 715, "P03": 600, "P05": 560, "P06": 740,
               "P09": 650, "P10": 690, "P14": 705, "P15": 520}
dob_mmddyyyy = lambda iso: f"{iso[5:7]}/{iso[8:10]}/{iso[0:4]}"

xml_lines = ['<?xml version="1.0" encoding="UTF-8"?>', "<BureauExtract>",
             '  <Source>NationalBureauX</Source>', '  <AsOfDate>06/02/2026</AsOfDate>', "  <Records>"]
for pid in bureau_c_people:
    person = next(p for p in PEOPLE if p["id"] == pid)
    blank_phone = (pid == "P09")
    xml_lines.append("    <Record>")
    xml_lines.append(f"      <TaxID>{person['pan'].lower()}</TaxID>")
    xml_lines.append(f"      <Name>{person['name']}</Name>")
    xml_lines.append(f"      <DateOfBirth>{dob_mmddyyyy(person['dob'])}</DateOfBirth>")
    xml_lines.append(f"      <Telephone>{c_phone(person['phone'], blank=blank_phone)}</Telephone>")
    xml_lines.append(f"      <RiskScore>{score_map_c[pid]}</RiskScore>")
    xml_lines.append(f"      <AccountsCount>{ {'P01':2,'P03':3,'P05':4,'P06':1,'P09':2,'P10':1,'P14':2,'P15':5}[pid] }</AccountsCount>")
    xml_lines.append(f"      <TotalDebt>{ {'P01':181000,'P03':505000,'P05':715000,'P06':14000,'P09':208000,'P10':36000,'P14':92000,'P15':610000}[pid] }</TotalDebt>")
    xml_lines.append(f"      <InquiryCount6M>{ {'P01':1,'P03':3,'P05':5,'P06':0,'P09':1,'P10':1,'P14':1,'P15':6}[pid] }</InquiryCount6M>")
    xml_lines.append("    </Record>")
xml_lines.append("  </Records>")
xml_lines.append("</BureauExtract>")

xml_path = os.path.join(OUT_DIR, "bureau_c_nationalbureaux.xml")
with open(xml_path, "w") as f:
    f.write("\n".join(xml_lines))

print("Generated:")
print(" ", csv_path)
print(" ", json_path)
print(" ", xml_path)
