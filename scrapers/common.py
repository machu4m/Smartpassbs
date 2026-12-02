"""Shared schema, fetching and Excel output for the Dubai companies database."""
import datetime
import os

import pandas as pd
import requests

COLUMNS = [
    "Company name", "Category", "Source", "Licence no.", "Website", "Email",
    "Phone", "Fax", "Address", "Area", "Contact person", "Contact title",
    "Source page link", "Date collected", "Notes",
]
EMPTY = {"not applicable", "n/a", "na", "-", "none", "null"}
OUT = os.path.join(os.path.dirname(__file__), "..", "output", "dubai_companies.xlsx")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}


def fetch(url):
    r = requests.get(url, headers=UA, timeout=30)
    r.raise_for_status()
    return r.text


def clean(v):
    v = " ".join(str(v or "").split())
    return "" if v.lower() in EMPTY else v


def uae_phone(v, area=""):
    """Normalise a UAE number. Returns (formatted, is_mobile); ("", False) if unusable.
    area: dialling code to add to 7-digit local numbers (e.g. "4" for Dubai)."""
    d = "".join(ch for ch in str(v or "") if ch.isdigit())
    for p in ("00971", "971"):
        if d.startswith(p):
            d = d[len(p):]
            break
    d = d.lstrip("0")
    if area and len(d) == 7 and d[0] in "2345678":
        d = area + d
    if d.startswith("5"):
        return (f"+971 {d[:2]} {d[2:5]} {d[5:]}", True) if len(d) == 9 else ("", False)
    if d.startswith(("800", "600")) and 6 <= len(d) <= 10:
        return f"+971 {d[:3]} {d[3:]}", False
    # landline: area code 2/3/4/6/7/9 + 7 digits, and not a placeholder like 4000 0000
    if len(d) == 8 and d[0] in "234679" and d[1:].strip("0"):
        return f"+971 {d[0]} {d[1:4]} {d[4:]}", False
    return "", False


def landlines(*values, area=""):
    """Office numbers only: drop mobiles and junk, keep order, no repeats."""
    out = []
    for v in values:
        n, mobile = uae_phone(v, area)
        if n and not mobile and n not in out:
            out.append(n)
    return out


def row(**kw):
    r = {c: "" for c in COLUMNS}
    r["Date collected"] = datetime.date.today().isoformat()
    for k, v in kw.items():
        r[k.replace("_", " ") if k not in r else k] = clean(v)
    return r


def save(sheet, rows):
    """Write/replace one source sheet, then rebuild the 'All companies' sheet."""
    sheets = {}
    if os.path.exists(OUT):
        sheets = pd.read_excel(OUT, sheet_name=None, dtype=str)
        sheets.pop("All companies", None)
    sheets[sheet] = pd.DataFrame(rows, columns=COLUMNS)
    allc = pd.concat(sheets.values(), ignore_index=True).fillna("")
    with pd.ExcelWriter(OUT, engine="openpyxl") as xw:
        allc.to_excel(xw, sheet_name="All companies", index=False)
        for name, df in sheets.items():
            df.to_excel(xw, sheet_name=name, index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            for col in ws.columns:
                w = max(len(str(c.value or "")) for c in col[:200])
                ws.column_dimensions[col[0].column_letter].width = min(max(w, 10), 50)
    return os.path.abspath(OUT)
