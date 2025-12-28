import pdfplumber
import pandas as pd
import re

PDF_PATH = "pdfs/orissa.pdf"
OUTPUT_CSV = "output/orissa_cases.csv"


def clean(s):
    return re.sub(r"\s+", " ", s).strip()


# -------------------------
# Extract full text lines
# -------------------------
lines = []
with pdfplumber.open(PDF_PATH) as pdf:
    for page in pdf.pages:
        text = page.extract_text()
        if text:
            lines.extend(text.split("\n"))

lines = [l.strip() for l in lines if l.strip()]

# -------------------------
# Global metadata
# -------------------------
highcourt_name = ""
bench_name = ""
judges = []

for l in lines:
    if "HIGH COURT OF" in l and not highcourt_name:
        highcourt_name = clean(l)

    if "JUSTICE'S COURT" in l:
        bench_name = clean(l)

    if l.startswith("THE HON'BLE"):
        judges.append(clean(l))

judge_name = "; ".join(judges)

# -------------------------
# Case Parsing
# -------------------------
records = []
current_case = None
stage = None

case_start_pattern = re.compile(r"^(\d+)\)\s*([A-Z()/\-0-9]+)")
ia_pattern = re.compile(r"IA\s*No\.?\s*-?\s*\d+/\d+", re.I)

for line in lines:
    # ---- New Case ----
    m = case_start_pattern.match(line)
    if m:
        if current_case:
            records.append(current_case)

        current_case = {
            "serial_no": m.group(1),
            "case_no": clean(m.group(2)),
            "petitioner": "",
            "respondent": "",
            "advocate_name": "",
            "item_number": set(),   # ✅ NEW
            "highcourt_name": highcourt_name,
            "bench_name": bench_name,
            "judge_name": judge_name
        }
        stage = "petitioner"
        continue

    if not current_case:
        continue

    # ---- Capture IA numbers anywhere ----
    for ia in ia_pattern.findall(line):
        current_case["item_number"].add(clean(ia))

    # ---- Vs ----
    if line == "Vs":
        stage = "respondent"
        continue

    # ---- Petitioner ----
    if stage == "petitioner":
        if not line.startswith("("):
            current_case["petitioner"] += " " + line

    # ---- Respondent ----
    elif stage == "respondent":
        if (
            line.isupper()
            and not line.startswith("STATE")
            and not line.startswith("UNION")
            and not line.startswith("CHAIRMAN")
            and not line.startswith("COLLECTOR")
        ):
            current_case["respondent"] += " " + line
        else:
            stage = "advocate"
            current_case["advocate_name"] += " " + line

    # ---- Advocates ----
    elif stage == "advocate":
        if not line.startswith("("):
            current_case["advocate_name"] += " " + line

# append last case
if current_case:
    records.append(current_case)

# -------------------------
# Finalize CSV
# -------------------------
final_rows = []
for r in records:
    final_rows.append({
        "serial_no": r["serial_no"],
        "case_no": r["case_no"],
        "item_number": "; ".join(sorted(r["item_number"])),  # ✅ NEW COLUMN
        "party_names": f"{clean(r['petitioner'])} Vs {clean(r['respondent'])}",
        "advocate_name": clean(r["advocate_name"]),
        "highcourt_name": r["highcourt_name"],
        "bench_name": r["bench_name"],
        "judge_name": r["judge_name"],
    })

df = pd.DataFrame(final_rows)
df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")

print(f" Extracted {len(df)} cases with IA numbers → {OUTPUT_CSV}")
