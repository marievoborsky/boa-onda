#!/usr/bin/env node
/* Prüft das Lesewörterbuch: öffnet jeden Lesetext der App (Tab „Texte“) und fragt für jedes antippbare Wort nach,
   ob es einen Eintrag gibt (nachschlagen()). Zeigt die Wörter ohne Eintrag.
     BASE=http://localhost:8130/ SPRACHE=en node tools/leser-abdeckung.js            englische Fassung (Standard)
     BASE=http://localhost:8124/ SPRACHE=de node tools/leser-abdeckung.js            deutsche Fassung zum Vergleich
   Der Rückgabewert ist 1, wenn Wörter fehlen (Eigennamen, die die App selbst kennt, zählen nicht). */
const puppeteer = require('../../03_STORE/tools/node_modules/puppeteer-core');
const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const BASE = process.env.BASE || 'http://localhost:8130/';
const SPR = process.env.SPRACHE === 'de' ? 'de' : 'en';
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const browser = await puppeteer.launch({ executablePath: CHROME, headless: 'new', args: ['--no-sandbox', '--mute-audio'] });
  const page = await browser.newPage();
  await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
  await page.evaluateOnNewDocument(sp => { try { localStorage.setItem('ep-sprache', sp); } catch (e) {} }, SPR);
  const fehler = []; page.on('pageerror', e => fehler.push(e.message));
  await page.goto(BASE, { waitUntil: 'networkidle0' }); await sleep(800);
  await page.evaluate(async () => { await ladeLVocab(); });
  const tags = await page.evaluate(() => TEXTOS.filter(t => !gesperrt(t.tag) || true).map(t => t.tag));
  const luecken = {}; let gesamt = 0, nTexte = 0;
  for (const tag of tags) {
    if (SPR === 'de' && process.env.NUR_S1 && Number((tag.match(/\d+/) || [0])[0]) > 28) continue;
    await page.evaluate(t => { store.premium = { seit: '2026-11-06', art: 'code' }; return openTexto(t); }, tag);
    await sleep(120);
    const r = await page.evaluate(() => [...document.querySelectorAll('#lt-text .wtok')].map(e => e.dataset.w).filter(w => {
      const x = nachschlagen(w); return !x[0] && !(typeof EIGENNAMEN !== 'undefined' && EIGENNAMEN[w]); }));
    nTexte++;
    for (const w of r) { gesamt++; (luecken[w] = luecken[w] || new Set()).add(tag); }
  }
  const liste = Object.entries(luecken).map(([w, s]) => [w, [...s]]).sort((a, b) => b[1].length - a[1].length);
  console.log(`${nTexte} Texte, ${gesamt} Stellen ohne Eintrag, ${liste.length} verschiedene Wörter`);
  for (const [w, s] of liste) console.log(`  ${w}  (${s.slice(0, 4).join(', ')}${s.length > 4 ? ' …' : ''})`);
  if (fehler.length) console.log('Seitenfehler:', fehler.slice(0, 3));
  await browser.close();
  process.exit(liste.length ? 1 : 0);
})().catch(e => { console.error('ABBRUCH', e); process.exit(2); });
