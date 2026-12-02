"""Dubai Municipality: approved cleaning & disinfection companies (Health & Safety Approved list PDF)."""
import io
import re

import pdfplumber
import requests

from common import UA, row, save

PAGE = "https://www.dm.gov.ae/municipality-business/health-safety-approved-list/"
PDF = "https://dmpmedia.dm.gov.ae/uploads/2021/09/DM-HSD-L3_CDC_List-of-Cleaning-and-Disinfection-Companies_V15.pdf"
PHONE = re.compile(r"\d{2,3}-\d{3}\s?\d{3,4}")
ARABIC = re.compile(r"[؀-ۿﭐ-﷿ﹰ-﻿]+")


def english(cell):
    """Keep only the English text of a bilingual cell."""
    return " ".join(ARABIC.sub(" ", cell or "").split())


def parse(pdf_bytes):
    out = {}
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                for r in table:
                    cells = [c or "" for c in r]
                    nums = [i for i, c in enumerate(cells) if c.strip().isdigit()]
                    email = next((c.strip() for c in cells if "@" in c), "")
                    if not nums or not (email or PHONE.search(" ".join(cells))):
                        continue
                    i = nums[-1]
                    name = next((english(c) for c in reversed(cells[:i]) if english(c)), "")
                    cat = next((english(c) for c in cells if "Confirmed" in c or "Precaution" in c or "only" in c.lower()), "")
                    phones = PHONE.findall(" ".join(cells))
                    key = name.lower()
                    if not name or key in out:
                        if key in out and cat and cat not in out[key]["Category"]:
                            out[key]["Category"] += "; " + cat
                        continue
                    out[key] = row(**{
                        "Company name": name,
                        "Category": f"Cleaning & disinfection - {cat}" if cat else "Cleaning & disinfection",
                        "Source": "Dubai Municipality (Health & Safety Dept)",
                        "Email": email,
                        "Phone": " | ".join(dict.fromkeys(phones)),
                        "Source page link": PDF,
                        "Notes": "DM list DM-HSD-L3-CDC v15, issued 11 Jul 2021",
                    })
    return list(out.values())


if __name__ == "__main__":
    data = requests.get(PDF, headers=UA, timeout=120).content
    rows = parse(data)
    print(len(rows), "rows ->", save("DM Cleaning", rows))
