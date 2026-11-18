#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Prüft das englische Wörterbuch (i18n/en.js) gegen die Schlüssel in index.html.

  - fehlt: Schlüssel im Programm ohne englischen Eintrag (zählt als Fehler, außer bei Schlüsseln ohne Buchstaben)
  - übrig: Einträge ohne Schlüssel im Programm (Warnung; Kursliste und Regeln ausgenommen)
  - Platzhalter {0}, {1} … gleich, HTML-Tags gleich, Leerzeichen am Rand gleich
  - keine deutschen Wörter und keine „ “ im Englischen
Aufruf (von überall):  python3 tools/pruefe-i18n.py [--warnungen]"""
import json, os, re, subprocess, sys
from html.parser import HTMLParser
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sprachen_lib import deutsch_woerter, BASE

NODE = os.path.expanduser('~/.local/node/bin/node')


def schluessel_im_programm():
    r = subprocess.run([NODE, os.path.join(BASE, 'tools', 'i18n-schluessel.js')], capture_output=True, text=True, check=True)
    arr = json.loads(r.stdout)
    dyn = [a for a in arr if a.get('dynamisch')]
    return {a['key']: a['zeile'] for a in arr if 'key' in a}, dyn


class P(HTMLParser):
    def __init__(s):
        super().__init__(); s.t = []; s.stack = []
    def handle_starttag(s, tag, attrs):
        s.stack.append(tag)
        d = dict(attrs)
        for n, v in attrs:
            if n in ('aria-label', 'placeholder', 'title', 'alt') and v:
                s.t.append(v.strip())
        if tag == 'meta' and d.get('name') == 'description' and d.get('content'):
            s.t.append(d['content'].strip())
    def handle_endtag(s, tag):
        if s.stack: s.stack.pop()
    def handle_data(s, d):
        if s.stack and s.stack[-1] in ('script', 'style'): return
        d = d.strip()
        if d and re.search(r'[A-Za-zÄÖÜäöüß]{2}', d): s.t.append(d)


def statische_texte(html):
    kopf = html[:html.index('</head>')]
    kopf = re.sub(r'<script>.*?</script>', '', kopf, flags=re.S)
    body = html[html.index('<body>'):html.index('<script src="data.js">')]
    out = []
    for teil in (kopf, body):
        p = P(); p.feed(teil)
        out += p.t
    return {t for t in out if not re.match(r'^[\W\d_]+$', t)}


def lade_woerterbuch():
    s = open(os.path.join(BASE, 'i18n', 'en.js'), encoding='utf-8').read()
    m = re.search(r'window\.I18N_EN = (\{.*?\});\nwindow', s, re.S)
    return json.loads(m.group(1))


def tags(t):
    return re.findall(r'</?[a-zA-Z][^>]*>', t)


def main():
    zeig = '--warnungen' in sys.argv
    html = open(os.path.join(BASE, 'index.html'), encoding='utf-8').read()
    keys, dyn = schluessel_im_programm()
    stat = {k: 0 for k in statische_texte(html)}
    alle = dict(stat); alle.update(keys)
    wb = lade_woerterbuch()
    fehler, warn = [], []
    for d in dyn:
        warn.append(f'Zeile {d["zeile"]}: T() mit nicht festem Schlüssel (kann nicht geprüft werden)')
    for k, z in sorted(alle.items(), key=lambda x: x[1]):
        if not re.search(r'[A-Za-zÄÖÜäöüß]{2}', re.sub(r'<[^>]*>', '', k)):
            continue
        if k not in wb:
            fehler.append(f'fehlt (Zeile {z}): {k[:90]!r}'); continue
        v = wb[k]
        if sorted(re.findall(r'\{\d+\}', k)) != sorted(re.findall(r'\{\d+\}', v)):
            fehler.append(f'Platzhalter verschieden (Zeile {z}): {k[:60]!r} → {v[:60]!r}')
        if [re.sub(r'\s+', ' ', t) for t in tags(k)] != [re.sub(r'\s+', ' ', t) for t in tags(v)]:
            fehler.append(f'HTML-Tags verschieden (Zeile {z}): {k[:60]!r} → {v[:60]!r}')
        if (k[:1].isspace() != v[:1].isspace()) or (k[-1:].isspace() != v[-1:].isspace()):
            warn.append(f'Leerzeichen am Rand verschieden (Zeile {z}): {k!r} → {v!r}')
        if re.search(r'[„‚]', v):
            fehler.append(f'deutsche Anführungszeichen (Zeile {z}): {v[:60]!r}')
        rest = deutsch_woerter(re.sub(r'<[^>]*>', ' ', v), {'ok'})
        if rest and v != k:
            warn.append(f'deutsche Wörter? {sorted(set(rest))[:5]} in {v[:70]!r}')
    uebrig = [k for k in wb if k not in alle and not k.startswith('@')]
    for k in uebrig:
        warn.append(f'übrig (kein Schlüssel im Programm): {k[:80]!r}')
    print(f'Schlüssel im Programm: {len(keys)} · statische Texte: {len(stat)} · Wörterbuch: {len(wb)} Einträge')
    print(f'{len(fehler)} Fehler, {len(warn)} Warnungen')
    for f in fehler[:80]: print('  FEHLER', f)
    if len(fehler) > 80: print(f'  … {len(fehler) - 80} weitere')
    if zeig:
        for w in warn[:120]: print('  warn  ', w)
    return 1 if fehler else 0


if __name__ == '__main__':
    sys.exit(main())
