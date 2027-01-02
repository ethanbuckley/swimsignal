// The weekly check of the live webcams our pages link to (docs/WEBCAMS-2026-12.md): opens each camera's public page once and
// adds today's answer to data/raw/webcams.json. Nothing runs this by itself yet.
//   node scripts/check_webcams.cjs            adds a check to each camera
//   node scripts/check_webcams.cjs --dry      prints, and writes nothing
// Only cameras marked "check_by": "script" are opened. The others' terms or sites refuse scripts: a person opens those.
// No picture is kept. Needs Playwright and its Chromium, which are not dependencies of this repository.
const { chromium } = require('playwright'), fs = require('fs'), path = require('path');
const FILE = path.join(__dirname, '../data/raw/webcams.json'), DRY = process.argv.includes('--dry'), WAIT = 9000, AT_ONCE = 2, KEEP = 12;
const doc = JSON.parse(fs.readFileSync(FILE, 'utf8')), list = doc.cameras.filter(c => c.check_by === 'script' && !c.retired);

// A playing video is not enough: Camsecure plays "Offline" and "Channel not active" screens as videos too. This tells them
// apart by average colour in a 10 by 6 grid. A picture with almost no detail (fog, a wet lens) is flagged for a person.
async function screen(blank, jpeg) {
  const g = await blank.evaluate(async src => {
    const i = new Image(); i.src = src; await i.decode();
    const c = document.createElement('canvas'); c.width = 10; c.height = 6; const x = c.getContext('2d');
    x.imageSmoothingQuality = 'high'; x.drawImage(i, 0, 0, 10, 6);
    const d = x.getImageData(0, 0, 10, 6).data; return Array.from({ length: 60 }, (_, k) => [d[4 * k], d[4 * k + 1], d[4 * k + 2]]);
  }, 'data:image/jpeg;base64,' + jpeg.toString('base64'));
  const mean = n => g.reduce((t, p) => t + p[n], 0) / 60, [r, gr] = [mean(0), mean(1)];
  if (r < 20 && gr > r + 8 && gr < 70) return 'offline screen';
  const bars = [0, 2, 4, 6, 8].map(x => g[x][0]);   // five grey bars, light to black, along the top row
  if (bars[0] > 190 && bars.every((v, i) => !i || v < bars[i - 1] - 8) && bars[4] < 20) return 'channel not active screen';
  const l = g.map(p => (p[0] + p[1] + p[2]) / 3), m = l.reduce((t, v) => t + v, 0) / 60;
  return Math.sqrt(l.reduce((t, v) => t + (v - m) ** 2, 0) / 60) < 12 ? 'flat' : '';
}

async function look(page, cam, blank) {
  const r = await page.goto(cam.page, { waitUntil: 'domcontentloaded', timeout: 40000 });
  if (!r || r.status() !== 200) return { picture: false, why: 'page answered ' + (r && r.status()) };
  await page.waitForTimeout(WAIT);
  const text = await page.innerText('body');
  if (/now\s+decommissioned|no live stream available/i.test(text)) return { picture: false, why: 'page says it has closed' };
  for (const f of page.frames()) {
    const v = await f.evaluate(() => { const v = document.querySelector('video');
      return v && { w: v.videoWidth, h: v.videoHeight, t: v.currentTime }; }).catch(() => null);
    if (v && v.w && v.t > 1) {
      const said = await screen(blank, await (await f.$('video')).screenshot({ type: 'jpeg', timeout: 9000 }));
      return said && said !== 'flat' ? { picture: false, why: said } : { picture: true, size: v.w + 'x' + v.h, look: said === 'flat' };
    }
  }
  return { picture: false, why: 'no video played' };
}

(async () => {
  const browser = await chromium.launch(), ctx = await browser.newContext({ viewport: { width: 1100, height: 760 } });
  const res = [], blank = await ctx.newPage(); let next = 0;
  await Promise.all(Array.from({ length: AT_ONCE }, async () => {
    while (next < list.length) {
      const i = next++, cam = list[i], page = await ctx.newPage();
      let got; try { got = await look(page, cam, blank); } catch (e) { got = { picture: false, why: e.message.split('\n')[0].slice(0, 100) }; }
      res[i] = { id: cam.id, at: new Date().toISOString(), ...got };
      await page.close();
    }
  }));
  await browser.close();
  const day = new Date().toLocaleDateString('en-CA', { timeZone: 'Europe/London' });
  // No picture anywhere is our fault or the network's, not every camera's: say so and write nothing.
  if (!res.some(r => r.picture)) { console.error('No camera played. Nothing written.'); process.exit(1); }
  list.forEach((c, i) => { console.log(`${res[i].picture ? 'plays' : 'NO PICTURE'}${res[i].look ? ', little detail: look at it' : ''}  ${c.place}  ${res[i].why || ''}`);
    c.checks = [...c.checks.filter(k => k.day !== day), { day, picture: res[i].picture }].slice(-KEEP); });
  if (!DRY) fs.writeFileSync(FILE, JSON.stringify(doc, null, 1) + '\n');
  console.log(`${res.filter(r => r.picture).length} of ${res.length} play${DRY ? '. Nothing written' : ''}`);
})();
