"""Dubai Health Authority licensed facilities (clinics, hospitals, pharmacies, labs, optical and more).

Source: DHA Dubai Medical Registry (Sheryan), a public directory.
  1. node scrapers/dha_list.js output/raw/dha/list.json   lists every facility with the page's own paging
  2. python3 scrapers/dha.py                               reads each facility's public detail page

Detail pages are cached in output/raw/dha/pages/ so a rerun only fetches what is missing.
Office numbers only (mobiles left out), as in the other sheets.
"""
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

import requests
from bs4 import BeautifulSoup

from common import UA, clean, landlines, row, save

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "..", "output", "raw", "dha")
PAGES = os.path.join(RAW, "pages")
DETAIL = "https://services.dha.gov.ae/sheryan/wps/portal/home/medical-directory/facility-details?facilityId="
SESSION = requests.Session()
SESSION.headers.update(UA)


def get_page(fid):
    path = os.path.join(PAGES, f"{fid}.html")
    if os.path.exists(path) and os.path.getsize(path) > 5000:
        return open(path, encoding="utf-8").read()
    for attempt in range(4):
        try:
            r = SESSION.get(DETAIL + fid, timeout=40)
            if r.status_code == 200 and 'id="facilityName"' in r.text:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(r.text)
                return r.text
        except requests.RequestException:
            pass
        time.sleep(2 * (attempt + 1))
    return ""


def labelled(soup, label):
    """Text of the value paragraph next to a 'label-1' heading."""
    for p in soup.select("p.label-1"):
        if " ".join(p.get_text().split()).lower() == label.lower():
            v = p.find_next_sibling("p")
            return " ".join(v.get_text(" ").split()) if v else ""
    return ""


def website(v):
    v = clean(v).strip("/ ")
    if "." not in v or "@" in v or " " in v:
        return ""
    return v if v.lower().startswith("http") else "https://" + v


def email(v):
    v = clean(v).lower()
    return v if re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", v) else ""


def address(soup):
    p = next((p for p in soup.select("p.label-1") if p.get_text().strip() == "Full Address"), None)
    if not p:
        return ""
    v = p.find_next_sibling("p")
    parts = [x.strip() for x in (v.get_text(" ") if v else "").replace("\n", " ").split(",")]
    parts = [" ".join(x.split()) for x in parts]
    out = []
    for x in parts:
        if x and not re.fullmatch(r"[0-9.\- ]{1,4}|DXB|null|NA", x, re.I) and x not in out:
            out.append(x)
    return ", ".join(out)


def parse(item, html):
    s = BeautifulSoup(html, "lxml")
    name = " ".join((s.select_one("#facilityName") or s).get_text().split()) if html else ""
    name = name or " ".join(item["facilityName"].split())
    director = ""
    md = next((p for p in s.select("p.label-1") if "Medical Director" in p.get_text()), None)
    if md:
        d = md.find_parent("div").select_one(".director-content p.label-1")
        director = " ".join(d.get_text().split()) if d else ""
    founded = labelled(s, "Founded (In Dubai)")
    notes = [f"DHA facility ID {item['facilityId']}"]
    if founded and founded.isdigit():
        notes.append(f"founded in Dubai {founded}")
    if item.get("facilityAddOn"):
        notes.append(f"add-ons: {item['facilityAddOn']}")
    if not html:
        notes.append("detail page did not load")
    phone_raw = s.select_one("#viewPhone").get_text() if s.select_one("#viewPhone") else ""
    phones = landlines(*re.split(r"[,/;|]| or ", phone_raw), area="4")
    return row(**{
        "Company name": name,
        "Category": labelled(s, "Category") or item.get("facilityCategory", ""),
        "Source": "Dubai Health Authority (Dubai Medical Registry)",
        "Licence no.": "",
        "Website": website(s.select_one("#viewWebsite").get_text() if s.select_one("#viewWebsite") else ""),
        "Email": email(s.select_one("#viewEmail").get_text() if s.select_one("#viewEmail") else ""),
        "Phone": " | ".join(phones),
        "Address": address(s),
        "Area": " ".join(item.get("facilityLocation", "").split()).title(),
        "Contact person": director,
        "Contact title": "Medical Director" if director else "",
        "Source page link": DETAIL + item["facilityId"],
        "Notes": "; ".join(notes),
    })


def main():
    os.makedirs(PAGES, exist_ok=True)
    items = json.load(open(os.path.join(RAW, "list.json")))
    print(len(items), "facilities listed")
    done = [0]

    def work(it):
        html = get_page(it["facilityId"])
        done[0] += 1
        if done[0] % 250 == 0:
            print("  pages", done[0])
        return parse(it, html)

    with ThreadPoolExecutor(4) as ex:
        rows = list(ex.map(work, items))
    rows.sort(key=lambda r: (r["Category"].lower(), r["Company name"].lower()))
    missing = sum("did not load" in r["Notes"] for r in rows)
    print(len(rows), "rows,", missing, "without detail page ->", save("DHA Health Facilities", rows))


if __name__ == "__main__":
    main()
