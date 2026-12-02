// List every facility in the DHA Dubai Medical Registry using the page's own controls:
// open the Facilities tab, choose 100 results per page, then press "Next" until the last page.
// Saves the facility lists the page loads (id, name, category, area) as one JSON array.
// Usage: node dha_list.js <out.json>
const { chromium } = require('playwright');
const fs = require('fs');
const out = process.argv[2];
const HOME = 'https://services.dha.gov.ae/sheryan/wps/portal/home/medical-directory';

(async () => {
  const b = await chromium.launch(process.env.PW_CHANNEL ? { channel: process.env.PW_CHANNEL } : {}); const p = await b.newPage({ viewport: { width: 1280, height: 900 } });
  const seen = new Map(); let total = null; let last = 0;
  p.on('response', async r => {
    if (!r.url().includes('medicaldirectoryfacilitysearch')) return;
    try {
      const j = await r.json(); const f = JSON.parse(j.facilitiesSearch.facilities);
      if (f.total != null) total = Number(f.total);
      for (const x of f.facilitiesDTO || []) { delete x.facilityImage; seen.set(x.facilityId, x); }
      last = Date.now();
    } catch (e) {}
  });
  const settle = async () => { const t = Date.now(); while (Date.now() - t < 60000) { await p.waitForTimeout(700); if (last && Date.now() - last > 1500 && !(await p.locator('.loader:visible, #loader:visible').count())) return; } };
  const first = p.waitForResponse(r => r.url().includes('medicaldirectoryfacilitysearch'), { timeout: 120000 });
  await p.goto(HOME, { waitUntil: 'domcontentloaded', timeout: 120000 });
  await p.waitForTimeout(8000);
  await p.locator('#facilitiesTab').evaluate(e => e.click());   // the page's own "Facilities" tab
  await first; await settle();
  console.log('first load:', seen.size);
  last = 0; await p.selectOption('#resultPerPage', '100', { force: true }); await settle();
  console.log('total on site:', total, 'first page:', seen.size);
  for (let i = 0; i < 400; i++) {
    const next = p.locator('#table_next');
    if (!(await next.count()) || (await next.getAttribute('class') || '').includes('disabled')) break;
    const before = seen.size; last = 0;
    await next.evaluate(e => e.click());   // the page's own Next link
    await settle();
    if (seen.size === before) { last = 0; await next.evaluate(e => e.click()); await settle(); }   // one retry
    if (i % 10 === 0) console.log('page', i + 2, 'facilities', seen.size);
    if (seen.size === before) break;
  }
  fs.writeFileSync(out, JSON.stringify([...seen.values()]));
  console.log('saved', seen.size, 'facilities (site says', total, ') ->', out);
  await b.close();
})();
