#!/usr/bin/env node
/* Listet alle Schlüssel T('…') aus index.html (Programmtext) als JSON: [{ key, zeile }].
   Dynamische Aufrufe (T(variable)) werden als { dynamisch: true, zeile } gemeldet.
   Aufruf: node tools/i18n-schluessel.js [index.html] */
const fs = require('fs'), path = require('path');
const acorn = require('../../03_STORE/tools/node_modules/acorn');
const file = path.resolve(process.argv[2] || path.join(__dirname, '..', 'index.html'));
const html = fs.readFileSync(file, 'utf8');
const MARK = '<script>\n/* ---------- Sprache (de/en)';
const start = html.indexOf(MARK);
if (start < 0) { console.error('Skript-Anfang nicht gefunden'); process.exit(1); }
const open = start + '<script>\n'.length;
const code = html.slice(open, html.indexOf('</script>', open));
const zeilen0 = html.slice(0, open).split('\n').length - 1;
const ast = acorn.parse(code, { ecmaVersion: 2022, locations: true });
const out = [];
(function walk(n) {
  if (!n || typeof n.type !== 'string') return;
  if (n.type === 'CallExpression' && n.callee.type === 'Identifier' && n.callee.name === 'T') {
    const a = n.arguments[0], zeile = n.loc.start.line + zeilen0;
    if (a && a.type === 'Literal' && typeof a.value === 'string') out.push({ key: a.value, zeile });
    else if (a && a.type === 'TemplateLiteral' && a.expressions.length === 0) out.push({ key: a.quasis[0].value.cooked, zeile });
    else out.push({ dynamisch: true, zeile });
  }
  for (const k in n) { if (k === 'loc' || k === 'type') continue; const v = n[k]; if (Array.isArray(v)) v.forEach(walk); else if (v && typeof v.type === 'string') walk(v); }
})(ast);
process.stdout.write(JSON.stringify(out));
