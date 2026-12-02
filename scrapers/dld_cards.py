"""DLD lists shown as cards on plain pages (auditors, survey companies).

Usage: python3 scrapers/dld_cards.py auditors|surveyors
"""
import sys

from bs4 import BeautifulSoup

from common import fetch, row, save

BASE = "https://dubailand.gov.ae/en/eservices/"
PAGES = {
    "auditors": ("certified-auditors/certified-auditors-list/", "Auditor"),
    "surveyors": ("certified-survey-companies/certified-survey-companies-list/", "Survey company"),
}


def cf_decode(hexstr):
    """Decode a Cloudflare-protected email (data-cfemail)."""
    key = int(hexstr[:2], 16)
    return "".join(chr(int(hexstr[i:i + 2], 16) ^ key) for i in range(2, len(hexstr), 2))


def field(card, icon):
    i = card.select_one(f"i.{icon}")
    if not i:
        return ""
    box = i.parent
    cf = box.select_one("[data-cfemail]")
    if cf:
        return cf_decode(cf["data-cfemail"])
    return box.get("aria-label") or box.get_text(" ", strip=True)


def parse(html, url, kind):
    soup = BeautifulSoup(html, "html.parser")
    tabs = {a["href"].lstrip("#"): a.get_text(" ", strip=True)
            for a in soup.select("a[role=tab], a.nav-link[href^='#']") if len(a["href"]) > 1}
    rows = []
    for card in soup.select(".card-detail"):
        pane = card.find_parent(lambda t: t.get("id") in tabs)
        sub = tabs[pane["id"]] if pane else ""
        name = card.select_one(".service-name")
        rows.append(row(**{
            "Company name": name.get("aria-label") or name.get_text(strip=True),
            "Category": f"{kind} - {sub}" if sub else kind,
            "Source": "Dubai Land Department",
            "Website": field(card, "icon-m_captive_portal"),
            "Email": field(card, "icon-m_mail"),
            "Phone": field(card, "icon-m_call"),
            "Fax": field(card, "icon-m_fax"),
            "Address": field(card, "icon-m_pin_drop"),
            "Source page link": url,
        }))
    return merge(rows)


def merge(rows):
    """One row per company; a company listed under several tabs keeps all of them."""
    out = {}
    for r in rows:
        if "@" not in r["Email"] and r["Email"]:
            r["Notes"], r["Email"] = f"Contact page: {r['Email']}", ""
        key = " ".join(r["Company name"].lower().split())
        if key in out:
            o = out[key]
            o["Category"] += "; " + r["Category"].split(" - ", 1)[-1]
            for c, v in r.items():
                o[c] = o[c] or v
        else:
            out[key] = r
    return list(out.values())


if __name__ == "__main__":
    key = sys.argv[1]
    path, kind = PAGES[key]
    url = BASE + path
    rows = parse(fetch(url), url, kind)
    sheet = f"DLD {key.title()}"
    out = save(sheet, rows)
    print(f"{len(rows)} rows -> sheet '{sheet}' in {out}")
