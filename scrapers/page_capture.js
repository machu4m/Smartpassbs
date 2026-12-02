// Open a public page in the browser and save the JSON data the page itself loads.
// Usage: node page_capture.js <page-url> <url-substring-of-data-request> <out.json>
const { chromium } = require('playwright');
const [url, match, out] = process.argv.slice(2);
(async () => {
  const b = await chromium.launch(process.env.PW_CHANNEL ? { channel: process.env.PW_CHANNEL } : {}); const p = await b.newPage();
  let data = null;
  p.on('response', async r => { if (r.url().includes(match)) { try { data = await r.json(); } catch (e) {} } });
  await p.goto(url, { waitUntil: 'networkidle', timeout: 90000 });
  await p.waitForTimeout(2000);
  await b.close();
  if (!data) { console.error('no data captured'); process.exit(1); }
  require('fs').writeFileSync(out, JSON.stringify(data));
  console.log('saved', out);
})();
