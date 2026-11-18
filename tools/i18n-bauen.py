#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Baut das englische Wörterbuch der App: i18n/en.js (Oberfläche) und i18n/en-kern.js (Kernvokabeln).

Quellen (alle unter tools/uebersetzung-en/ und i18n/):
  ui-1.json, ui-2.json, ui-3.json    { "<deutscher Schlüssel>": "<englischer Text>" }   (Oberfläche und statische Texte)
  i18n/en-extra.json                 { "<Schlüssel>": "<Text>" }   (Texte nur für die englische Fassung, Schlüssel mit @, und neue Schlüssel)
  lessons-sub-*.json                 { "tagNN": "<englische Kurzbeschreibung>" }   → Schlüssel = deutsche `sub`-Zeile aus der LESSONS-Liste in index.html
  kern-en.json                       { "<Kernwort-ID>": "<englische Bedeutung>" }   → i18n/en-kern.js

  python3 tools/i18n-bauen.py
"""
import glob, json, os, re, sys
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UE = os.path.join(BASE, 'tools', 'uebersetzung-en')


def lade(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def main():
    woerterbuch = {}
    for p in sorted(glob.glob(os.path.join(UE, 'ui-[0-9].json'))):
        woerterbuch.update(lade(p))
    extra = os.path.join(BASE, 'i18n', 'en-extra.json')
    if os.path.exists(extra):
        woerterbuch.update(lade(extra))
    # Kursliste: deutsche sub-Zeile → englische
    html = open(os.path.join(BASE, 'index.html'), encoding='utf-8').read()
    subs = {}
    for m in re.finditer(r"\{ id: '(tag\d+|sagres)', label: T\('((?:[^'\\]|\\.)*)'\), sub: T\('((?:[^'\\]|\\.)*)'\)", html):
        subs[m.group(1)] = m.group(3).replace("\\'", "'")
    n_sub = 0
    for p in sorted(glob.glob(os.path.join(UE, 'lessons-sub-*.json'))):
        for lid, en in lade(p).items():
            de = subs.get(lid)
            if de:
                woerterbuch[de] = en; n_sub += 1
    regeln = [[r'^Tag (\d+)', 'Day $1']]
    kopf = '/* Englisches Wörterbuch der Oberfläche. Erzeugt von tools/i18n-bauen.py, nicht von Hand ändern (Quellen: tools/uebersetzung-en/ui-*.json, i18n/en-extra.json). */\n'
    os.makedirs(os.path.join(BASE, 'i18n'), exist_ok=True)
    with open(os.path.join(BASE, 'i18n', 'en.js'), 'w', encoding='utf-8') as f:
        f.write(kopf + 'window.I18N_EN = ' + json.dumps(dict(sorted(woerterbuch.items())), ensure_ascii=False, indent=0) + ';\n')
        f.write('window.I18N_EN_REGELN = [' + ', '.join('[/%s/, %s]' % (r, json.dumps(e, ensure_ascii=False)) for r, e in regeln) + '];\n')
    print(f'i18n/en.js: {len(woerterbuch)} Einträge (davon {n_sub} Kursliste)')
    kern = os.path.join(UE, 'kern-en.json')
    if os.path.exists(kern):
        k = lade(kern)
        with open(os.path.join(BASE, 'i18n', 'en-kern.js'), 'w', encoding='utf-8') as f:
            f.write('/* Englische Bedeutungen der Kernvokabeln (data.js). Erzeugt von tools/i18n-bauen.py aus tools/uebersetzung-en/kern-en.json. */\n')
            f.write('window.VOCAB_EN = ' + json.dumps(dict(sorted(k.items())), ensure_ascii=False, indent=0) + ';\n')
        print(f'i18n/en-kern.js: {len(k)} Einträge')


if __name__ == '__main__':
    main()
