#!/usr/bin/env node
/* Verpackt die deutschen Oberflächentexte in index.html in T('…')-Aufrufe (Wörterbuch, deutsch als Schlüssel).
   Einmal-Werkzeug für den Umbau auf zwei Sprachen. Die deutsche Ausgabe bleibt gleich: T gibt auf Deutsch den Schlüssel zurück.

   Aufruf (von überall):
     node tools/i18n-codemod.js bericht            listet Kandidaten (T-Aufrufe) und übersehene Texte
     node tools/i18n-codemod.js umbauen [DATEI]    schreibt index.html neu (Original in DATEI.vor-i18n) und i18n/schluessel.json
   Regeln: deutsche Literale (Wortliste + Umlaute) werden zu T('…'); Vorlagen-Literale mit HTML werden an Block-Tags
   in einzelne Texteinheiten zerlegt, Ausdrücke ${…} werden zu {0}, {1} … und als Argumente übergeben.
   Dazu eine Ausschlussliste (keine Oberflächentexte) und eine Einschlussliste (Zeile:Textanfang) am Anfang der Datei. */
const fs = require('fs'), path = require('path');
const acorn = require('/Users/marievoborsky/KI/BOAONDA/03_STORE/tools/node_modules/acorn');

const ROOT = path.resolve(__dirname, '..');
const FILE = process.argv[3] ? path.resolve(process.argv[3]) : path.join(ROOT, 'index.html');
const MODE = process.argv[2] || 'bericht';
const WORDS = new Set(JSON.parse(fs.readFileSync(process.env.DEWORDS || '/private/tmp/claude-501/-Users-marievoborsky-KI-BOAONDA/2894271e-ad44-4612-8ef9-f87c560a0f93/scratchpad/dewords.json', 'utf8')));

/* Strings, die zwar deutsch aussehen, aber keine Oberflächentexte sind (Schlüssel, Kennungen, Regeln). Treffer, wenn der Text GENAU so lautet. */
const AUSSCHLUSS = new Set(['tag', 'fehler', 'tage', 'kurs', 'konto', 'konto-sheet', 'konto-hinweis', 'konto-titel', 'konto-mail', 'konto-code', 'kurs-map', 'kurs-niveau',
  'kurs-sub', 'kurs-naechste', 'woche-', 'woche-body', 'auf', 'ex-weiter', 'das', 'noch nicht', 'Name oder Ort']);
/* Zusätzlich: Literale, die wegen ihres Inhalts nicht angefasst werden (Teilstring-Treffer im Quelltext des Literals) */
const AUSSCHLUSS_TEIL = ['Dica d[oa]', 'ep-sagres', 'dou dás dá', ' bsp-wort', "goTab('fortschritt')", ' dica-note'];

/* Texte, die ohne deutsches Stichwort stehen, aber Oberflächentexte sind (genau so geschrieben) */
const EINSCHLUSS = new Set(['Adjektive', 'Kauf abgebrochen.', 'Angemeldet', 'Tagen', 'Quiz beendet', 'Spanien', 'Italien', 'Venedig', 'Europa',
  'Baixa – Lissabons Unterstadt', 'Rotterdam – Noors Heimatstadt']);
/* Kennungen, Selektoren, Klassenlisten, Pfade: nie Oberflächentext */
function wieCode(text) {
  const t = text.trim();
  if (/^var\(--/.test(t)) return true;
  if (/^[#.]?[a-z0-9_:\/.#\[\]=-]+$/.test(t) && t === text) return true;                     // ein Wort, klein, ohne Leerzeichen
  const toks = text.split(/\s+/).filter(Boolean);
  return toks.length > 1 && toks.every(w => /^[a-z][a-z0-9_:-]*$/.test(w)) && toks.some(w => w.includes('-')); // Klassenliste
}
function istDeutsch(text) {
  if (EINSCHLUSS.has(text)) return true;
  if (wieCode(text)) return false;
  // Texte in Attributen (aria-label, title, placeholder, alt) zählen mit, auch wenn sonst kein Text in der Vorlage steht
  const attr = [...text.matchAll(/(?:aria-label|title|placeholder|alt)="([^"]*)"/g)].map(m => m[1]).join(' ');
  if (attr && istDeutschRoh(attr)) return true;
  return istDeutschRoh(text);
}
function istDeutschRoh(text) {
  if (!/<[a-zA-Z]/.test(text) && /\b(?:display|position|margin|padding|font-size|font-weight|background|border|width|height|flex|transform|opacity|z-index|inset|var\(--)[\w-]*\s*[:(]/.test(text) && !/[äöüß]/.test(text)) return false;   // CSS (nur reine CSS-Strings, keine HTML-Vorlagen)
  const t = text.replace(/<[^>]+>/g, ' ').replace(/\$\{[^}]*\}/g, ' ');
  if (/[äöüßÄÖÜ]/.test(t)) return true;
  const toks = t.match(/[A-Za-zÀ-ÿ]+/g) || [];
  return toks.some(w => w.length >= 3 && WORDS.has(w.toLowerCase()));
}

const html = fs.readFileSync(FILE, 'utf8');
const MARK = html.includes('<script>\n/* ---------- Sprache (de/en)') ? '<script>\n/* ---------- Sprache (de/en)' : '<script>\n/* ---------- Spots';
const startTag = html.indexOf(MARK);
if (startTag < 0) { console.error('Skript-Anfang nicht gefunden (schon umgebaut?)'); process.exit(1); }
const open = startTag + '<script>\n'.length;
const end = html.indexOf('</script>', open);
const code = html.slice(open, end);
const zeilenVor = html.slice(0, open).split('\n').length - 1;   // Zeilen vor dem Skript
const SPRACHBLOCK_ENDE = Math.max(0, code.indexOf('/* ---------- Spots'));
const ast = acorn.parse(code, { ecmaVersion: 2022, ranges: true, locations: true });

/* ---------- Kandidaten sammeln ---------- */
const alle = [];   // alle Literale/Templates mit Eltern
(function walk(n, parent) {
  if (!n || typeof n.type !== 'string') return;
  if (n.type === 'Literal' && typeof n.value === 'string') alle.push({ n, parent, kind: 'str' });
  else if (n.type === 'TemplateLiteral') alle.push({ n, parent, kind: 'tpl' });
  for (const k in n) {
    if (k === 'type' || k === 'loc') continue;
    const v = n[k];
    if (Array.isArray(v)) v.forEach(c => walk(c, n)); else if (v && typeof v.type === 'string') walk(v, n);
  }
})(ast, null);

const cands = [];
const verworfen = [];
for (const a of alle) {
  const n = a.n;
  const statisch = a.kind === 'str' ? n.value : n.quasis.map(q => q.value.cooked).join('\u0001');
  const par = a.parent;
  // keine Schlüssel/Property-Namen, keine import-Pfade
  if (par && par.type === 'Property' && par.key === n && !par.computed) continue;
  if (par && par.type === 'TaggedTemplateExpression') continue;
  if (par && par.type === 'CallExpression' && par.callee.type === 'Identifier' && par.callee.name === 'T' && par.arguments[0] === n) continue;   // schon T('…')
  if (n.start < SPRACHBLOCK_ENDE) continue;                                                                                                    // der Sprach-Block selbst (zweisprachige Knöpfe)
  if (par && par.type === 'MemberExpression' && par.property === n && par.computed && a.kind === 'str') { continue; }
  if (a.kind === 'str' && AUSSCHLUSS.has(n.value)) { verworfen.push([n.loc.start.line + zeilenVor, n.value, 'ausschluss']); continue; }
  if (AUSSCHLUSS_TEIL.some(t => statisch.includes(t))) continue;
  // Vorlagen, die nur aus Ausdrücken und Markup bestehen, ohne deutschen Text: nicht anfassen (die Ausdrücke werden einzeln geprüft)
  if (!istDeutsch(statisch)) {
    // übersehene Kandidaten: Großbuchstabe am Anfang + Leerzeichen, nur Buchstaben
    if (a.kind === 'str' && /^[A-ZÄÖÜ][a-zäöüß]+( [A-Za-zäöüß…·–,.!?:-]+)*$/.test(n.value) && n.value.length > 3) verworfen.push([n.loc.start.line + zeilenVor, n.value, 'nicht erkannt']);
    continue;
  }
  cands.push(Object.assign(a, { start: n.start, end: n.end, statisch }));
}

/* ---------- Block-/Inline-Tags ---------- */
const INLINE = new Set(['b', 'i', 'a', 'span', 'em', 'strong', 'u', 'small', 'code', 'sup', 'sub', 'mark', 'abbr', 'wbr']);
function tagName(tok) { const m = /^<\/?\s*([a-zA-Z][a-zA-Z0-9-]*)/.exec(tok); return m ? m[1].toLowerCase() : ''; }
const ATTR_TEXT = ['aria-label', 'title', 'placeholder', 'alt'];

const keys = [];   // { key, zeile, art }
function lit(s) { return "'" + s.replace(/\\/g, '\\\\').replace(/'/g, "\\'").replace(/\n/g, '\\n').replace(/\r/g, '') + "'"; }
function tplEsc(s) { return s.replace(/\\/g, '\\\\').replace(/`/g, '\\`').replace(/\$\{/g, '\\${'); }

/* Quelltext eines Bereichs, mit umgebauten Kandidaten darin */
function emitRange(a, b, exclude) {
  const inside = cands.filter(c => c.start >= a && c.end <= b && c !== exclude);
  inside.sort((x, y) => x.start - y.start || y.end - x.end);
  let out = '', pos = a;
  for (const c of inside) {
    if (c.start < pos) continue;
    out += code.slice(pos, c.start) + transformNode(c);
    pos = c.end;
  }
  return out + code.slice(pos, b);
}

/* Zerlegt statische Teile und Ausdrücke in Tokens: text | tag (mit Teilen) */
function tokenize(parts) {
  // parts: [{s:'text'} | {e:node}]
  const toks = [];
  let state = 'text', cur = { kind: 'text', parts: [] };
  const push = () => { if (cur.parts.length) toks.push(cur); };
  function addStr(s) { const last = cur.parts[cur.parts.length - 1]; if (last && typeof last.s === 'string') last.s += s; else cur.parts.push({ s }); }
  for (const p of parts) {
    if (p.e) { cur.parts.push({ e: p.e }); continue; }
    const s = p.s;
    for (let i = 0; i < s.length; i++) {
      const ch = s[i];
      if (state === 'text') {
        if (ch === '<' && /[a-zA-Z/!]/.test(s[i + 1] || '')) { push(); cur = { kind: 'tag', parts: [] }; addStr('<'); state = 'tag'; }
        else addStr(ch);
      } else if (state === 'tag') {
        addStr(ch);
        if (ch === '"') state = 'dq'; else if (ch === "'") state = 'sq';
        else if (ch === '>') { push(); cur = { kind: 'text', parts: [] }; state = 'text'; }
      } else if (state === 'dq') { addStr(ch); if (ch === '"') state = 'tag'; }
      else if (state === 'sq') { addStr(ch); if (ch === "'") state = 'tag'; }
    }
  }
  push();
  return toks;
}
const tokText = t => t.parts.map(p => (typeof p.s === 'string' ? p.s : '\u0002')).join('');   // Ausdrücke als Platzhalter

/* Argumente und Schlüsselstring aus einer Folge von Tokens */
function schluessel(toksArr, args) {
  let key = '';
  for (const t of toksArr) for (const p of t.parts) {
    if (typeof p.s === 'string') key += p.s;
    else { key += '{' + args.length + '}'; args.push(emitRange(p.e.start, p.e.end)); }
  }
  return key;
}

/* Attribut-Texte in einem Tag umbauen: aria-label="Text" → aria-label="${T('Text')}" */
function tagMitAttrT(t) {
  // t: Token vom Typ tag. Wir bauen den Text neu und ersetzen Attributwerte mit deutschem Text.
  let text = '';
  const roh = t.parts;
  // Zusammensetzen mit Platzhaltern, um Attribute per Regex zu finden
  const argList = [];
  let s = '';
  for (const p of roh) { if (typeof p.s === 'string') s += p.s; else { s += '\u0002' + argList.length + '\u0003'; argList.push(p.e); } }
  s = s.replace(new RegExp('(' + ATTR_TEXT.join('|') + ')="([^"]*)"', 'g'), (m, name, val) => {
    const plain = val.replace(/\u0002\d+\u0003/g, ' ');
    if (!istDeutsch(plain)) return m;
    const args = [];
    let key = val.replace(/\u0002(\d+)\u0003/g, (mm, i) => { const k = '{' + args.length + '}'; args.push(emitRange(argList[+i].start, argList[+i].end)); return k; });
    keys.push({ key, art: 'attr' });
    return name + '="${T(' + lit(key) + (args.length ? ', ' + args.join(', ') : '') + ')}"';
  });
  // übrige Ausdrücke wieder einsetzen
  s = s.replace(/\u0002(\d+)\u0003/g, (m, i) => '${' + emitRange(argList[+i].start, argList[+i].end) + '}');
  return s;
}

function transformNode(c) {
  const n = c.n;
  // Teile bestimmen
  let parts;
  if (c.kind === 'str') parts = [{ s: n.value }];
  else {
    parts = [];
    n.quasis.forEach((q, i) => { parts.push({ s: q.value.cooked }); if (i < n.expressions.length) parts.push({ e: n.expressions[i] }); });
  }
  const hatTag = parts.some(p => typeof p.s === 'string' && /<[a-zA-Z/!]/.test(p.s));
  // 1) einfacher Text ohne Markup
  if (!hatTag) {
    if (c.kind === 'str') {
      const orig = code.slice(n.start, n.end);
      keys.push({ key: n.value, art: 'text', zeile: n.loc.start.line + zeilenVor });
      return 'T(' + orig + ')';
    }
    // Vorlage ohne Tags: ganze Vorlage ist eine Einheit
    const args = [];
    const toksArr = [{ kind: 'text', parts }];
    const key = schluessel(toksArr, args);
    keys.push({ key, art: 'text', zeile: n.loc.start.line + zeilenVor });
    return 'T(' + lit(key) + (args.length ? ', ' + args.join(', ') : '') + ')';
  }
  // 2) mit Markup: tokenisieren, Einheiten an Block-Tags bilden
  const toks = tokenize(parts);
  const out = [];
  let i = 0;
  // Einheit: Folge aus text/inline-tag-Tokens zwischen Block-Tags
  while (i < toks.length) {
    const t = toks[i];
    const istBlock = t.kind === 'tag' && !(INLINE.has(tagName(tokText(t))) && !/^<br/i.test(tokText(t)));
    if (istBlock) { out.push(tagMitAttrT(t)); i++; continue; }
    // Einheit sammeln
    let j = i;
    while (j < toks.length && !(toks[j].kind === 'tag' && !(INLINE.has(tagName(tokText(toks[j]))) && !/^<br/i.test(tokText(toks[j]))))) j++;
    const einheit = toks.slice(i, j);
    const statischText = einheit.filter(x => x.kind === 'text').map(tokText).join('');
    if (!istDeutsch(statischText)) {
      // kein deutscher Text: unverändert (Ausdrücke wieder einsetzen)
      for (const x of einheit) out.push(x.kind === 'tag' ? tagMitAttrT(x) : x.parts.map(p => typeof p.s === 'string' ? tplEsc(p.s) : '${' + emitRange(p.e.start, p.e.end) + '}').join(''));
    } else {
      // Einheit als Ganzes: führende/abschließende Leerzeichen bleiben außerhalb
      const args = [];
      const roh = schluessel(einheit, args);
      const m = /^(\s*)([\s\S]*?)(\s*)$/.exec(roh);
      const key = m[2].replace(/\s*\n\s*/g, ' ');
      keys.push({ key, art: 'einheit', zeile: n.loc.start.line + zeilenVor });
      out.push(tplEsc(m[1]) + '${T(' + lit(key) + (args.length ? ', ' + args.join(', ') : '') + ')}' + tplEsc(m[3]));
    }
    i = j;
  }
  return '`' + out.join('') + '`';
}

/* Vorlagen, die nur Markup enthalten und deshalb keine Kandidaten sind, aber T-fähige Ausdrücke haben, werden von emitRange erfasst. */

if (MODE === 'bericht') {
  console.log('Kandidaten:', cands.length, '· Texteinheiten (T-Aufrufe):', (() => { const k = []; cands.forEach(c => transformNode(c)); return keys.length; })());
  console.log('\n--- nicht erkannt (Großbuchstabe + Wörter), bitte prüfen ---');
  const seen = new Set();
  for (const v of verworfen) { const k = v[1]; if (seen.has(k)) continue; seen.add(k); console.log(v[0], '|', v[2], '|', JSON.stringify(v[1]).slice(0, 90)); }
  process.exit(0);
}

/* ---------- umbauen ---------- */
cands.sort((a, b) => a.start - b.start);
const neu = emitRange(0, code.length);
const fertig = html.slice(0, open) + neu + html.slice(end);
fs.writeFileSync(FILE + '.vor-i18n', html);
fs.writeFileSync(FILE, fertig);
const einmalig = [...new Map(keys.map(k => [k.key, k])).values()];
fs.mkdirSync(path.join(ROOT, 'i18n'), { recursive: true });
fs.writeFileSync(path.join(ROOT, 'i18n', 'schluessel.json'), JSON.stringify(einmalig, null, 1));
console.log('fertig:', einmalig.length, 'Schlüssel,', keys.length, 'Stellen →', path.relative(ROOT, FILE));
