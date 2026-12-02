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
