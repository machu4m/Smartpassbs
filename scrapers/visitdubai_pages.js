// Visit Dubai (Dubai's official tourism site): open each public restaurant, place and event-venue page
// listed in the site's own English sitemap and keep the listing details the page itself carries.
// One small JSON per page goes to <out-dir>; pages already saved are skipped, so it can be rerun.
// Usage: node visitdubai_pages.js <out-dir>
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const outDir = process.argv[2];
const KEEP = ['Title', 'Address', 'Phone', 'Email', 'Website', 'Category', 'Location Tag', 'Tags',
  'TemporarilyClosed', 'Archived', 'Hotel Star Rating', 'Michelin star'];
const WANT = /\/en\/(restaurants|places-to-visit|mice\/venues)\/[^/]+$/;

function slim(v) {   // keep values and names, drop the heavy nested taxonomy data
  if (Array.isArray(v)) return v.map(slim);
  if (v && typeof v === 'object') {
    if ('value' in v) return v.value;
    if ('name' in v) return { name: v.displayName || v.name, url: v.url };
  }
  return v;
}

(async () => {
  fs.mkdirSync(outDir, { recursive: true });
  const b = await chromium.launch(process.env.PW_CHANNEL ? { channel: process.env.PW_CHANNEL } : {});
  const p = await b.newPage();
  await p.goto('https://www.visitdubai.com/en-sitemap.xml', { timeout: 90000 });
  const urls = [...new Set(((await p.content()).match(/<loc>[^<]+/g) || []).map(x => x.slice(5).trim()))].filter(u => WANT.test(u));
  console.log(urls.length, 'listing pages in the sitemap');
  let done = 0, failed = 0;
  for (const u of urls) {
    const file = path.join(outDir, u.split('/en/')[1].replace(/\//g, '__') + '.json');
    if (fs.existsSync(file)) { done++; continue; }
    try {
      await p.goto(u, { waitUntil: 'domcontentloaded', timeout: 60000 });
      const route = JSON.parse(await p.locator('#__NEXT_DATA__').textContent()).props.pageProps.layoutData.sitecore.route;
      const f = route.fields || {};
      const rec = { url: u, template: route.templateName };
      for (const k of KEEP) if (k in f) rec[k] = slim(f[k]);
      fs.writeFileSync(file, JSON.stringify(rec));
      done++;
    } catch (e) { failed++; console.log('failed', u, String(e).slice(0, 120)); }
    if ((done + failed) % 100 === 0) console.log('pages', done + failed, 'of', urls.length);
    await p.waitForTimeout(800);   // be gentle with the site
  }
  console.log('saved', done, 'failed', failed);
  await b.close();
})();
