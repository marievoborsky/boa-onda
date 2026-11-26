#!/usr/bin/env node
/* Testet die Sprachwahl: Erststart-Frage „Deutsch oder English?“, Wahl bleibt, Wechsel unter Mehr → Sprache,
   bestehende Nutzerin mit Lernstand wird nicht gefragt.
     BASE=http://localhost:8130/ node tools/sprachwahl-test.js */
const puppeteer = require('../../03_STORE/tools/node_modules/puppeteer-core');
const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const BASE = process.env.BASE || 'http://localhost:8130/';
const EN_LEKTIONEN = 57;   // englisch: Part 1 (28 + Bonus Sagres) und Part 2 (28); mit Part 3: 85
const sleep = ms => new Promise(r => setTimeout(r, ms));
let fehler = 0;
const ok = (b, text) => { console.log((b ? 'ok      ' : 'FEHLER  ') + text); if (!b) fehler++; };
(async () => {
  const browser = await puppeteer.launch({ executablePath: CHROME, headless: 'new', args: ['--no-sandbox'] });
  async function neueSeite() {
    const ctx = await browser.createBrowserContext();   // frischer Speicher
    const page = await ctx.newPage();
    await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
    page.on('pageerror', e => { console.log('Seitenfehler:', e.message); fehler++; });
    return page;
  }
  const info = page => page.evaluate(() => ({ sprache: window.SPRACHE, lang: document.documentElement.lang, titel: document.title,
    wahl: !!document.getElementById('sprachwahl'), gespeichert: localStorage.getItem('ep-sprache'), lektionen: typeof LESSONS !== 'undefined' ? LESSONS.length : -1,
    tab: (document.querySelector('#tabbar button') || {}).textContent }));
  const tippe = async (page, text) => {
    const h = await page.evaluateHandle(t => [...document.querySelectorAll('#sprachwahl button, #sprach-sheet button')].find(b => b.textContent.trim().startsWith(t)) || null, text);
    const el = h.asElement(); if (!el) return false;
    const r = await el.boundingBox(); await page.touchscreen.tap(r.x + r.width / 2, r.y + r.height / 2); return true;
  };

  // 1) Erststart: Frage erscheint, Deutsch wählen
  let p = await neueSeite();
  await p.goto(BASE, { waitUntil: 'networkidle0' }); await sleep(500);
  let i = await info(p);
  ok(i.wahl, 'Erststart: „Deutsch oder English?“ erscheint');
  ok(await tippe(p, 'Deutsch'), 'Knopf „Deutsch“ gefunden und angetippt');
  await sleep(400); i = await info(p);
  ok(!i.wahl && i.gespeichert === 'de' && i.sprache === 'de' && /Deutsch|Boa Onda/.test(i.titel), 'Deutsch gewählt: Frage weg, Wahl gespeichert, Oberfläche deutsch (' + i.titel + ')');
  await p.reload({ waitUntil: 'networkidle0' }); await sleep(400); i = await info(p);
  ok(!i.wahl && i.sprache === 'de', 'nach dem Neuladen keine Frage mehr');
  // 2) Wechsel auf Englisch unter Mehr → Sprache
  await p.evaluate(() => { goTab('mais'); zeigeSprache(); }); await sleep(400);
  ok(await tippe(p, 'English'), 'Mehr → Sprache → „English“ angetippt');
  await p.waitForNavigation({ waitUntil: 'networkidle0', timeout: 8000 }).catch(() => {}); await sleep(600); i = await info(p);
  ok(i.sprache === 'en' && i.lang === 'en' && i.lektionen === EN_LEKTIONEN && /Learn European Portuguese/.test(i.titel) && i.tab === 'Today', `Englisch: Oberfläche englisch, ${EN_LEKTIONEN} Lektionen, Tab „${i.tab}“, Titel „${i.titel}“`);
  // 3) zurück auf Deutsch
  await p.evaluate(() => { goTab('mais'); zeigeSprache(); }); await sleep(400);
  ok(await tippe(p, 'Deutsch'), 'Mehr → Language → „Deutsch“ angetippt');
  await p.waitForNavigation({ waitUntil: 'networkidle0', timeout: 8000 }).catch(() => {}); await sleep(600); i = await info(p);
  ok(i.sprache === 'de' && i.lektionen === 85 && i.tab === 'Heute', `Deutsch zurück: 85 Lektionen, Tab „${i.tab}“`);
  await p.browserContext().close();

  // 4) Erststart: English wählen
  p = await neueSeite();
  await p.goto(BASE, { waitUntil: 'networkidle0' }); await sleep(500);
  ok(await tippe(p, 'English'), 'Erststart: „English“ angetippt');
  await p.waitForNavigation({ waitUntil: 'networkidle0', timeout: 8000 }).catch(() => {}); await sleep(600); i = await info(p);
  ok(!i.wahl && i.sprache === 'en' && i.lektionen === EN_LEKTIONEN && i.gespeichert === 'en', 'Englisch gewählt: Oberfläche englisch, Wahl gespeichert');
  const fehlt = await p.evaluate(() => window.I18N_FEHLT || []);
  ok(fehlt.length === 0, 'keine fehlenden Übersetzungen in der Hoje-Ansicht ' + JSON.stringify(fehlt.slice(0, 3)));
  await p.browserContext().close();

  // 5) bestehende Nutzerin mit Lernstand: keine Frage, Deutsch
  p = await neueSeite();
  await p.evaluateOnNewDocument(() => { try { localStorage.setItem('ep-sagres', JSON.stringify({ words: { w001: { box: 1, due: '2026-11-18' } }, lessons: { tag01: '2026-11-01' }, streak: { last: '', count: 0 }, fehler: {}, tage: {}, uebungen: {}, tests: {}, sprechen: {}, ui: {}, v2: true, v4: true, v3: true })); } catch (e) {} });
  await p.goto(BASE, { waitUntil: 'networkidle0' }); await sleep(500); i = await info(p);
  ok(!i.wahl && i.sprache === 'de' && i.lektionen === 85, 'bestehende Nutzerin mit Lernstand: keine Frage, bleibt auf Deutsch');
  await p.browserContext().close();
  await browser.close();
  console.log(fehler ? `\n${fehler} Fehler` : '\nalles grün');
  process.exit(fehler ? 1 : 0);
})().catch(e => { console.error('ABBRUCH', e); process.exit(2); });
