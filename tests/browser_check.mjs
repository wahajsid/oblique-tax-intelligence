// Browser check of the UAE Corporate Tax form. Not part of pytest: it needs Node and Playwright.
// Starts the app on a spare port, drives the real page, prints PASS/FAIL per check and stops the app.
//   node tests/browser_check.mjs [path-to-a-node_modules-folder-that-has-playwright] [screenshot.png]
import { spawn } from 'node:child_process';
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const require = createRequire(path.join(process.argv[2] || path.join(root, 'node_modules'), 'x.js'));
const { chromium } = require('playwright');
const PORT = 8137, BASE = `http://127.0.0.1:${PORT}`;
const server = spawn('python', ['-m', 'uvicorn', 'app.main:app', '--port', String(PORT)], { cwd: root, stdio: 'ignore' });
let failed = 0;
const check = (name, ok, got) => { if (!ok) failed++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${got !== undefined ? '  -> ' + got : ''}`); };

try {
  for (let i = 0; i < 60; i++) { try { if ((await fetch(BASE + '/api/v1/health')).ok) break; } catch (e) {} await new Promise(r => setTimeout(r, 500)); }
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 1500 } });
  const errors = []; page.on('pageerror', e => errors.push(String(e))); page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  await page.goto(BASE + '/uae/corporate-tax');
  const tile = async (label) => { await page.waitForTimeout(900); return page.evaluate((l) => { const t = [...document.querySelectorAll('#results *')].find(e => e.children.length === 0 && e.textContent.trim() === l); return t ? t.parentElement.innerText.replace(/\s+/g, ' ') : document.getElementById('results').innerText.slice(0, 300); }, label); };
  const box = (n) => page.locator(`input[name="${n}"]`);
  const set = async (n, v) => { await box(n).fill(String(v)); };

  // order: status section, then core figures, then reconciling items
  const order = await page.evaluate(() => [...document.querySelectorAll('#f legend, #f summary')].map(e => e.innerText.trim().split('\n')[0]));
  check('status section comes before core figures', order[0].startsWith('Free Zone, Small Business Relief') && order[1].startsWith('Core figures'), order.join(' | '));
  check('multinational group is the first control', await page.evaluate(() => document.querySelector('#free-zone input').name) === 'is_mne_constituent');

  // QFZP box is frozen until Free Zone Person is ticked
  check('QFZP box frozen at the start', await box('elect_qfzp').isDisabled());
  await box('is_free_zone_person').check();
  check('QFZP box opens once Free Zone Person is ticked', await box('elect_qfzp').isEnabled());
  await box('elect_qfzp').check();
  check('Small Business Relief frozen for a QFZP', await box('elect_small_business_relief').isDisabled(), await page.locator('#status-note').innerText());
  await box('is_free_zone_person').uncheck();
  check('unticking Free Zone Person clears and freezes QFZP', await box('elect_qfzp').isDisabled() && !(await box('elect_qfzp').isChecked()));

  // multinational group freezes the relief until the group is confirmed below AED 3.15bn
  await box('elect_small_business_relief').check();
  await box('is_mne_constituent').check();
  check('relief frozen and cleared when a multinational group is ticked', await box('elect_small_business_relief').isDisabled() && !(await box('elect_small_business_relief').isChecked()), await page.locator('#status-note').innerText());
  await page.selectOption('select[name="mne_group_revenue_at_least_aed_3_15bn"]', 'yes');
  check('relief stays frozen for a group at AED 3.15bn or more', await box('elect_small_business_relief').isDisabled(), await page.locator('#status-note').innerText());
  await page.selectOption('select[name="mne_group_revenue_at_least_aed_3_15bn"]', 'no');
  check('relief opens for a group below AED 3.15bn', await box('elect_small_business_relief').isEnabled());
  await box('is_mne_constituent').uncheck();

  // reviewer cases
  await set('accounting_profit', 400000); await set('revenue', 5000000);
  check('AED 400,000 at standard rates gives AED 2,250', (await tile('Corporate Tax payable')).includes('2,250'), await tile('Corporate Tax payable'));
  await set('accounting_profit', 100000);
  await box('is_free_zone_person').check(); await box('elect_qfzp').check();
  check('QFZP, AED 100,000 not Qualifying Income, gives AED 9,000', (await tile('Corporate Tax payable')).includes('9,000'), await tile('Corporate Tax payable'));
  await box('is_free_zone_person').uncheck();

  // realisation basis
  await page.locator('#refine > summary').click();
  await set('accounting_profit', 1000000); await set('unrealised_gains_capital', 200000);
  check('unrealised gains stay taxable without the election (AED 56,250)', (await tile('Corporate Tax payable')).includes('56,250'), await tile('Corporate Tax payable'));
  await box('elect_realisation_basis').check();
  check('unrealised gains deducted with the election (AED 38,250)', (await tile('Corporate Tax payable')).includes('38,250'), await tile('Corporate Tax payable'));

  // hint shows on hover
  const hint = page.locator('#f .field:has(input[name="entertainment_expenses"]) .hint.info');
  await hint.hover();
  const tip = await hint.evaluate(e => getComputedStyle(e, '::after').content);
  check('hover on the i beside Entertainment costs shows the explanation', tip.includes('Article 32'), tip.slice(0, 90) + '...');
  if (process.argv[3]) await page.screenshot({ path: process.argv[3], fullPage: true });

  // a click or tap on an "i" must show the explanation, not tick the box or move the cursor
  const fzBefore = await box('is_free_zone_person').isChecked();
  const fzHint = page.locator('label.check:has(input[name="is_free_zone_person"]) .hint.info');
  await fzHint.click();
  check('click on the i beside Free Zone Person leaves the box alone', (await box('is_free_zone_person').isChecked()) === fzBefore);
  check('and the hint itself takes focus, so the explanation shows', await fzHint.evaluate(e => document.activeElement === e && getComputedStyle(e, '::after').content.includes('Free Zone')));
  await page.locator('#f .field:has(input[name="revenue"]) .hint.info').click();
  check('click on the i beside Revenue does not move the cursor into the input', await page.evaluate(() => document.activeElement.name !== 'revenue'));
  await page.keyboard.press('Escape');
  check('Escape closes the hint', await page.evaluate(() => !document.activeElement.matches('.hint.info')));
  const phone = await browser.newPage({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  await phone.goto(BASE + '/uae/corporate-tax');
  await phone.locator('label.check:has(input[name="is_mne_constituent"]) .hint.info').tap();
  check('phone: tap on the i beside Part of a multinational group leaves the box alone', !(await phone.locator('input[name="is_mne_constituent"]').isChecked()));
  check('phone: the explanation shows after the tap', await phone.evaluate(() => { const a = document.activeElement; return a.matches('.hint.info') && getComputedStyle(a, '::after').content.includes('group'); }));
  await phone.close();

  // examples still work
  await page.locator('button[data-preset="freezone"]').click();
  check('Free Zone entity example ticks both boxes and returns the QFZP regime', await box('elect_qfzp').isChecked() && (await tile('Regime')).includes('Qualifying Free Zone Person'), await tile('Regime'));
  await page.locator('button[data-preset="small"]').click();
  check('Small business example returns Small Business Relief', (await tile('Regime')).includes('Small Business Relief'), await tile('Regime'));

  // Arabic page loads with the same rules
  await page.goto(BASE + '/ar/uae/corporate-tax');
  check('Arabic page: QFZP box frozen at the start', await box('elect_qfzp').isDisabled(), await page.locator('#status-note').innerText());
  check('no browser errors', errors.length === 0, errors.join(' ; ').slice(0, 300));
  await browser.close();
} finally {
  server.kill();
}
console.log(failed ? `${failed} check(s) failed` : 'all checks passed');
process.exit(failed ? 1 : 0);
