// Opens every page of the decision board at phone and desktop width, uses each filter, and reports problems as JSON.
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch(), out = [];
  for (const [w, h] of [[390, 844], [1280, 900]]) {
    const p = await b.newPage({ viewport: { width: w, height: h } }), errors = [], net = [];
    p.on('pageerror', e => errors.push(String(e)));
    p.on('request', r => { if (!r.url().startsWith('file:')) net.push(r.url()); });
    await p.goto('file://' + process.argv[2]);
    const n = await p.locator('nav button').count();
    for (let i = 0; i < n; i++) {
      await p.locator('nav button').nth(i).click();
      const before = await p.innerText('main');
      const wide = await p.evaluate(() => document.documentElement.scrollWidth > innerWidth);
      let filtered = null;
      if (await p.locator('select[data-f=player]').count()) {
        await p.locator('select[data-f=player]').selectOption({ index: 1 });
        filtered = (await p.innerText('main')) !== before;
        await p.locator('select[data-f=player]').selectOption('');
      }
      out.push({ w, page: i + 1, chars: before.length, bad: /undefined|NaN|\[object/.test(before), wide, filtered });
    }
    await p.locator('nav button').first().click();
    await p.keyboard.press('ArrowRight');
    out.push({ w, arrow: await p.locator('nav button[aria-selected=true]').innerText(), errors, net });
  }
  await b.close();
  console.log(JSON.stringify(out));
})().catch(e => { console.error(String(e)); process.exit(1); });
