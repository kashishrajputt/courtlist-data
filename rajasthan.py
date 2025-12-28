import pdfplumber
import pandas as pd
import re
import os

# ================= CONFIG =================

CASE_START_RE = re.compile(
    r"^(\d+)\s+(WP|WA|WMP|CMP|CRL|CRL\.W\.|CRL\.LV\.A\.|CMA|Hab\.Corpus|HAB\.CORPUS|C\.M\.A\.)",
    re.IGNORECASE
)

CASE_NO_RE = re.compile(
    r"(WP|WA|WMP|CMP|CRL|CRL\.W\.|CRL\.LV\.A\.|CMA|Hab\.Corpus|HAB\.CORPUS|C\.M\.A\.)\s*\d+/\d{4}",
    re.IGNORECASE
)

ADV_RE = re.compile(r"^[A-Z][A-Z .\-()']+(-P|-R| PP-P)?$")

IGNORE_LINES = {
    "FOR ORDERS",
    "FOR FRESH ADMISSION",
    "FOR PRONOUNCEMENT OF JUDGEMENT - ORDERS",
    "BEFORE",
}


# ================= EXTRACT LINES =================

def extract_lines(pdf_path):
    lines = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            txt = page.extract_text()
            if not txt:
                continue

            for l in txt.split("\n"):
                l = l.strip()
                if (
                    not l
                    or "Powered by TCPDF" in l
                    or "Page " in l
                    or "Bench Id" in l
                    or l.upper() in IGNORE_LINES
                ):
                    continue
                lines.append(l)
    return lines


# ================= METADATA =================

def extract_metadata(lines):
    highcourt = ""
    bench = ""
    judges = []

    for l in lines:
        if "HIGH COURT" in l.upper():
            highcourt = l
        if l.startswith("Court No"):
            bench = l
        if l.startswith("HON'BLE"):
            judges.append(l)

    return highcourt, bench, " | ".join(dict.fromkeys(judges))


# ================= SPLIT CASES =================

def split_cases(lines):
    blocks = []
    current = []

    for l in lines:
        if CASE_START_RE.match(l):
            if current:
                blocks.append(current)
            current = [l]
        else:
            if current:
                current.append(l)

    if current:
        blocks.append(current)

    return blocks


# ================= PARSE CASE =================

def parse_case(block):
    first = block[0].split()
    serial_no = first[0]

    case_no = ""
    for l in block:
        m = CASE_NO_RE.search(l)
        if m:
            case_no = m.group()
            break

    if not case_no:
        return None

    title = []
    advocates = []

    for l in block:
        if ADV_RE.match(l):
            advocates.append(l)
        else:
            title.append(l)

    return {
        "serial_no": serial_no,
        "case_no": case_no,
        "title_of_case": " ".join(title),
        "advocate_name": ", ".join(dict.fromkeys(advocates)),
    }


# ================= PIPELINE =================

def scrape_pdf(pdf_path):
    lines = extract_lines(pdf_path)
    highcourt, bench, judges = extract_metadata(lines)

    cases = []
    for block in split_cases(lines):
        case = parse_case(block)
        if case:
            case["highcourt_name"] = highcourt
            case["bench_name"] = bench
            case["judge_name"] = judges
            cases.append(case)

    return cases


# ================= RUN =================

if __name__ == "__main__":
    pdf_path = "pdfs/jaipur.pdf"
    os.makedirs("output", exist_ok=True)

    cases = scrape_pdf(pdf_path)
    df = pd.DataFrame(cases)

    output_csv = "output/jaipur_causelist.csv"
    df.to_csv(output_csv, index=False, encoding="utf-8-sig")

    print(f"\n✅ CSV saved: {output_csv} ({len(df)} cases)")
