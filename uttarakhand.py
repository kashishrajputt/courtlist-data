import pdfplumber
import pandas as pd
import re

PDF_PATH = "pdfs/uttarakhand.pdf"   # change if needed
OUTPUT_CSV = "output/uttarakhand_cases.csv"


def clean(text):
    return re.sub(r"\s+", " ", text).strip()


# -------------------------
# Read all lines
# -------------------------
lines = []
with pdfplumber.open(PDF_PATH) as pdf:
    for page in pdf.pages:
        txt = page.extract_text()
        if txt:
            lines.extend([l.strip() for l in txt.split("\n") if l.strip()])


# -------------------------
# Court metadata
# -------------------------
highcourt_name = ""
bench_name = ""
judges = []

for l in lines:
    if "HIGH COURT OF" in l and not highcourt_name:
        highcourt_name = clean(l)

    if "JUSTICE COURT" in l or "CHIEF JUSTICE COURT" in l:
        bench_name = clean(l)

    if l.startswith("HON'BLE"):
        judges.append(clean(l))

judge_name = "; ".join(judges)


# -------------------------
# Regex patterns
# -------------------------
case_start_re = re.compile(
    r"^(\d+)\s+((?!IA/)[A-Z]{2,}[^ ]*/\d{4})\s+(.*)"
)

ia_re = re.compile(r"IA/?\d+/\d+", re.I)


# -------------------------
# Parse cases
# -------------------------
records = []
current = None
stage = None

for line in lines:

    # -------- Case Start --------
    m = case_start_re.match(line)
    if m:
        if current:
            records.append(current)

        current = {
            "SNo": m.group(1),
            "Case Number": clean(m.group(2)),
            "Petitioner": clean(m.group(3)),
            "Respondent": "",
            "Petitioner Advocate": "",
            "Respondent Advocate": "",
            "IA number": set(),
            "highcourt_name": highcourt_name,
            "bench_name": bench_name,
            "judge_name": judge_name
        }
        stage = "petitioner"
        continue

    if not current:
        continue

    # -------- IA Numbers --------
    for ia in ia_re.findall(line):
        current["IA number"].add(clean(ia))

    # -------- Versus --------
    if line.upper() == "VERSUS":
        stage = "respondent"
        continue

    # -------- Petitioner --------
    if stage == "petitioner":
        if not line.isupper():
            current["Petitioner"] += " " + line
        else:
            stage = "pet_adv"
            current["Petitioner Advocate"] += " " + line

    # -------- Respondent --------
    elif stage == "respondent":
        if line.isupper():
            current["Respondent"] += " " + line
        else:
            stage = "res_adv"
            current["Respondent Advocate"] += " " + line

    # -------- Petitioner Advocate --------
    elif stage == "pet_adv":
        if not line.startswith("WITH"):
            current["Petitioner Advocate"] += " " + line

    # -------- Respondent Advocate --------
    elif stage == "res_adv":
        if not line.startswith("WITH"):
            current["Respondent Advocate"] += " " + line


# Append last case
if current:
    records.append(current)


# -------------------------
# Final DataFrame
# -------------------------
rows = []
for r in records:
    rows.append({
        "SNo": r["SNo"],
        "Case Number": r["Case Number"],
        "IA number": ", ".join(sorted(r["IA number"])),
        "Main Parties": f"{clean(r['Petitioner'])} Vs {clean(r['Respondent'])}",
        "Petitioner Advocate": clean(r["Petitioner Advocate"]),
        "Respondent Advocate": clean(r["Respondent Advocate"]),
        "highcourt_name": r["highcourt_name"],
        "bench_name": r["bench_name"],
        "judge_name": r["judge_name"],
    })

df = pd.DataFrame(rows)
df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")

print(f"✅ Extracted {len(df)} cases → {OUTPUT_CSV}")
