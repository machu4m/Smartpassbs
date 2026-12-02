"""DLD approved developers, read from the public Approved Developers page."""
import json
import os
import subprocess

from common import row, save

HERE = os.path.dirname(os.path.abspath(__file__))
URL = "https://dubailand.gov.ae/en/eservices/approved-developers-overview/approved-developers/"
RAW = os.path.join(HERE, "..", "output", "raw", "dld_developers.json")


def phone(v):
    v = (v or "").strip()
    if not v or v.replace("|", "").strip("0") == "":
        return ""
    cc, _, num = v.partition("|")
    return f"+{cc} {num}" if num else v


if __name__ == "__main__":
    subprocess.run(["node", os.path.join(HERE, "page_capture.js"), URL, "/mashrooi/developers", RAW], check=True)
    devs = json.load(open(RAW))["response"]["developers"]
    rows = []
    for d in devs:
        c = d.get("contact") or {}
        phones = list(dict.fromkeys(p for p in (phone(c.get("phone")), phone(c.get("mobile"))) if p))
        rows.append(row(**{
            "Company name": d["name"]["englishName"],
            "Category": "Real estate developer",
            "Source": "Dubai Land Department",
            "Licence no.": f"DLD developer no. {d['number']}",
            "Website": c.get("url"),
            "Email": c.get("email"),
            "Phone": " | ".join(phones),
            "Source page link": URL,
            "Notes": f"Arabic name: {d['name']['arabicName'].strip()}; DLD rating: {d.get('rating') or '-'}",
        }))
    print(len(rows), "rows ->", save("DLD Developers", rows))
