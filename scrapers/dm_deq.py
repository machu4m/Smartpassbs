"""Dubai Municipality registered consultants & contractors (Dubai Engineering Qualification system).

Reads the two Dubai Pulse / Data Dubai open datasets:
  dm_deq_corporates-open               company registry: name, DED licence, email, phone, fax, address
  dm_deq_corporate_practice_permit-open DM practice permits: activity (consultant/contractor), status, expiry

Dubai Pulse now redirects to https://data.dubai ; the CSVs are downloaded from the dataset pages there
(sign-in needed) or via its API with a key. Put the files in:
  output/raw/dm_corporates/*.csv  and  output/raw/dm_practice_permit/*.csv
The newest file in each folder is used.

One row per company holding at least one DM practice permit. Mobiles are left out (office numbers only).
Usage: python3 scrapers/dm_deq.py
"""
import datetime
import glob
import os

import pandas as pd

from common import landlines, row, save

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "..", "output", "raw")
LINK = "https://www.dubaipulse.gov.ae/data/dm-deq/dm_deq_corporates-open"
ACTIVITY = {"1": "Engineering consultant", "2": "Contractor", "3": "Ready-mix / precast supplier"}
STATUS_RANK = {"ACTIVE": 0, "PARTIALLY_SUSPENDED": 1, "FULLY_SUSPENDED": 2, "INACTIVE": 3}


def newest(folder):
    files = sorted(glob.glob(os.path.join(RAW, folder, "*.csv")), key=os.path.getmtime)
    if not files:
        raise SystemExit(f"No CSV in output/raw/{folder}/ - download it from data.dubai first (see docstring).")
    return files[-1]


def key(v):
    return str(int(float(v)))


def best_permit(g):
    """The permit that best describes the company now: best status, then latest expiry."""
    g = g.assign(_r=g.status_desc_en.map(STATUS_RANK).fillna(9)).sort_values(["_r", "expiry_date"], ascending=[True, False])
    return g.iloc[0]


def build(corp_csv, permit_csv):
    corps = pd.read_csv(corp_csv, dtype=str).fillna("")
    permits = pd.read_csv(permit_csv, dtype=str).fillna("")
    corps["k"] = corps.id.map(key)
    permits["k"] = permits.corp_id.map(key)
    permits["act"] = permits.mac_code.map(lambda v: ACTIVITY.get(key(v), "") if v else "")
    today = datetime.date.today().isoformat()
    by_corp = {k: g for k, g in permits.groupby("k")}
    rows = []
    for c in corps[corps.k.isin(by_corp)].itertuples():
        g = by_corp[c.k]
        p = best_permit(g)
        acts = [a for a in ACTIVITY.values() if a in set(g.act)]
        status = p.status_desc_en or "UNKNOWN"
        exp = (p.expiry_date or "")[:10]
        note = f"Permit status: {status}"
        if exp:
            note += f" (expiry {exp}{', past date' if exp < today else ''})"
        engineers = int(float(p.accredited_engineers or 0))
        if engineers:
            note += f"; accredited engineers: {engineers}"
        name_en = c.description_en.strip() or p.name_en.strip()
        name_ar = c.description_ar.strip() or p.name_ar.strip()
        if name_ar:
            note += f"; Arabic name: {name_ar}" if name_en else "; registered with an Arabic name only"
        r = row(**{
            "Company name": name_en or name_ar,
            "Category": " & ".join(acts) or "DM registered engineering firm",
            "Source": "Dubai Municipality (DEQ, Dubai Pulse open data)",
            "Licence no.": f"DED {c.license_no}" if c.license_no else "",
            "Email": c.email_id.strip().lower(),
            "Phone": " | ".join(landlines(c.telephone, area="4")),
            "Fax": " | ".join(landlines(c.fax_no, area="4")),
            "Address": c.postal_address,
            "Source page link": LINK,
            "Notes": note,
        })
        r["_rank"] = STATUS_RANK.get(status, 9)
        rows.append(r)
    rows.sort(key=lambda r: (r.pop("_rank"), r["Company name"].lower()))
    return rows


if __name__ == "__main__":
    rows = build(newest("dm_corporates"), newest("dm_practice_permit"))
    print(len(rows), "rows ->", save("DM Contractors & Consultants", rows))
