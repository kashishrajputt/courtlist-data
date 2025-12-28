import pdfplumber
import pandas as pd
import re
import os

# ================= CONFIG =================

CONFIG = {
    "case_number_pattern": r"(COMAP|WA|WP|WMP|CMA|CRL|HAB\.CORPUS)[\s./]*\d+/\d{4}",
    "pet_start": r"PET:",
    "resp_start": r"RES:",
}

# ================= TEXT EXTRACTION =================

def extract_text(pdf_path):
    text = ""
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            t = page.extract_text()
            if t:
                text += t + "\n"
    return text

# ================= METADATA =================

def extract_highcourt(text):
    for line in text.splitlines():
        if "HIGH COURT" in line.upper():
            return line.strip()
    return ""

def extract_court_number(text):
    m = re.search(r"COURT HALL NO\s*[:\-]?\s*(\d+)", text, re.I)
    return f"Court Hall No {m.group(1)}" if m else ""

def extract_judges(text):
    judges = []
    for line in text.splitlines():
        if "HON'BLE" in line.upper():
            judges.append(line.strip())
    return " | ".join(judges)

# ================= CASE SPLITTER =================

def split_cases(text):
    blocks = []
    current = []

    for line in text.splitlines():
        if re.match(r"^\d+\s", line) and current:
            blocks.append("\n".join(current))
            current = []
        current.append(line)

    if current:
        blocks.append("\n".join(current))

    return blocks

# ================= CASE PARSER =================

def parse_case(block):
    lines = [l.strip() for l in block.splitlines() if l.strip()]

    # ---- Serial No ----
    serial_no = lines[0].split()[0] if lines and lines[0].split()[0].isdigit() else ""

    # ---- Case No ----
    case_no = ""
    for l in lines:
        m = re.search(CONFIG["case_number_pattern"], l)
        if m:
            case_no = m.group()
            break

    if not case_no:
        return None

    # ---- PET ADV ----
    pet_adv = []
    resp_adv = []
    mode = None

    for l in lines:
        if re.search(CONFIG["pet_start"], l):
            mode = "PET"
            continue
        if re.search(CONFIG["resp_start"], l):
            mode = "RESP"
            continue

        if mode == "PET" and not re.search(CONFIG["resp_start"], l):
            if not l.startswith("("):
                pet_adv.append(l)

        if mode == "RESP":
            if not l.startswith("("):
                resp_adv.append(l)

    return {
        "Sl_No": serial_no,
        "Case_No": case_no,
        "Pet_Adv": " ".join(pet_adv).strip(),
        "Resp_Adv": " ".join(resp_adv).strip(),
    }

# ================= PIPELINE =================

def scrape_pdf(pdf_path):
    text = extract_text(pdf_path)

    highcourt = extract_highcourt(text)
    court_no = extract_court_number(text)
    judges = extract_judges(text)

    cases = []
    for block in split_cases(text):
        case = parse_case(block)
        if case:
            case["Highcourt_name"] = highcourt
            case["Bench_name"] = "High Court of Karnataka at Bengaluru"
            case["Court_number"] = court_no
            case["Judge_name"] = judges
            cases.append(case)

    return cases

# ================= RUN =================

if __name__ == "__main__":
    pdf_path = "pdfs/bengaluru.pdf"
    os.makedirs("output", exist_ok=True)

    cases = scrape_pdf(pdf_path)
    df = pd.DataFrame(cases)

    output_csv = "output/karnataka_causelist.csv"
    df.to_csv(output_csv, index=False, encoding="utf-8-sig")

    print(f"\n✅ CSV saved: {output_csv}")
    print(f"📄 Total cases extracted: {len(df)}")
