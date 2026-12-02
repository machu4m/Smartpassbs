"""DLD registered real estate broker offices, from the Open Data page's own "Export CSV" (Broker tab).

Page: https://dubailand.gov.ae/en/open-data/real-estate-data/  -> Broker -> Download as CSV
The export lists individual brokers; this script keeps it at office level (one row per RERA office
number): office name, website, office phone and fax. Broker names and mobile numbers are not kept.
Usage: python3 scrapers/dld_brokers.py [existing_export.csv]
"""
import collections
import datetime
import os
import sys

import pandas as pd
import requests

from common import UA, landlines, row, save

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "..", "output", "raw", "dld_brokers", "brokers.csv")
PAGE = "https://dubailand.gov.ae/en/open-data/real-estate-data/"
EXPORT = "https://gateway.dubailand.gov.ae/open-data/brokers/export/csv"
FIELDS = ["BROKER_NUMBER", "BROKER_EN", "GENDER_EN", "LICENSE_START_DATE", "LICENSE_END_DATE",
          "WEBPAGE", "PHONE", "FAX", "REAL_ESTATE_NUMBER", "REAL_ESTATE_EN"]


def download(out):
    """Same request the page's Export CSV button sends (all brokers, no filter)."""
    body = {"parameters": {"P_GENDER": "", "P_TAKE": "-1", "P_SKIP": "", "P_SORT": "BROKER_NUMBER_ASC"},
            "command": "brokers", "labels": {f: f for f in FIELDS}}
    hdr = {**UA, "Origin": "https://dubailand.gov.ae", "Referer": PAGE}
    r = requests.post(EXPORT, json=body, headers=hdr, timeout=400)
    r.raise_for_status()
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "wb") as f:
        f.write(r.content)
    return out


def website(v):
    v = (v or "").strip().lower()
    return v if "." in v and " " not in v and v not in {"0", "na", "n/a"} else ""


def build(csv):
    df = pd.read_csv(csv, dtype=str, encoding="utf-8-sig").fillna("")
    df = df[df.REAL_ESTATE_NUMBER.str.strip() != ""]
    today = datetime.date.today().isoformat()
    rows = []
    for num, g in df.groupby("REAL_ESTATE_NUMBER"):
        name = collections.Counter(n.strip() for n in g.REAL_ESTATE_EN if n.strip()).most_common(1)
        if not name:
            continue
        sites = collections.Counter(w for w in map(website, g.WEBPAGE) if w).most_common(1)
        phones = landlines(*g.PHONE.str.replace("|", " "), area="4")
        faxes = landlines(*g.FAX.str.replace("|", " "), area="4")
        ends = g.LICENSE_END_DATE.str[:10]
        active = int((ends >= today).sum())
        rows.append(row(**{
            "Company name": name[0][0],
            "Category": "Real estate broker office",
            "Source": "Dubai Land Department (Open Data)",
            "Licence no.": f"RERA ORN {num}",
            "Website": sites[0][0] if sites else "",
            "Phone": " | ".join(phones[:3]),
            "Fax": " | ".join(f for f in faxes[:2] if f not in phones),
            "Source page link": PAGE,
            "Notes": f"Brokers listed: {len(g)} ({active} with valid card); latest card expiry {ends.max()}",
        }))
    rows.sort(key=lambda r: r["Company name"].lower())
    return rows


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else download(RAW)
    rows = build(src)
    print(len(rows), "rows ->", save("DLD Broker Offices", rows))
