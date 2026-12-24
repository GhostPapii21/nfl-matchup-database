// Drives every control of both boards from file:// with the network off. Usage: node drive_boards.js jobs.json
// jobs: [{file, kind: "tactical"|"rushing", width, height, screenshot?}]  ->  one JSON result per job on stdout.
const fs = require('fs');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) { console.log('NO_PLAYWRIGHT'); process.exit(0); }
const TABS = { tactical: ['Field', 'Zones', 'QB', 'Routes', 'Packages'], rushing: ['Team usage', 'DEF weakness', 'Combined'] };
(async () => {
  const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  let browser;
  try { browser = await chromium.launch({ args: ['--no-sandbox'] }); }
  catch (e) {
    try { browser = await chromium.launch({ executablePath: '/opt/pw-browsers/chromium', args: ['--no-sandbox'] }); }
    catch (e2) { console.log('NO_CHROMIUM'); process.exit(0); }
  }
  const out = [];
  for (const j of jobs) {
    const ctx = await browser.newContext({ viewport: { width: j.width, height: j.height }, offline: true, deviceScaleFactor: j.screenshot ? 2 : 1 });
    const page = await ctx.newPage();
    const r = { file: j.file, kind: j.kind, width: j.width, errors: [], requests: [], teams: {}, checks: {} };
    page.on('pageerror', e => r.errors.push(String(e)));
    page.on('console', m => { if (m.type() === 'error') r.errors.push(m.text()); });
    page.on('request', q => { if (!/^(file|data):/.test(q.url())) r.requests.push(q.url()); });
    await page.goto('file://' + j.file);
    if (j.screenshot) await page.screenshot({ path: j.screenshot, fullPage: true });
    r.title = await page.locator('.title').innerText();
    r.checks.component = await page.locator('meta[content^="ghost6_"]').first().getAttribute('content');
    const codes = await page.locator('[data-team]').evaluateAll(a => a.map(b => b.dataset.team));
    for (const code of codes) {
      await page.locator(`[data-team="${code}"]`).click();
      const seen = {};
      for (const tab of TABS[j.kind]) {
        await page.getByRole('tab', { name: tab, exact: true }).click();
        seen[tab] = { selected: await page.getByRole('tab', { name: tab, exact: true }).getAttribute('aria-selected'), html: (await page.locator('#active-panel').innerHTML()).length,
                      text: await page.locator('#active-panel').innerText(), markup: await page.locator('#active-panel').innerHTML() };
        if (tab === 'Zones') seen[tab].zones = await page.locator('#active-panel .zone').count();
      }
      if (j.kind === 'rushing') {
        const ids = await page.locator('#rb-select option').evaluateAll(a => a.map(o => o.value));
        const stats = [];
        for (const id of ids) { await page.locator('#rb-select').selectOption(id); stats.push(await page.locator('.back').innerText()); }
        Object.assign(seen, { runners: ids.length, backs: stats, lanes: await page.locator('.lanes .lane').count(), heat_cells: await page.locator('.heatmap .cell').count() });
      }
      r.teams[code] = { selected: await page.locator(`[data-team="${code}"]`).getAttribute('aria-selected'), tabs: seen };
    }
    r.checks.tooltips = await page.locator('.person b[title]').count() || (j.kind === 'tactical' ? -1 : 0);
    const n = await page.locator('details').count();
    for (let i = 0; i < n; i++) if (await page.locator('details').nth(i).locator('> summary').isVisible()) await page.locator('details').nth(i).locator('> summary').click();
    r.checks.sections_open = await page.locator('details[open]').count();
    r.checks.overflow_px = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    r.checks.evidence = await page.getByText('RESEARCH ONLY').count();
    out.push(r);
    await ctx.close();
  }
  await browser.close();
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
