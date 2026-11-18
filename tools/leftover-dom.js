#!/usr/bin/env node
/* Hilfsskript für tools/leftover-scan.py: öffnet die englische App (SPRACHE=en) in iPhone-Größe, besucht alle Ansichten
   und gibt den sichtbaren Text, die Beschriftungen und window.I18N_FEHLT als JSON aus.
     BASE=http://localhost:8130/ node tools/leftover-dom.js */
const puppeteer = require('../../03_STORE/tools/node_modules/puppeteer-core');
const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const BASE = process.env.BASE || 'http://localhost:8130/';
const SPR = process.env.SPRACHE === 'de' ? 'de' : 'en';   // de = zum Vergleich: gleiche Ansichten auf Deutsch
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const browser = await puppeteer.launch({ executablePath: CHROME, headless: 'new', args: ['--no-sandbox', '--mute-audio'] });
  const page = await browser.newPage();
  await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
  const t = new Date(), heute = `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, '0')}-${String(t.getDate()).padStart(2, '0')}`;
  const stand = { words: { w001: { box: 1, due: heute }, w002: { box: 2, due: heute }, v0101: { box: 0, due: heute, neu: true }, v0301: { box: 1, due: heute } },
    lessons: { tag01: heute, tag02: heute, tag03: heute, tag04: heute, tag05: heute, tag06: heute, tag07: heute },
    streak: { last: heute, count: 4 }, fehler: { w001: 2, v0101: 1 }, tage: { [heute]: { karten: 12, richtig: 9, lektionen: 1 } },
    uebungen: {}, tests: { tag07: { punkte: 40, max: 44, datum: heute } }, sprechen: {}, ui: {}, premium: { seit: heute, art: 'code' }, v2: true, v4: true, v3: true };
  await page.evaluateOnNewDocument((s, hatStand, sp) => {
    try { localStorage.setItem('ep-sprache', sp); if (hatStand) localStorage.setItem('ep-sagres', JSON.stringify(s)); } catch (e) {}
    Math.random = () => 0.5;
  }, stand, false, SPR);
  const ansichten = {};
  async function sammle(name) {
    await sleep(500);
    const r = await page.evaluate(() => {
      const out = new Set();
      const sichtbar = el => { const c = getComputedStyle(el); return c.display !== 'none' && c.visibility !== 'hidden'; };
      const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
      while (w.nextNode()) {
        const n = w.currentNode, p = n.parentElement;
        if (!p || /^(SCRIPT|STYLE|NOSCRIPT)$/.test(p.tagName)) continue;
        let el = p, ok = true;
        while (el && el !== document.body) { if (!sichtbar(el)) { ok = false; break; } el = el.parentElement; }
        const tx = n.nodeValue.replace(/\s+/g, ' ').trim();
        if (ok && tx && /[A-Za-zÄÖÜäöüß]{2}/.test(tx)) out.add(tx);
      }
      for (const el of document.querySelectorAll('[aria-label],[placeholder],[title],[alt]'))
        for (const a of ['aria-label', 'placeholder', 'title', 'alt']) { const v = el.getAttribute(a); if (v && /[A-Za-zÄÖÜäöüß]{2}/.test(v)) out.add(v); }
      out.add(document.title);
      return [...out];
    });
    ansichten[name] = r;
  }
  async function schritt(name, js, warte = 700) {
    try { await page.evaluate(js); } catch (e) { ansichten[name] = ['FEHLER beim Öffnen: ' + e.message]; return; }
    await sleep(warte); await sammle(name);
  }
  // Teil 1: Erststart ohne Lernstand
  await page.goto(BASE, { waitUntil: 'networkidle0' }); await sleep(600);
  await sammle('erststart-heute');
  for (const v of ['kurs', 'textos', 'caderno', 'mais', 'jogos', 'fortschritt', 'postal']) await schritt(v, `goTab('${v}')`);
  await schritt('lektion-tag01', `openLesson('tag01')`, 1000);
  await schritt('lektion-tag07', `openLesson('tag07')`, 1000);
  await schritt('lektion-tag26', `openLesson('tag26')`, 1000);
  await schritt('lektion-sagres', `openLesson('sagres')`, 1000);
  await schritt('text-tag03', `openTexto('tag03')`, 900);
  await schritt('sprache-sheet', `goTab('mais'); zeigeSprache()`, 500);
  await schritt('paywall', `dialogSchliessen(document.getElementById('sprach-sheet')); goTab('home'); zeigePaywall()`, 500);
  await schritt('konto', `schliessePaywall(); typeof zeigeKonto === 'function' && zeigeKonto()`, 500);
  await schritt('warteliste', `dialogSchliessen(document.getElementById('konto-sheet')); zeigeWarteliste()`, 500);
  await schritt('erinnerung', `dialogSchliessen(document.getElementById('warteliste-sheet')); typeof zeigeErinnerung === 'function' && zeigeErinnerung()`, 500);
  await schritt('newsletter', `dialogSchliessen(document.getElementById('erinnerung-sheet')); typeof zeigeNewsletter === 'function' && zeigeNewsletter()`, 500);
  await schritt('anki', `dialogSchliessen(document.getElementById('newsletter-sheet')); typeof zeigeAnki === 'function' && zeigeAnki()`, 500);
  // Spiele
  for (const g of ['memoria', 'ondas', 'escuta', 'caca']) {
    await schritt('spiel-' + g, `dialogSchliessen(document.getElementById('anki-sheet')); goTab('jogos'); startJogo('${g}')`, 900);
  }
  // Teil 2: mit Lernstand (Hoje mit Wiederholung, Heft, Fortschritt, Abschluss, Lernrunde, Postal-Nachricht)
  await page.evaluateOnNewDocument((s) => { try { localStorage.setItem('ep-sagres', JSON.stringify(s)); } catch (e) {} }, stand);
  await page.goto(BASE, { waitUntil: 'networkidle0' }); await sleep(800);
  await sammle('heute-mit-stand');
  for (const v of ['kurs', 'caderno', 'fortschritt', 'mais']) await schritt(v + '-stand', `goTab('${v}')`);
  await schritt('lernrunde', `goTab('home'); startLearn('mix')`, 900);
  await schritt('lernrunde-umdrehen', `typeof flipCard === 'function' && flipCard()`, 500);
  await schritt('abschluss', `goTab('home'); openLesson('tag01')`, 900);
  await schritt('abschluss-dialog', `finishLesson()`, 700);
  await schritt('abschluss-bonus', `schliesseAbschluss(); openLesson('sagres')`, 900);
  await schritt('abschluss-bonus-dialog', `finishLesson()`, 700);
  await schritt('alles-fertig', `schliesseAbschluss(); for (const l of LESSONS) store.lessons[l.id] = '${heute}'; saveStill(); goTab('home')`, 700);
  await schritt('kurs-fertig', `goTab('kurs')`, 700);
  const fehlt = await page.evaluate(() => window.I18N_FEHLT || []);
  process.stdout.write(JSON.stringify({ ansichten, fehlt }));
  await browser.close();
})().catch(e => { console.error('ABBRUCH', e); process.exit(1); });
