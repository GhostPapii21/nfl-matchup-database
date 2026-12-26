// Drives a page in headless Chromium. One command per line on stdin. Exit 1 if a command fails or the page throws.
//   node browse.cjs FILE_OR_URL [OUT_DIR] [WIDTHxHEIGHT] < commands
// click SEL | fill SEL => TEXT | select SEL => VALUE | press KEY | wait SEL | text SEL | count SEL | eval JS | ss NAME [SEL]
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const [target, out = '/tmp/nfl-run/shots', size = '1280x900'] = process.argv.slice(2);
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const exe = '/opt/pw-browsers/chromium';
  const b = await chromium.launch({ args: ['--no-sandbox'] }).catch(() => chromium.launch({ executablePath: exe, args: ['--no-sandbox'] }));
  const [width, height] = size.split('x').map(Number), errors = [];
  const page = await b.newPage({ viewport: { width, height } });
  page.setDefaultTimeout(8000);
  page.on('pageerror', e => errors.push(String(e)));
  await page.goto(/^https?:/.test(target) ? target : 'file://' + path.resolve(target), { waitUntil: 'load' });
  let bad = 0;
  for (const line of fs.readFileSync(0, 'utf8').split('\n').map(s => s.trim()).filter(s => s && !s.startsWith('#'))) {
    const [, cmd, rest = ''] = line.match(/^(\S+)\s*(.*)$/), [sel, val] = rest.split(' => '), el = page.locator(sel || 'body').first();
    try {
      let r = '';
      if (cmd === 'click') await el.click();
      else if (cmd === 'fill') await el.fill(val);
      else if (cmd === 'select') await el.selectOption(val);
      else if (cmd === 'press') await page.keyboard.press(rest);
      else if (cmd === 'wait') await el.waitFor();
      else if (cmd === 'text') r = (await el.innerText()).slice(0, 1500);
      else if (cmd === 'count') r = await page.locator(sel).count();
      else if (cmd === 'eval') r = JSON.stringify(await page.evaluate(rest));
      else if (cmd === 'ss') {
        const [name, ...s] = rest.split(' '), f = path.join(out, name + '.png');
        await (s.length ? page.locator(s.join(' ')).first() : page).screenshot({ path: f }); r = f;
      } else throw Error('unknown command');
      console.log(`ok   ${line}${r === '' ? '' : ' -> ' + r}`);
    } catch (e) { bad = 1; console.log(`FAIL ${line}: ${String(e).split('\n')[0]}`); await page.screenshot({ path: path.join(out, 'FAIL.png') }); break; }
  }
  errors.forEach(e => console.log('PAGE ERROR', e));
  await b.close();
  process.exit(bad || errors.length ? 1 : 0);
})();
