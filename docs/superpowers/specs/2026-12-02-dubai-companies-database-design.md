# Dubai companies database — design (approved 2026-12-02)

**Why:** Official DET awareness program; needs a list of registered Dubai companies with their publicly listed contact details.

**Goals:** One Excel workbook, one sheet per source plus "All companies", common columns
(see `scrapers/common.py` COLUMNS). Only details the directories publish; blanks where missing.

**Non-goals:** No LinkedIn scraping, no hidden/private data, no logged-in areas.

**Sources (in order):** DLD (auditors, surveyors, developers, brokers) → Dubai Municipality →
DHA → KHDA → Visit Dubai → DMCC. Fallback: Dubai Pulse, UAE National Economic Register, DIFC register.

**Approach:** One small script per source, run one at a time, results reviewed after each.
Plain HTML pages via `requests`; script-loaded pages (DLD brokers/developers, Visit Dubai) via the
pre-installed Playwright browser. Output kept out of git (`output/`), copied to Google Drive "Claude Outputs".
