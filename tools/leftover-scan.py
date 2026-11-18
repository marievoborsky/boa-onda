#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Leftover-Scan: sucht deutsche Texte in der englischen Fassung.

Geprüft werden
  1. die englische Oberfläche: der sichtbare Text und die Beschriftungen (aria-label, placeholder, title, alt) in allen Ansichten,
     geöffnet in iPhone-Größe mit SPRACHE=en (Hilfsskript tools/leftover-dom.js, Chrome über puppeteer-core),
     dazu window.I18N_FEHLT (Schlüssel ohne Übersetzung)
  2. alle englischen Datendateien: lektionen/en/*.json (Lektionen, index.json, beispiele.json, leseworte.json), i18n/en.js, i18n/en-kern.js
Die Erkennung ist wie in zaehlskripte/zaehlen.py Wort für Wort: Wortlisten aus eindeutigen deutschen und portugiesischen Feldern
(tools/sprachen_lib.py) plus eine englische Wörterliste. Portugiesische Wörter, Eigennamen und Zahlen zählen nicht.
Ausnahmen (Wörter, die absichtlich so dastehen) stehen in tools/sprachen-erlaubt.txt.

Aufruf (von überall, Server für den Branch muss laufen):
  BASE=http://localhost:8130/ python3 tools/leftover-scan.py            alles
  BASE=… python3 tools/leftover-scan.py --vergleich                     dazu: dieselben Ansichten auf Deutsch öffnen, Gleiches melden
  python3 tools/leftover-scan.py --nur-daten                            ohne Browser
Rückgabewert 1, wenn deutsche Reste gefunden wurden."""
import glob, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sprachen_lib import BASE as APP, LEK, deutsch_woerter, plain

NODE = os.path.expanduser('~/.local/node/bin/node')
URL = os.environ.get('BASE', 'http://localhost:8130/')


def erlaubt():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sprachen-erlaubt.txt')
    out = {'ok', 'taxi', 'hotel', 'hostel', 'café', 'pasta', 'menu', 'baby', 'vs'}
    if os.path.exists(p):
        for z in open(p, encoding='utf-8'):
            z = z.split('#')[0].strip().lower()
            if z:
                out.add(z)
    return out


def pruefe_text(text, wo, erg, ok):
    if not isinstance(text, str) or not text.strip():
        return
    t = plain(text)
    rest = deutsch_woerter(t, ok)
    if rest or re.search(r'[„‚]', text) or re.search(r'[äöüßÄÖÜ]', t):
        erg.append((wo, sorted(set(rest))[:6], t[:110]))


def daten(ok):
    erg = []
    # Lektionen und Hilfsdateien
    for p in sorted(glob.glob(os.path.join(LEK, 'en', '*.json'))):
        name = os.path.basename(p)
        d = json.load(open(p, encoding='utf-8'))
        if name == 'index.json':
            for lid, v in d.get('lektionen', {}).items():
                for it in v.get('vocab', []):
                    pruefe_text(it.get('de'), f'{name}:{lid}.vocab', erg, ok)
                for dic in v.get('dicas', []):
                    pruefe_text(dic.get('title'), f'{name}:{lid}.dica-title', erg, ok)
                    pruefe_text(dic.get('text'), f'{name}:{lid}.dica-text', erg, ok)
        elif name == 'beispiele.json':
            for k, v in d.items():
                pruefe_text(v.get('de'), f'{name}:{k}', erg, ok)
        elif name == 'leseworte.json':
            for v in d:
                pruefe_text(v.get('de'), f'{name}:{v["pt"]}', erg, ok)
        elif isinstance(d, dict) and 'sections' in d:
            pruefe_text(d['subtitle'], f'{name}:subtitle', erg, ok)
            for i, s in enumerate(d['sections']):
                w = f'{name}:s{i}'
                pruefe_text(s.get('title'), w + '.title', erg, ok)
                for k in ('html', 'hint', 'gloss', 'intro'):
                    pruefe_text(s.get(k), f'{w}.{k}', erg, ok)
                for j, it in enumerate(s.get('items') or []):
                    if s['type'] == 'vocab':
                        pruefe_text(it.get('de'), f'{w}.w{j}', erg, ok)
                    else:
                        for k in ('q', 'a', 'warum'):
                            if k in it and (k != 'q' or '___' in it[k] or re.search(r'[A-Za-z]{3}', it[k])):
                                pruefe_text(it.get(k), f'{w}.i{j}.{k}', erg, ok)
                        for o in it.get('opts') or []:
                            pruefe_text(o, f'{w}.i{j}.opts', erg, ok)
                for j, it in enumerate(s.get('questions') or []):
                    pruefe_text(it.get('a'), f'{w}.q{j}.a', erg, ok)
    # Wörterbuch-Dateien (JavaScript mit JSON darin)
    for name in ('en.js', 'en-kern.js'):
        p = os.path.join(APP, 'i18n', name)
        if not os.path.exists(p):
            continue
        s = open(p, encoding='utf-8').read()
        m = re.search(r'=\s*(\{.*?\});\s*(?:\nwindow|\Z)', s, re.S)
        if m:
            for k, v in json.loads(m.group(1)).items():
                pruefe_text(re.sub(r'<[^>]*>', ' ', v), f'i18n/{name}:{k[:40]}', erg, ok)
    return erg


def oberflaeche(ok):
    erg = []
    r = subprocess.run([NODE, os.path.join(APP, 'tools', 'leftover-dom.js')], capture_output=True, text=True, env=dict(os.environ, BASE=URL))
    if r.returncode != 0:
        print('Browser-Teil fehlgeschlagen:', r.stderr[-400:]); return erg, None
    d = json.loads(r.stdout)
    for ansicht, texte in d['ansichten'].items():
        if ansicht == 'sprache-sheet':          # Sprachnamen und Beschriftung stehen absichtlich in beiden Sprachen
            continue
        for t in texte:
            pruefe_text(t, 'Oberfläche:' + ansicht, erg, ok)
    fehlt = d.get('fehlt', [])
    return erg, d


def unuebersetzt(ok):
    """Zweiter Test: dieselben Ansichten auf Deutsch und auf Englisch öffnen. Ein Textstück, das in beiden Sprachen
    gleich lautet und nicht reines Portugiesisch ist, wurde wahrscheinlich nicht übersetzt (auch wenn die Wortliste
    das Wort nicht als Deutsch kennt, zum Beispiel „Gesamt“)."""
    from sprachen_lib import nicht_pt_woerter
    # Wörter, die in beiden Sprachen gleich geschrieben werden, und portugiesische Wörter der Oberfläche (Spielnamen, Beispielzeilen),
    # die nicht in den Lektionen vorkommen und deshalb nicht in der Wortliste stehen. Alle 89 Funde des ersten Laufs waren solche.
    ok = set(ok) | {'name', 'text', 'bonus', 'streak', 'newsletter', 'premium', 'dica', 'example', 'you',
                    'textos', 'rotina', 'clube', 'haver', 'jogos', 'memória', 'escuta', 'lindo', 'esplanada', 'alemãs', 'surfes'}
    out = {}
    for sp in ('de', 'en'):
        r = subprocess.run([NODE, os.path.join(APP, 'tools', 'leftover-dom.js')], capture_output=True, text=True, env=dict(os.environ, BASE=URL, SPRACHE=sp))
        if r.returncode != 0:
            print('Vergleich fehlgeschlagen:', sp, r.stderr[-300:]); return []
        out[sp] = json.loads(r.stdout)
    erg = []
    for ansicht, texte in out['en']['ansichten'].items():
        if ansicht in ('sprache-sheet',):
            continue
        de_texte = set(out['de']['ansichten'].get(ansicht, []))
        for t in texte:
            if t in de_texte and len(t) >= 3:
                w = [x for x in nicht_pt_woerter(t) if len(x) >= 3 and x.lower() not in ok]
                if w and not re.fullmatch(r'[\W\d_]*', t):
                    erg.append((f'gleich in de und en ({ansicht})', sorted(set(w))[:6], t[:110]))
    return erg


def main():
    ok = erlaubt()
    erg = daten(ok)
    n_daten = len(erg)
    d = None
    if '--nur-daten' not in sys.argv:
        e2, d = oberflaeche(ok)
        erg += e2
        if '--vergleich' in sys.argv:
            erg += unuebersetzt(ok)
    for wo, woerter, text in erg[:150]:
        print(f'  {wo}\n     {woerter} | {text!r}')
    if len(erg) > 150:
        print(f'  … {len(erg) - 150} weitere')
    fehlt = (d or {}).get('fehlt', [])
    print(f'\nDaten: {n_daten} Funde · Oberfläche: {len(erg) - n_daten} Funde' + (f' · Schlüssel ohne Übersetzung (I18N_FEHLT): {len(fehlt)}' if d else ''))
    for k in fehlt[:60]:
        print('   fehlt:', repr(k)[:110])
    return 1 if (erg or fehlt) else 0


if __name__ == '__main__':
    sys.exit(main())
