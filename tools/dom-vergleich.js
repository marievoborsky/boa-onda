#!/usr/bin/env node
/* Vergleicht die Oberfläche zweier Stände der App (zum Beispiel vor und nach dem Umbau auf zwei Sprachen).
   Beide Stände laufen auf eigenen lokalen Servern. Das Werkzeug öffnet je Stand dieselben Ansichten in iPhone-Größe
   und vergleicht den sichtbaren HTML-Text Zeichen für Zeichen (Leerraum zusammengefasst).

     A=http://localhost:8131/ B=http://localhost:8130/ SPRACHE=de node tools/dom-vergleich.js

   A = Ausgangsstand (Deutsch), B = neuer Stand. SPRACHE (de|en) gilt nur für B; bei en wird Deutsch gegen Englisch gezeigt
   und nur die Zahl der Unterschiede genannt. Mit SPRACHE=de muss das Ergebnis „keine Unterschiede“ lauten. */
const puppeteer = require('../../03_STORE/tools/node_modules/puppeteer-core');
const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const A = process.env.A || 'http://localhost:8131/', B = process.env.B || 'http://localhost:8130/';
const SPR = process.env.SPRACHE || 'de';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const heute = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };

function lernstand() {
  const t = heute(), l = {};
  for (let i = 1; i <= 12; i++) l['tag' + String(i).padStart(2, '0')] = '2026-11-0' + (i % 9 + 1);
  const words = {};
  ['w001', 'w002', 'w003', 'w004', 'w005', 'w010', 'w020', 'v0101', 'v0102', 'v0103', 'v0201', 'v0301'].forEach((id, i) => { words[id] = { box: i % 5, due: t, neu: i % 3 === 0 }; });
  return { words, lessons: l, streak: { last: t, count: 3 }, fehler: { w003: 2, v0102: 1 }, tage: { [t]: { karten: 12, richtig: 9, lektionen: 1 } },
    uebungen: {}, tests: { tag07: { punkte: 40, max: 44, datum: '2026-11-07' } }, sprechen: {}, ui: {}, v2: true, v4: true, v3: true };
}

async function lauf(base, sprache, mitStand) {
  const browser = await puppeteer.launch({ executablePath: CHROME, headless: 'new', args: ['--no-sandbox'] });
  const page = await browser.newPage();
  await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
  const fehler = [];
  page.on('pageerror', e => fehler.push(String(e.message || e)));
  await page.evaluateOnNewDocument((sprache, stand) => {
    try {
      localStorage.setItem('ep-sprache', sprache);
      if (stand) localStorage.setItem('ep-sagres', JSON.stringify(stand));
    } catch (e) {}
    Math.random = () => 0.5;   // gleiche Reihenfolge in beiden Ständen
  }, sprache, mitStand ? lernstand() : null);
  await page.goto(base, { waitUntil: 'networkidle0' });
  await sleep(500);
  const snaps = {};
  async function snap(name, js, warte = 350) {
    try { if (js) await page.evaluate(js); } catch (e) { snaps[name] = 'FEHLER ' + e.message; return; }
    await sleep(warte);
    snaps[name] = await page.evaluate(() => {
      const kopie = document.body.cloneNode(true);
      kopie.querySelectorAll('script, svg, style').forEach(x => x.remove());
      kopie.querySelectorAll('[onclick="zeigeSprache()"]').forEach(x => x.remove());   // neuer Menüpunkt Mehr → Sprache (gewollt)
      kopie.querySelectorAll('#sprachwahl, #sprach-sheet').forEach(x => x.remove());
      return JSON.stringify({ lang: document.documentElement.lang, title: document.title,
        html: kopie.innerHTML.replace(/\s+/g, ' ').replace(/> </g, '><').trim() });
    });
  }
  await snap('home', null);
  for (const t of ['kurs', 'textos', 'caderno', 'mais', 'jogos', 'fortschritt', 'blaetter', 'descobrir', 'postal']) await snap(t, `goTab('${t}')`, 600);
  await snap('lektion-tag01', `openLesson('tag01')`, 900);
  await snap('lektion-tag07', `openLesson('tag07')`, 900);
  await snap('lektion-tag03', `openLesson('tag03')`, 900);
  await snap('text-tag03', `openTexto('tag03')`, 700);
  await snap('paywall', `goTab('home'); zeigePaywall()`, 400);
  await snap('anki', `schliessePaywall(); zeigeAnki()`, 400);
  await snap('erinnerung', `dialogSchliessen(document.getElementById('anki-sheet')); typeof zeigeErinnerung === 'function' && zeigeErinnerung()`, 400);
  await snap('lernen', `goTab('home'); startLearn('mix')`, 800);
  await snap('abschluss', `goTab('home'); openLesson('tag01')`, 600);
  await snap('abschluss2', `finishLesson()`, 600);
  await browser.close();
  return { snaps, fehler };
}

function unterschied(a, b) {
  if (a === b) return null;
  let i = 0; while (i < a.length && i < b.length && a[i] === b[i]) i++;
  return `ab Zeichen ${i}:\n   A: …${a.slice(Math.max(0, i - 60), i + 140)}\n   B: …${b.slice(Math.max(0, i - 60), i + 140)}`;
}

(async () => {
  let gesamt = 0;
  for (const [mitStand, name] of [[false, 'Erststart (leer)'], [true, 'mit Lernstand (12 Lektionen)']]) {
    const [ra, rb] = [await lauf(A, 'de', mitStand), await lauf(B, SPR, mitStand)];
    console.log(`\n=== ${name} ===`);
    if (ra.fehler.length || rb.fehler.length) console.log('Seitenfehler A:', ra.fehler.slice(0, 3), 'B:', rb.fehler.slice(0, 3));
    for (const k of Object.keys(ra.snaps)) {
      const d = unterschied(ra.snaps[k], rb.snaps[k] || '');
      if (d) { gesamt++; console.log(`UNTERSCHIED ${k}: ${SPR === 'de' ? d : '(Sprachen verschieden, erwartet)'}`); }
      else console.log(`gleich      ${k}`);
    }
  }
  console.log(gesamt ? `\n${gesamt} Ansichten unterscheiden sich` : '\nkeine Unterschiede');
  process.exit(SPR === 'de' && gesamt ? 1 : 0);
})();
