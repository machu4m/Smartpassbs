// Use the DLD Open Data page's own "Export CSV" button and save the file it returns.
// Usage: node dld_opendata_export.js <tab: broker|developer> <out.csv>
const { chromium } = require('playwright');
const [tab, out] = process.argv.slice(2);
(async () => {
  const b = await chromium.launch(process.env.PW_CHANNEL ? { channel: process.env.PW_CHANNEL } : {}); const ctx = await b.newContext({ acceptDownloads: true }); const p = await ctx.newPage();
  await p.goto('https://dubailand.gov.ae/en/open-data/real-estate-data/', { waitUntil: 'networkidle', timeout: 90000 });
  await p.locator(`[href="#${tab}"]`).first().click({ force: true }); await p.waitForTimeout(1500);
  const resp = p.waitForResponse(r => r.url().includes('/open-data/') && r.url().includes('/export/csv'), { timeout: 400000 });
  const dl = p.waitForEvent('download', { timeout: 400000 }).catch(() => null);
  await p.locator(`#${tab} .js-ExportCsv`).first().click({ force: true });
  const r = await resp;
  console.log('export status', r.status(), r.headers()['content-type']);
  const d = await Promise.race([dl, new Promise(res => setTimeout(() => res(null), 15000))]);
  if (d) { await d.saveAs(out); }
  else { require('fs').writeFileSync(out, await r.body()); }
  console.log('saved', out);
  await b.close();
})();
