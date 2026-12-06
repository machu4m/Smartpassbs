"""Contacts workbook: one row per email, with public mobile numbers (no landlines).

Mac's choices (2026-12-06): every sector, email required, mobiles instead of office numbers,
one row per email (branches sharing an email are merged). DLD broker offices have no email
in DLD's data, so none qualify. LinkedIn and employee counts aren't in any source.

Reads output/dubai_companies.xlsx plus the raw files for mobiles. Writes output/dubai_contacts.xlsx.
Run: .venv/bin/python -I scrapers/contacts.py
"""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pandas as pd  # noqa: E402
from bs4 import BeautifulSoup  # noqa: E402
from common import OUT, uae_phone  # noqa: E402

RAW = os.path.join(HERE, "..", "output", "raw")
DEST = os.path.join(HERE, "..", "output", "dubai_contacts.xlsx")
SECTOR = {
    "DLD Auditors": "Real estate services", "DLD Surveyors": "Real estate services",
    "DLD Developers": "Real estate developer", "DLD Broker Offices": "Real estate brokerage",
    "DM Cleaning": "Cleaning services", "DM Contractors & Consultants": "Construction & engineering",
    "DHA Health Facilities": "Healthcare", "Visit Dubai": "Hospitality & tourism",
    "KHDA Schools": "Education - school", "KHDA Higher Education": "Education - university",
    "KHDA Training Institutes": "Training institute", "Veterinary Clinics": "Veterinary",
}
COLS = ["Company name", "Sector", "Category", "Contact person", "Contact title", "Email", "Mobile",
        "Website", "Location", "Area", "Other names sharing this email", "Source"]


def mobiles(*vals):
    out = []
    for v in vals:
        for part in re.split(r"[,/;|]| or ", str(v or "")):
            n, mob = uae_phone(part)
            if n and mob and n not in out:
                out.append(n)
    return out


def latest(pattern):
    f = sorted(glob.glob(os.path.join(RAW, pattern)))
    return pd.read_csv(f[-1], dtype=str).fillna("") if f else pd.DataFrame()


def lookups():
    m = {}

    def add(key, nums):
        if nums:
            m.setdefault(key, [])
            m[key] += [n for n in nums if n not in m[key]]

    # DM engineering firms: mobile_no and telephone, keyed by DED licence
    for r in latest("dm_corporates/*.csv").itertuples():
        if r.license_no:
            add(("lic", f"DED {r.license_no}"), mobiles(r.mobile_no, r.telephone))
    # DHA: detail page phone + Sheryan open data, keyed by facility ID
    for f in glob.glob(os.path.join(RAW, "dha", "pages", "*.html")):
        el = BeautifulSoup(open(f, encoding="utf-8", errors="ignore").read(), "html.parser").select_one("#viewPhone")
        if el:
            add(("dha", os.path.basename(f)[:-5]), mobiles(el.get_text()))
    for r in latest("dataportal/sheryan_facility_detail_*.csv").itertuples():
        add(("dha", r.id), mobiles(r.telephone1, r.telephone2))
    # KHDA: telephone and mobile, keyed by KHDA ID
    for p in ("school_search_", "hep_search_", "ti_search_"):
        for r in latest(f"dataportal/{p}*.csv").to_dict("records"):
            add(("khda", r["educationcenterid"].removesuffix(".00")), mobiles(r.get("telephone"), r.get("mobile")))
    # Vets: every column (they're shifted), keyed by name
    for r in latest("dataportal/animal_hospitals_and_clinics_*.csv").itertuples():
        name = " ".join(str(r.premise_name).replace("_", " ").split()).lower()
        add(("vet", name), mobiles(r.addresss, r.email_address, r.phone_number))
    # Visit Dubai: raw page JSON, keyed by page path
    for f in glob.glob(os.path.join(RAW, "visitdubai", "*.json")):
        add(("vd", os.path.basename(f)[:-5]), mobiles(json.load(open(f)).get("Phone")))
    return m


def row_mobiles(sheet, r, m):
    keys = []
    notes, lic, link = r["Notes"], r["Licence no."], r["Source page link"]
    if lic:
        keys.append(("lic", lic))
    if (k := re.search(r"DHA facility ID (\d+)", notes)):
        keys.append(("dha", k.group(1)))
    if (k := re.search(r"KHDA ID (\d+)", notes)):
        keys.append(("khda", k.group(1)))
    if sheet == "Veterinary Clinics":
        keys.append(("vet", r["Company name"].lower()))
    if "visitdubai.com/en/" in link:
        keys.append(("vd", link.split("/en/", 1)[1].strip("/").replace("/", "__")))
    out = mobiles(r["Phone"])  # some sheets (DLD developers, DM cleaning) kept mobiles already
    for k in keys:
        out += [n for n in m.get(k, []) if n not in out]
    return out


def location(r):
    addr, area = r["Address"], r["Area"]
    return addr if not area or area.lower() in addr.lower() else ", ".join(p for p in (addr, area) if p)


def main():
    m = lookups()
    sheets = pd.read_excel(OUT, sheet_name=None, dtype=str)
    sheets.pop("All companies", None)
    groups = {}
    for sheet, df in sheets.items():
        for r in df.fillna("").to_dict("records"):
            email = r["Email"].strip().lower()
            if "@" not in email or not r["Company name"].strip() or email.endswith("@dm.gov.ae"):
                continue  # dm.gov.ae = a Municipality officer's email filed instead of the company's
            key = re.split(r"[;,\s]+", email)[0]
            rec = {
                "Company name": r["Company name"], "Sector": SECTOR.get(sheet, sheet), "Category": r["Category"],
                "Contact person": r["Contact person"], "Contact title": r["Contact title"], "Email": email,
                "Mobile": row_mobiles(sheet, r, m), "Website": r["Website"], "Location": location(r),
                "Area": r["Area"], "Source": r["Source"], "_others": [],
            }
            g = groups.get(key)
            if g is None:
                groups[key] = rec
                continue
            # merge a branch into the first row with this email
            if rec["Company name"].lower() != g["Company name"].lower() and rec["Company name"] not in g["_others"]:
                g["_others"].append(rec["Company name"])
            g["Mobile"] += [n for n in rec["Mobile"] if n not in g["Mobile"]]
            same = rec["Sector"] == g["Sector"]
            for c in ("Contact person", "Contact title", "Website", "Location", "Area"):
                if not g[c] and (same or c not in ("Contact person", "Contact title")):
                    g[c] = rec[c]
    # a mobile listed for more than 5 different emails is an agent's number, not the company's
    from collections import Counter
    uses = Counter(n for g in groups.values() for n in g["Mobile"])
    shared = {n for n, c in uses.items() if c > 5}
    print("agent-style mobiles dropped:", len(shared), "used on", sum(uses[n] for n in shared), "rows")
    rows = []
    for g in groups.values():
        g["Mobile"] = [n for n in g["Mobile"] if n not in shared]
        others = g.pop("_others")
        g["Mobile"] = " | ".join(g["Mobile"][:3])
        g["Other names sharing this email"] = f"{len(others)} more: " + "; ".join(others[:10]) + (" ..." if len(others) > 10 else "") if others else ""
        rows.append(g)
    df = pd.DataFrame(rows, columns=COLS)
    df["_m"] = df.Mobile.eq("")
    df = df.sort_values(["Sector", "_m", "Company name"], key=lambda s: s.str.lower() if s.dtype == object else s).drop(columns="_m")
    summary = (df.assign(**{"With mobile": df.Mobile.ne(""), "With contact person": df["Contact person"].ne(""),
                            "With website": df.Website.ne("")})
               .groupby("Sector").agg(Companies=("Email", "size"), **{c: (c, "sum") for c in
                                      ["With mobile", "With contact person", "With website"]}).reset_index())
    summary.loc[len(summary)] = ["Total", len(df), df.Mobile.ne("").sum(), df["Contact person"].ne("").sum(), df.Website.ne("").sum()]
    with pd.ExcelWriter(DEST, engine="openpyxl") as xw:
        df.to_excel(xw, sheet_name="Contacts", index=False)
        summary.to_excel(xw, sheet_name="Summary", index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            for col in ws.columns:
                w = max(len(str(c.value or "")) for c in col[:300])
                ws.column_dimensions[col[0].column_letter].width = min(max(w, 10), 45)
    print(summary.to_string(index=False))
    print(os.path.abspath(DEST))


if __name__ == "__main__":
    main()
