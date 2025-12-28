#patna dharwad
import pdfplumber
import pandas as pd
import re
import os

# ================= CONFIG =================

CONFIG = {
    "case_number_pattern": r"[A-Z. ()]+/\d+/\d{4}",
    "versus_token": "VS",
    "ia_pattern": r"IA NO[,.:]?\s*[\d/ ]+",
    "noise_patterns": [
        r"PATNA HIGH COURT.*",
        r"DAILY CAUSELIST.*",
        r"COURT NO.*",
        r"AT \d+:\d+.*",
        r"Page \d+ of \d+.*",
    ],
    "advocate_line_pattern": r"^[A-Z][A-Za-z .@]+$",
    "default_respondent": "The State of Bihar",
}

# ================= TEXT EXTRACTION =================

def extract_text(pdf_path):
    text = ""
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            if page.extract_text():
                text += page.extract_text() + "\n"
    return text


def clean_text(text):
    for pattern in CONFIG["noise_patterns"]:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE)
    text = re.sub(r"\n{2,}", "\n", text)
    return text.strip()

# ================= METADATA EXTRACTION =================

def extract_highcourt_name(raw_text):
    for line in raw_text.splitlines():
        if "HIGH COURT" in line.upper():
            return line.strip().title()
    return ""


def extract_bench_name(raw_text):
    for line in raw_text.splitlines():
        u = line.upper()
        if "DIVISION BENCH" in u:
            return "Division Bench"
        if "SINGLE BENCH" in u:
            return "Single Bench"
    return ""


def extract_judge_name(raw_text):
    """
    Extract ONLY the actual judge name (ignore Acting Chief Justice)
    """
    for line in raw_text.splitlines():
        u = line.upper()
        if "MR. JUSTICE" in u or "MS. JUSTICE" in u:
            name = re.sub(
                r"(THE\s+HON'?BLE\s+)?(MR\.|MS\.)?\s*JUSTICE\s+",
                "",
                line,
                flags=re.IGNORECASE
            )
            return name.title().strip()
    return ""

# ================= CASE SPLITTING =================

def split_cases(text):
    # Split on serial numbers (1, 2, 3...)
    parts = re.split(r"\n(?=\d+\s)", "\n" + text)
    return [p.strip() for p in parts if p.strip()]

# ================= CASE PARSER =================

def parse_case(block):
    lines = [l.strip() for l in block.splitlines() if l.strip()]

    # ---- serial number ----
    serial_match = re.match(r"(\d+)", lines[0])
    serial_no = serial_match.group(1) if serial_match else ""

    # ---- full case number ----
    case_number = ""
    case_idx = -1
    for i, l in enumerate(lines):
        if re.search(CONFIG["case_number_pattern"], l):
            case_number = l
            case_idx = i
            break

    if not case_number:
        return None

    # ---- petitioner ----
    petitioner_lines = []
    for l in lines[case_idx + 1:]:
        if CONFIG["versus_token"] in l:
            break
        petitioner_lines.append(l)

    petitioner = " ".join(petitioner_lines).strip()

    # ---- advocates ----
    advocates = [
        l for l in lines
        if re.match(CONFIG["advocate_line_pattern"], l)
    ]

    petitioner_adv = advocates[0] if len(advocates) >= 1 else ""
    respondent_adv = advocates[-1] if len(advocates) >= 2 else ""

    # ---- IA / Item No ----
    ia = "; ".join(re.findall(CONFIG["ia_pattern"], block, flags=re.IGNORECASE))

    return {
        "serial number": serial_no,
        "case number": case_number,
        "party names": f"{petitioner} & {CONFIG['default_respondent']}",
        "petitioner advocate": petitioner_adv,
        "respondent advocate": respondent_adv,
        "item no.": ia,
    }

# ================= PIPELINE =================

def scrape_pdf(pdf_path):
    raw = extract_text(pdf_path)

    judge_name = extract_judge_name(raw)
    highcourt_name = extract_highcourt_name(raw)
    bench_name = extract_bench_name(raw)

    cleaned = clean_text(raw)
    blocks = split_cases(cleaned)

    cases = []
    for block in blocks:
        case = parse_case(block)
        if case:
            case["judge_name"] = judge_name
            case["highcourt_name"] = highcourt_name
            case["bench_name"] = bench_name
            cases.append(case)

    return cases

# ================= RUN =================

if __name__ == "__main__":
    pdf_path = "pdfs/dharwad.pdf"
    base_name = os.path.splitext(os.path.basename(pdf_path))[0]
    output_csv = os.path.join("output", f"{base_name}_causelist.csv")

    cases = scrape_pdf(pdf_path)
    df = pd.DataFrame(cases)

    df.to_csv(output_csv, index=False)
    print(f"\n CSV saved to: {output_csv} ({len(df)} cases)")
