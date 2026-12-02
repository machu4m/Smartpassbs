"""Sheets from data.dubai open-data CSV downloads (signed in by Mac, 2026-12-03).

Files live in output/raw/dataportal/:
  school_search_*.csv, dubai_private_schools_*.csv  -> KHDA Schools
  hep_search_*.csv                                  -> KHDA Higher Education
  ti_search_*.csv                                   -> KHDA Training Institutes
  animal_hospitals_and_clinics_*.csv                -> Veterinary Clinics
  sheryan_facility_detail_*.csv                     -> fills blank phone/website in DHA Health Facilities

Run: .venv/bin/python -I scrapers/dataportal.py
"""
import glob
import os
import re
import shutil
import sys
import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd  # noqa: E402
from common import OUT, clean, landlines, row, save  # noqa: E402

RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "output", "raw", "dataportal")
KHDA = "KHDA (data.dubai open data)"
EMAIL = re.compile(r"[\w.+'-]+@[\w-]+(?:\.[\w-]+)+")
JUNK_EMAIL_DOMAINS = {"a.com"}


def load(prefix):
    files = sorted(glob.glob(os.path.join(RAW, prefix + "*.csv")))
    return pd.read_csv(files[-1], dtype=str).fillna("") if files else None


def kid(v):
    return clean(v).removesuffix(".00")


def year(v):
    v = clean(v)
    return v[:4] if re.match(r"(19|20)\d\d-", v) else ""


def site(v):
    v = clean(v).replace("\\", "/")
    if not re.search(r"[a-z]\.[a-z]", v, re.I):
        return ""
    return v if v.lower().startswith("http") else "https://" + v


def emails(*vals):
    out = []
    for v in vals:
        for e in EMAIL.findall(str(v)):
            e = e.lower()
            if e.split("@")[1] not in JUNK_EMAIL_DOMAINS and e not in out:
                out.append(e)
    return "; ".join(out)


def area(v):
    v = clean(v)
    return v.title() if v.isupper() else v


def num(v):
    v = clean(v).removesuffix(".00")
    return f"{int(v):,}" if v.isdigit() and int(v) > 0 else ""


def notes(*parts):
    return "; ".join(p for p in parts if p)


def schools():
    s, p = load("school_search_"), load("dubai_private_schools_")
    grades = {kid(r.educationcenterid): r for r in p.itertuples()} if p is not None else {}
    rows, seen = [], set()
    for r in s.itertuples():
        i = kid(r.educationcenterid)
        seen.add(i)
        g = grades.get(i)
        rating = clean(r.overallperformanceen)
        rows.append(row(**{
            "Company name": r.name_eng, "Category": f"School - {clean(r.curriculumen)}".rstrip(" -"),
            "Source": KHDA, "Website": site(r.web_address), "Email": emails(r.email),
            "Phone": "; ".join(landlines(r.telephone, area="4")), "Fax": "; ".join(landlines(r.fax, area="4")),
            "Address": notes(clean(r.address) if not re.fullmatch(r"[\d\s-]+", clean(r.address)) else "",
                             f"PO Box {clean(r.pobox)}" if clean(r.pobox).strip("0") else ""),
            "Area": area(r.areaen),
            "Notes": notes(f"KHDA ID {i}", f"Rating {rating} ({clean(r.inspectionyear)})" if rating else "",
                           f"{num(r.studentcount) or num(g.students if g is not None else '')} students"
                           if num(r.studentcount) or (g is not None and num(g.students)) else "",
                           f"Grades {clean(g.grades_years)}" if g is not None else "",
                           f"Founded {year(r.establishedon)}" if year(r.establishedon) else ""),
        }))
    for i, g in grades.items():
        if i in seen:
            continue
        rows.append(row(**{
            "Company name": g.name_eng, "Category": f"School - {clean(g.curriculumen)}", "Source": KHDA,
            "Area": area(g.location),
            "Notes": notes(f"KHDA ID {i}", f"Rating {clean(g.school_rating)}" if clean(g.school_rating) else "",
                           f"{num(g.students)} students" if num(g.students) else "", f"Grades {clean(g.grades_years)}"),
        }))
    return rows


def institutions(prefix, category):
    rows = []
    for r in load(prefix).drop_duplicates("educationcenterid").itertuples():
        if not clean(r.name_eng):
            continue
        extra = []
        if category.startswith("University"):
            c = clean(r.country)
            extra = [f"Home country {(c.title() if c.isupper() else c).replace('(Uk)', '(UK)')}" if c else "",
                     clean(r.hepqualityassuranceen),
                     f"{num(r.hepnumber_students)} students" if num(r.hepnumber_students) else ""]
        rows.append(row(**{
            "Company name": r.name_eng, "Category": category, "Source": KHDA,
            "Website": site(r.web_address), "Email": emails(r.email),
            "Phone": "; ".join(landlines(*str(r.telephone).split(","), area="4")),
            "Fax": "; ".join(landlines(r.fax, area="4")),
            "Address": notes(clean(r.address), f"PO Box {clean(r.pobox)}" if clean(r.pobox).strip("0") else ""),
            "Area": area(r.areaen),
            "Notes": notes(f"KHDA ID {kid(r.educationcenterid)}", *extra,
                           f"Founded {year(r.establishedon)}" if year(r.establishedon) else ""),
        }))
    return rows


def vets():
    """The vet file's columns are often shifted (emails in the address column etc.),
    so each value is sorted by what it looks like."""
    rows, seen = [], set()
    for r in load("animal_hospitals_and_clinics_").itertuples():
        name = clean(str(r.premise_name).replace("_", " "))
        vals = [r.addresss, r.email_address, r.phone_number]
        mail = emails(*vals)
        if not name or mail.endswith("@dm.gov.ae"):  # a named official, not a clinic
            continue
        plain = [clean(v) for v in vals if clean(v) and not EMAIL.search(str(v))]
        phones = landlines(*[v for v in plain if not re.search(r"[A-Za-z]", v)
                             and sum(ch.isdigit() for ch in v) >= 7], area="4")
        addr = next((v for v in plain if re.search(r"[A-Za-z]", v)
                     and v.lower() not in {"dubai", name.lower()}), "")
        key = (name.lower(), mail)
        if key in seen:
            continue
        seen.add(key)
        rows.append(row(**{
            "Company name": name, "Category": "Veterinary clinic",
            "Source": "Animal hospitals and clinics (data.dubai open data)",
            "Email": mail, "Phone": "; ".join(phones), "Address": addr,
        }))
    return rows


def enrich_dha():
    s = load("sheryan_facility_detail_")
    dha = pd.read_excel(OUT, sheet_name="DHA Health Facilities", dtype=str).fillna("")
    by_id = {clean(r.id): r for r in s.itertuples()}
    ids = dha["Notes"].str.extract(r"DHA facility ID (\d+)")[0].fillna("")
    phones = sites = 0
    for i, fid in ids.items():
        r = by_id.get(fid)
        if r is None:
            continue
        if not dha.at[i, "Phone"]:
            p = "; ".join(landlines(r.telephone1, r.telephone2, area="4"))
            if p:
                dha.at[i, "Phone"], phones = p, phones + 1
        if not dha.at[i, "Website"]:
            w = site(r.website)
            if w:
                dha.at[i, "Website"], sites = w, sites + 1
    print(f"DHA enriched from Sheryan open data: +{phones} phones, +{sites} websites")
    return dha.to_dict("records")


if __name__ == "__main__":
    vdir = os.path.join(os.path.dirname(OUT), "versions")
    os.makedirs(vdir, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M")
    shutil.copy2(OUT, os.path.join(vdir, f"dubai_companies_{stamp}.xlsx"))
    out = {
        "KHDA Schools": schools(),
        "KHDA Higher Education": institutions("hep_search_", "University / higher education"),
        "KHDA Training Institutes": institutions("ti_search_", "Training institute"),
        "Veterinary Clinics": vets(),
        "DHA Health Facilities": enrich_dha(),
    }
    for sheet, rows in out.items():
        path = save(sheet, rows)
        df = pd.DataFrame(rows)
        fill = {c: f"{(df[c] != '').mean():.0%}" for c in ["Email", "Phone", "Website", "Address"]}
        print(sheet, len(rows), fill)
    print(path)
