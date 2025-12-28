import pdfplumber
import pandas as pd
import re

PDF_PATH = "pdfs/madras.pdf"
OUTPUT_CSV = "output/madras_cases.csv"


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

            # normalize slashes like "WP / 123 / 2025"
            l = re.sub(r"\s*/\s*", "/", l)

            # remove garbage / footers
            if (
                not l
                or l.startswith("====")
                or "Causelists generated" in l
            ):
                continue

            lines.append(l)


# -------------------------
# Court metadata (robust)
# -------------------------
highcourt_name = ""
bench_name = ""
judges = []

i = 0
while i < len(lines):
    l = lines[i]

    if "HIGH COURT OF" in l:
        highcourt_name = clean(l)

    if "CHIEF JUSTICE COURT" in l or "JUSTICE COURT" in l:
        bench_name = clean(l)

    # Multi-line judge handling
    if l.startswith("HON'BLE"):
        judge = l
        j = i + 1
        while j < len(lines) and lines[j].startswith("HON'BLE"):
            judge += " " + lines[j]
            j += 1
        judges.append(clean(judge))
        i = j
        continue

    i += 1

# Remove duplicates but keep order
judge_name = "; ".join(dict.fromkeys(judges))


# -------------------------
# Regex patterns
# -------------------------
# STRICT: real cases only, never IA-only
case_start_re = re.compile(
    r"^(\d+)\s+((?!IA/)[A-Z][A-Z0-9/()\-]*/\d{4})\s*(.*)",
    re.I
)

ia_re = re.compile(r"IA/\d+/\d+", re.I)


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

    # -------- IA Numbers (anywhere) --------
    for ia in ia_re.findall(line):
        current["IA number"].add(clean(ia))

    # -------- Versus --------
    if line.upper() in ("VERSUS", "VS"):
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
# Final CSV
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

print(f"✅ Extracted {len(df)} valid cases → {OUTPUT_CSV}")
