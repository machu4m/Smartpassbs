"""Visit Dubai (Department of Economy and Tourism): restaurants, places to visit and event venues.

Collected with DET's written approval (confirmed by Mashood, 2026-12-03).
  1. node scrapers/visitdubai_pages.js output/raw/visitdubai   saves one JSON per public listing page
  2. python3 scrapers/visitdubai.py                            builds the sheet

Archived listings are left out. Office numbers only (mobiles left out), as in the other sheets.
"""
import glob
import json
import os
import re

from common import clean, landlines, row, save

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "..", "output", "raw", "visitdubai")
KIND = {"Restaurant": "Restaurant", "POI": "Place to visit", "Venue": "Hotel / event venue"}


def names(v):
    v = v if isinstance(v, list) else [v] if v else []
    return [x for x in v if isinstance(x, dict) and x.get("name")]


def website(v):
    url = (v or {}).get("url") or (v or {}).get("href") if isinstance(v, dict) else v
    url = clean(url).rstrip("/")
    if "." not in url or " " in url or "@" in url:
        return ""
    return url if url.lower().startswith("http") else "https://" + url


def email(v):
    v = clean(v).lower()
    return v if re.fullmatch(r"[^@\s,;]+@[^@\s,;]+\.[a-z]{2,}", v) else ""


def build():
    rows = []
    for f in sorted(glob.glob(os.path.join(RAW, "*.json"))):
        d = json.load(open(f))
        # skip archived items and pages that now redirect to a list or article (closed places)
        if d.get("Archived") is True or not d.get("Title") or d.get("template") not in KIND:
            continue
        kind = KIND[d["template"]]
        tags = names(d.get("Tags")) + names(d.get("Category"))
        leisure = [t["name"] for t in tags if "/Main/Leisure/" in t.get("url", "")]
        hoods = [t["name"] for t in tags if "/Neighbourhoods/" in t.get("url", "")]
        area = ([t["name"] for t in names(d.get("Location Tag"))] or hoods or [""])[0]
        sub = next((x for x in leisure if x not in ("Food and Drink",)), "")
        category = kind if not sub or sub == kind + "s" else f"{kind} - {sub}"
        notes = []
        if d.get("Hotel Star Rating"):
            notes.append(f"hotel {names(d['Hotel Star Rating'])[0]['name'] if names(d['Hotel Star Rating']) else ''}".strip())
        if d.get("Michelin star"):
            notes.append("Michelin listed")
        if d.get("TemporarilyClosed") is True:
            notes.append("marked temporarily closed")
        rows.append(row(**{
            "Company name": d["Title"],
            "Category": category,
            "Source": "Visit Dubai (Department of Economy and Tourism)",
            "Website": website(d.get("Website")),
            "Email": email(d.get("Email")),
            "Phone": " | ".join(landlines(*re.split(r"[,/;|]", clean(d.get("Phone"))), area="4")),
            "Address": ", ".join(x.strip() for x in clean(d.get("Address")).split(",") if x.strip()),
            "Area": area,
            "Source page link": d["url"],
            "Notes": "; ".join(notes),
        }))
    rows.sort(key=lambda r: (r["Category"], r["Company name"].lower()))
    return rows


if __name__ == "__main__":
    rows = build()
    print(len(rows), "rows ->", save("Visit Dubai", rows))
