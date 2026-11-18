#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hilfe für die englischen Lektionen: nur die zu übersetzenden Felder herausziehen und wieder einmischen.

Eine englische Lektion entsteht aus der deutschen Datei (lektionen/tagNN.json) plus einer „Einheiten“-Datei, die nur die
englischen Texte enthält: { "<Pfad>": "<englischer Text>" }. Alles, was nicht in den Einheiten steht (Portugiesisch, IPA,
Audio-IDs, Namen, Struktur), kommt unverändert aus der deutschen Datei. So kann beim Übersetzen nichts Portugiesisches
oder Technisches kaputtgehen.

Pfade (Punktschreibweise, Zahlen sind Indizes):
  title · subtitle · sections.3.title · sections.3.html · sections.4.hint · sections.9.gloss · sections.5.intro
  sections.2.items.0.de                       (vocab)
  sections.6.items.1.q · .a · .warum · .opts.0   (exercise)
  sections.9.questions.0.q · .a               (story)

Aufruf (von überall):
  python3 tools/en-bauen.py extrahieren tag01            zeigt alle Felder mit Kontext (zum Übersetzen)
  python3 tools/en-bauen.py extrahieren tag01 -o DATEI   schreibt eine Einheiten-Vorlage (deutsche Texte als Werte)
  python3 tools/en-bauen.py mischen tag01 DATEI          baut lektionen/en/tag01.json
  python3 tools/en-bauen.py fehlt tag01 DATEI            welche deutschen Felder noch keine Übersetzung haben
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sprachen_lib import LEK, lade, plain, deutsch_woerter, nicht_pt_woerter

EN_DIR = os.path.join(LEK, 'en')


def felder(d):
    """Alle Felder, die deutsch sein können: (pfad, wert, art)."""
    out = [('title', d['title'], 'title'), ('subtitle', d['subtitle'], 'subtitle')]
    for i, s in enumerate(d['sections']):
        p = f'sections.{i}'
        t = s['type']
        out.append((p + '.title', s['title'], 'abschnittstitel'))
        if t in ('note', 'speak'):
            out.append((p + '.html', s['html'], t))
        elif t == 'vocab':
            for j, it in enumerate(s['items']):
                out.append((f'{p}.items.{j}.de', it['de'], 'wort'))
        elif t == 'reading':
            out.append((p + '.hint', s['hint'], 'hinweis'))
        elif t == 'story':
            out.append((p + '.gloss', s['gloss'], 'hinweis'))
            for j, it in enumerate(s['questions']):
                out.append((f'{p}.questions.{j}.q', it['q'], 'frage'))
                out.append((f'{p}.questions.{j}.a', it['a'], 'antwort'))
        elif t == 'exercise':
            if s.get('intro'):
                out.append((p + '.intro', s['intro'], 'hinweis'))
            for j, it in enumerate(s['items']):
                q = f'{p}.items.{j}'
                out.append((q + '.q', it['q'], 'frage'))
                for k, o in enumerate(it.get('opts') or []):
                    out.append((f'{q}.opts.{k}', o, 'option'))
                out.append((q + '.a', it['a'], 'antwort'))
                if it.get('warum'):
                    out.append((q + '.warum', it['warum'], 'erklaerung'))
    return out


def braucht_uebersetzung(text):
    """Feld enthält etwas, das nicht eindeutig Portugiesisch ist: übersetzen oder bewusst unverändert lassen."""
    return bool(nicht_pt_woerter(text)) or bool(re.search(r'[äöüßÄÖÜ]', text))


def setze(d, pfad, wert):
    teile = pfad.split('.')
    o = d
    for t in teile[:-1]:
        o = o[int(t)] if isinstance(o, list) else o[t]
    last = teile[-1]
    if isinstance(o, list):
        o[int(last)] = wert
    else:
        o[last] = wert


def hole(d, pfad):
    o = d
    for t in pfad.split('.'):
        o = o[int(t)] if isinstance(o, list) else o[t]
    return o


def dumpen(d):
    return json.dumps(d, indent=1, ensure_ascii=False)


def main():
    if len(sys.argv) < 3:
        print(__doc__); return 1
    cmd, lid = sys.argv[1], sys.argv[2]
    de = lade(os.path.join(LEK, lid + '.json'))
    if cmd == 'extrahieren':
        out = {}
        for pfad, wert, art in felder(de):
            if isinstance(wert, str) and (braucht_uebersetzung(wert) or art in ('title', 'abschnittstitel', 'subtitle')):
                out[pfad] = wert
        if '-o' in sys.argv:
            ziel = sys.argv[sys.argv.index('-o') + 1]
            with open(ziel, 'w', encoding='utf-8') as f:
                json.dump(out, f, ensure_ascii=False, indent=1)
            print(f'{len(out)} Einheiten → {ziel}')
        else:
            for p, w in out.items():
                print(f'{p}\n    {w}')
        return 0
    if cmd in ('mischen', 'fehlt'):
        einheiten = lade(sys.argv[3])
        if cmd == 'fehlt':
            n = 0
            for pfad, wert, art in felder(de):
                if isinstance(wert, str) and braucht_uebersetzung(wert) and pfad not in einheiten:
                    n += 1; print(f'{pfad}\n    {wert}')
            print(f'{n} Felder mit deutschem Text ohne Übersetzung')
            return 1 if n else 0
        en = json.loads(json.dumps(de))
        gueltig = {p for p, _, _ in felder(de)}
        unbekannt = [p for p in einheiten if p not in gueltig]
        if unbekannt:
            print('unbekannte Pfade:', unbekannt[:10]); return 1
        for pfad, wert in einheiten.items():
            if not isinstance(wert, str):
                print('kein Text bei', pfad); return 1
            setze(en, pfad, wert)
        os.makedirs(EN_DIR, exist_ok=True)
        ziel = os.path.join(EN_DIR, lid + '.json')
        with open(ziel, 'w', encoding='utf-8') as f:
            f.write(dumpen(en))
        print(f'{len(einheiten)} Einheiten → {os.path.relpath(ziel, LEK)}')
        return 0
    print(__doc__); return 1


if __name__ == '__main__':
    sys.exit(main())
