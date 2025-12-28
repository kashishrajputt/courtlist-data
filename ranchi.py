import pdfplumber
import pandas as pd
import re

PDF_PATH = "pdfs/ranchi.pdf"
OUTPUT_CSV = "output/ranchi_cases.csv"


def clean(text):
    return re.sub(r"\s+", " ", text).strip()


# -------------------------
# Read & normalize lines
# -------------------------
lines = []
with pdfplumber.open(PDF_PATH) as pdf:
    for page in pdf.pages:
        txt = page.extract_text()
        if not txt:
            continue

        for l in txt.split("\n"):
            l = l.strip()
            if (
                not l
                or l.startswith("DAILY CAUSELIST")
                or re.match(r"\d+/\d+", l)     # page markers like 1/3
                or "Powered by TCPDF" in l
            ):
                continue
            lines.append(l)


# -------------------------
# Metadata extraction
# -------------------------
highcourt_name = ""
bench_name = ""
judges = []

for l in lines:
    if "HIGH COURT OF" in l:
        highcourt_name = clean(l)

    if l.startswith("COURT NO"):
        bench_name = clean(l)

    if l.startswith("HON'BLE"):
        judges.append(clean(l))

judge_name = "; ".join(dict.fromkeys(judges))


# -------------------------
# Regex patterns (FIXED)
# -------------------------
case_start_re = re.compile(
    r"^(\d+)\s+([A-Z][A-Z0-9./()\-]*\/\d{4})",
    re.I
)

ia_re = re.compile(r"IA\s*NO\.?\s*\d+/\d{4}", re.I)


# -------------------------
# Parse cases
# -------------------------
records = []
current = None
stage = None

for line in lines:

    # -------- Case start --------
    m = case_start_re.match(line)
    if m:
        if current:
            records.append(current)

        current = {
            "serial_no": m.group(1),
            "case_number": clean(m.group(2)),
            "party_petitioner": "",
            "party_respondent": "",
            "petition_advocate": "",
            "respondent_advocate": "",
            "Item No.": set(),
            "highcourt_name": highcourt_name,
            "bench_name": bench_name,
            "judge_name": judge_name
        }
        stage = "petitioner"
        continue

    if not current:
        continue

    # -------- IA numbers --------
    for ia in ia_re.findall(line):
        current["Item No."].add(clean(ia))

    # -------- Versus --------
    if line.upper() == "VS":
        stage = "respondent"
        continue

    # -------- Petitioner party --------
    if stage == "petitioner":
        if line.isupper():
            stage = "pet_adv"
            current["petition_advocate"] += " " + line
        else:
            current["party_petitioner"] += " " + line

    # -------- Respondent party --------
    elif stage == "respondent":
        if line.isupper():
            current["party_respondent"] += " " + line
        else:
            stage = "res_adv"
            current["respondent_advocate"] += " " + line

    # -------- Petitioner advocates --------
    elif stage == "pet_adv":
        if not line.startswith("SUBJECT") and not line.startswith("ACT"):
            current["petition_advocate"] += " " + line

    # -------- Respondent advocates --------
    elif stage == "res_adv":
        if not line.startswith("SUBJECT") and not line.startswith("ACT"):
            current["respondent_advocate"] += " " + line


# Append last case
if current:
    records.append(current)


# -------------------------
# Final CSV
# -------------------------
rows = []
for r in records:
    rows.append({
        "serial_no": r["serial_no"],
        "case_number": r["case_number"],
        "Item No.": ", ".join(sorted(r["Item No."])),
        "party_names": f"{clean(r['party_petitioner'])} Vs {clean(r['party_respondent'])}",
        "petition_advocate": clean(r["petition_advocate"]),
        "respondent_advocate": clean(r["respondent_advocate"]),
        "highcourt_name": r["highcourt_name"],
        "bench_name": r["bench_name"],
        "judge_name": r["judge_name"],
    })

df = pd.DataFrame(rows)
df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")

print(f"✅ Extracted {len(df)} cases → {OUTPUT_CSV}")
