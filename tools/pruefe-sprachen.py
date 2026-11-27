#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Prüft jede englische Lektionsdatei (lektionen/en/*.json) gegen die deutsche (lektionen/*.json).

Fehler (muss behoben werden) und Warnungen (ansehen):
  - gleiche Felder, gleiche Zahl an Abschnitten, Zeilen, Aufgaben, Antworten, Optionen, Lücken (___)
  - der lange Strich „ – “ zwischen Lösung und Erklärung bleibt (exTeile() der App trennt dort)
  - Portugiesisch und Technik unverändert: pt, ipa, audio, who, satz, id, Geschichten, portugiesische Optionen und Lösungen
  - tippbare Lösungen: Alternativen werden in der App bei „ / “, „·“ und „ oder “/„ or “ getrennt
  - Richtig/Falsch: dieselbe Option bleibt die richtige
  - keine deutschen Wörter und keine deutsche Typografie („ “) in englischen Feldern
  - (informal)/(formal) bei du/Sie-Aufgaben (Warnung)

Aufruf (von überall):
  python3 tools/pruefe-sprachen.py                   alle Dateien in lektionen/en/
  python3 tools/pruefe-sprachen.py tag01 tag02       nur diese
  python3 tools/pruefe-sprachen.py --warnungen       Warnungen mitzeigen
  python3 tools/pruefe-sprachen.py --stand           Übersicht: welche Lektionen gibt es auf Englisch
Rückgabewert 1, wenn es Fehler gibt.
"""
import glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sprachen_lib import (BASE, LEK, lade, lektions_ids, staffel1_ids, plain, toks, deutsch_woerter, korpus_lexika, ist_englisch, nicht_pt_woerter)

EN_DIR = os.path.join(LEK, 'en')
TRENNER = ' – '

# Wörter, die in englischem Text vorkommen dürfen, obwohl sie zufällig deutsch aussehen
ERLAUBT = {'ok', 'taxi', 'hotel', 'hostel', 'café', 'pasta', 'menu', 'baby', 'rock', 'gift', 'bad', 'hell', 'rat', 'art', 'kind',
           'was', 'will', 'also', 'man', 'war', 'bin', 'die', 'so', 'me', 'one', 'in', 'an', 'all', 'sie', 'viel', 'dann', 'mal'}
def _lade_erlaubt():
    pfad = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sprachen-erlaubt.txt')
    out = set()
    if os.path.exists(pfad):
        for z in open(pfad, encoding='utf-8'):
            z = z.split('#')[0].strip().lower()
            if z:
                out.add(z)
    return out


ERLAUBT = ERLAUBT | _lade_erlaubt()
UK_SCHREIBUNG = re.compile(r'\b(colour|favourite|honour|neighbour|behaviour|centre|theatre|programme|practise|travelling|travelled|'
                           r'organise|realise|recognise|specialise|grey|metre|litre|licence|catalogue|dialogue-?box|whilst|learnt|spelt)\b', re.I)
BANNED = re.compile(r'\b(real (voices|people|speakers)|native (speakers?|recordings?)|recorded by)\b', re.I)
DE_GLEICH = {'sei', 'esse'}   # deutsche Wörter, die wie portugiesische aussehen („Sei nicht …“, „es sei“, „esse ich“): fehlen sie im Englischen, nur Warnung


IDENTISCH = '--identisch' in sys.argv


def norm(t):
    return re.sub(r'\s+', ' ', re.sub(r'[.!?,;:«»"“”]', '', t.lower())).strip()


def ex_teile(it):
    """Wie exTeile() in index.html."""
    a = it.get('a', '') or ''
    if it.get('warum'):
        return a, it['warum']
    pruefbar = it.get('opts') or it.get('satz') or '___' in (it.get('q') or '')
    if pruefbar and TRENNER in a:
        p = a.split(TRENNER)
        return p[0], TRENNER.join(p[1:])
    return a, ''


def hat_deutsch(text):
    return bool(deutsch_woerter(text, ERLAUBT)) or bool(re.search(r'[äöüß]', text or ''))


def art_von(text):
    """'pt', wenn das deutsche Feld nur Portugiesisch enthält (muss gleich bleiben), sonst 'mix'."""
    if re.search(r'\(\d+ P\.\)|Auswertung', text or ''):     # Testpunkte im Titel: wird „(N pts)“
        return 'mix'
    return 'mix' if (nicht_pt_woerter(text) or re.search(r'[äöüß]', text or '')) else 'pt'


def pt_token(text):
    """Portugiesische Wörter eines Feldes (nach dem Korpus-Lexikon)."""
    PT, DE = korpus_lexika()
    out = []
    for seg in re.split(r'[:;.!?()«»„“”"]|\s[·–→=/]\s', plain(text)):
        for t in toks(seg):
            w = t.lower()
            if PT[w] and PT[w] > DE[w] * 2 and not ist_englisch(w) and len(w) > 2:
                out.append(w)
    return out


class Bericht:
    def __init__(self, name):
        self.name, self.fehler, self.warn = name, [], []

    def f(self, pfad, text):
        self.fehler.append(f'{pfad}: {text}')

    def w(self, pfad, text):
        self.warn.append(f'{pfad}: {text}')


def vergleiche_text(b, pfad, de, en, art, *, streng_pt=True):
    """art: 'pt' (muss gleich sein), 'de' (muss übersetzt sein), 'mix' (Portugiesisches bleibt, Deutsches wird übersetzt)."""
    if not isinstance(en, str):
        b.f(pfad, f'fehlt oder kein Text (Quelle: {de!r:.60})'); return
    if art == 'pt':
        if de != en:
            b.f(pfad, f'Portugiesisch/Technik verändert: {de!r:.70} → {en!r:.70}')
        return
    if not en.strip():
        b.f(pfad, 'leer'); return
    if de == en and hat_deutsch(de):
        b.f(pfad, f'nicht übersetzt: {de!r:.80}')
    if de == en and not hat_deutsch(de):
        if nicht_pt_woerter(de) and art != 'pt' and not re.match(r'Dica d[oa] \w+$', de.strip()) and IDENTISCH:
            b.w(pfad, f'identisch zur deutschen Fassung (Absicht?): {de!r:.70}')
        return                                           # reiner Eigenname/Portugiesisch/Zahl: bleibt
    PT_, DE_ = korpus_lexika()
    # Wörter, die schon in der deutschen Fassung desselben Feldes stehen und im Korpus als Portugiesisch vorkommen
    aus_quelle = {t.lower() for t in toks(plain(de)) if PT_[t.lower()] > 0}
    rest = deutsch_woerter(plain(en), ERLAUBT | aus_quelle)
    if rest or re.search(r'[äöüßÄÖÜ]', en):
        b.f(pfad, f'deutsche Wörter im englischen Text: {sorted(set(rest))[:8]} | {plain(en)[:90]!r}')
    if re.search(r'[„‚]', en):
        b.f(pfad, 'deutsche Anführungszeichen „ im englischen Text (bitte “ ”)')
    if '—' in plain(en):
        b.w(pfad, 'Geviertstrich — im Text (Stil: Komma oder Punkt)')
    if UK_SCHREIBUNG.search(plain(en)):
        b.w(pfad, f'britische Schreibweise: {UK_SCHREIBUNG.search(plain(en)).group(0)}')
    if BANNED.search(plain(en)):
        b.f(pfad, f'verbotene Werbung mit echten Stimmen: {BANNED.search(plain(en)).group(0)}')
    # Portugiesisches bleibt
    pt_de, pt_en = pt_token(de), pt_token(en)
    fehlend = [w for w in set(pt_de) if pt_de.count(w) > pt_en.count(w)]
    if fehlend:
        nur_gleich = all(w in DE_GLEICH for w in fehlend)
        (b.f if (streng_pt and art == 'mix' and len(plain(de)) < 160 and not nur_gleich) else b.w)(pfad, f'portugiesische Wörter aus der deutschen Fassung fehlen: {sorted(fehlend)[:8]}')


def vergleiche_tags(b, pfad, de, en):
    for tag in ('br', 'b', 'i'):
        nd = len(re.findall(rf'<{tag}\b', de)); ne = len(re.findall(rf'<{tag}\b', en))
        if nd != ne:
            b.w(pfad, f'Anzahl <{tag}> {nd} → {ne}')
    if re.sub(r'<(/?)(br|b|i)\b[^>]*>', '', en).count('<') != re.sub(r'<(/?)(br|b|i)\b[^>]*>', '', de).count('<'):
        b.f(pfad, 'andere HTML-Tags als im Deutschen')


def sol_gleich(sol_de, sol_en):
    """Tippbare Lösung: gleich, nur „ oder “ → „ or “; Klammern mit deutscher Erklärung dürfen englisch werden,
    Klammern mit portugiesischem Zusatz (optionale Wörter) müssen gleich bleiben."""
    erwartet = sol_de.replace(' oder ', ' or ')
    if sol_en == erwartet:
        return True
    g_de, g_en = re.findall(r'\(.*?\)', erwartet), re.findall(r'\(.*?\)', sol_en)
    if len(g_de) != len(g_en):
        return False
    r_de, r_en = re.sub(r'\(.*?\)', '()', erwartet), re.sub(r'\(.*?\)', '()', sol_en)
    if r_de != r_en:
        return False
    return all(x == y or nicht_pt_woerter(x) for x, y in zip(g_de, g_en))


def pruefe_item(b, pfad, de, en, ctx):
    """Eine Aufgabe (exercise.items[] oder story.questions[])."""
    if set(de) != set(en):
        b.f(pfad, f'Felder verschieden: {sorted(de)} ↔ {sorted(en)}'); return
    # Frage
    q_de, q_en = de.get('q', ''), en.get('q', '')
    if q_de.count('___') != q_en.count('___'):
        b.f(pfad + '.q', f'Lücken ___: {q_de.count("___")} → {q_en.count("___")}')
    if 'satz' in de and de['satz'] != en['satz']:
        b.f(pfad + '.satz', 'satz (Portugiesisch) verändert')
    q_art = art_von(q_de)
    vergleiche_text(b, pfad + '.q', q_de, q_en, q_art)
    # du/Sie
    if re.search(r'\b(?:[Dd]u|[Dd]ir|[Dd]ich|[Dd]ein\w*|[Ee]uch|Ihnen|Ihr\w*|[Ff]rag|[Ss]ag)\b|\b\w+en Sie\b|\(du\)|\(Sie\)', q_de) and ('satz' in de or '___' in q_de or de.get('a', '').count(' – ') == 0):
        if not re.search(r'\((informal|formal|you all|plural|your[^)]*)\)|\binformal\b|\bformal\b|\bplural\b', q_en, re.I):
            b.w(pfad + '.q', 'du/Sie in der deutschen Aufgabe: (informal) / (formal) fehlt im Englischen')
    # Optionen
    if 'opts' in de:
        od, oe = de['opts'], en['opts']
        if not (isinstance(oe, list) and len(od) == len(oe)):
            b.f(pfad + '.opts', f'Zahl der Optionen {len(od)} → {len(oe) if isinstance(oe, list) else "?"}')
        else:
            for i, (x, y) in enumerate(zip(od, oe)):
                vergleiche_text(b, f'{pfad}.opts[{i}]', x, y, art_von(x))
    # Antwort
    a_de, a_en = de.get('a', ''), en.get('a', '')
    if a_de.count(TRENNER) != a_en.count(TRENNER):
        b.f(pfad + '.a', f'Trenner „{TRENNER.strip()}“: {a_de.count(TRENNER)} → {a_en.count(TRENNER)} (exTeile() der App trennt dort)')
    sol_de, warum_de = ex_teile(de)
    sol_en, warum_en = ex_teile(en)
    if bool(warum_de) != bool(warum_en):
        b.f(pfad + '.a', 'Erklärung nach „ – “ fehlt oder kommt neu dazu')
    if 'warum' in de:
        vergleiche_text(b, pfad + '.warum', de['warum'], en.get('warum'), 'mix')
    typed = '___' in q_de and 'opts' not in de and 'satz' not in de
    if 'opts' in de and isinstance(en.get('opts'), list) and len(de['opts']) == len(en['opts']):
        idx = [i for i, o in enumerate(de['opts']) if norm(o) == norm(sol_de)]
        if idx:
            if norm(en['opts'][idx[0]]) != norm(sol_en):
                b.f(pfad + '.a', f'Lösung {sol_en!r} passt nicht zur Option {en["opts"][idx[0]]!r} (im Deutschen Option {idx[0] + 1})')
        else:
            b.w(pfad + '.a', f'deutsche Lösung {sol_de!r} steht nicht in den Optionen')
    elif typed or 'satz' in de:
        if not sol_gleich(sol_de, sol_en):
            b.f(pfad + '.a', f'tippbare/portugiesische Lösung verändert: {sol_de!r} → {sol_en!r} (Alternativen mit „ or “ statt „ oder “)')
    else:
        a_art = art_von(sol_de)
        vergleiche_text(b, pfad + '.a', sol_de, sol_en, a_art)
    if warum_de:
        vergleiche_text(b, pfad + '.a(Erklärung)', warum_de, warum_en, 'mix', streng_pt=False)


def pruefe_lektion(lid):
    b = Bericht(lid)
    p_de, p_en = os.path.join(LEK, lid + '.json'), os.path.join(EN_DIR, lid + '.json')
    if not os.path.exists(p_de):
        b.f(lid, 'deutsche Datei fehlt'); return b
    if not os.path.exists(p_en):
        b.f(lid, 'englische Datei fehlt'); return b
    try:
        de, en = lade(p_de), lade(p_en)
    except Exception as e:
        b.f(lid, f'JSON kaputt: {e}'); return b
    if list(de) != list(en):
        b.f(lid, f'Felder oben verschieden: {list(de)} ↔ {list(en)}')
    if de.get('id') != en.get('id'):
        b.f('id', f'{de.get("id")} → {en.get("id")}')
    # Titel: portugiesisch → gleich
    vergleiche_text(b, 'title', de['title'], en.get('title'), art_von(de['title']))
    vergleiche_text(b, 'subtitle', de['subtitle'], en.get('subtitle'), 'de')
    sd, se = de['sections'], en.get('sections') or []
    if len(sd) != len(se):
        b.f('sections', f'Zahl der Abschnitte {len(sd)} → {len(se)}'); return b
    for i, (x, y) in enumerate(zip(sd, se)):
        p = f'sections[{i}]'
        if x['type'] != y.get('type'):
            b.f(p, f'type {x["type"]} → {y.get("type")}'); continue
        if list(x) != list(y):
            b.f(p, f'Felder verschieden: {list(x)} ↔ {list(y)}'); continue
        t = x['type']
        # Abschnittstitel
        vergleiche_text(b, p + '.title', x['title'], y['title'], art_von(x['title']))
        nx = re.findall(r'\d+[a-z]?', x['title']); ny = re.findall(r'\d+[a-z]?', y['title'])
        if nx != ny:
            b.f(p + '.title', f'Zahlen im Titel {nx} → {ny}')
        for dica in re.findall(r'Dica d[oa] \w+', x['title']):
            if dica not in y['title']:
                b.f(p + '.title', f'„{dica}“ muss im Titel stehen bleiben (die App erkennt die Figur daran)')
        if re.search(r'\(\d+ P\.\)', x['title']) and not re.search(r'\(%s pts\)' % re.search(r'\((\d+) P\.\)', x['title']).group(1), y['title']):
            b.f(p + '.title', 'Testpunkte: „(N P.)“ muss „(N pts)“ werden')
        if re.search(r'Auswertung', x['title']) and 'Scoring' not in y['title']:
            b.f(p + '.title', '„Auswertung“ muss „Scoring“ werden (die App erkennt den Abschnitt daran)')
        if t in ('note', 'speak'):
            vergleiche_text(b, p + '.html', x['html'], y['html'], 'mix')
            vergleiche_tags(b, p + '.html', x['html'], y['html'])
            if re.search(r'<b>\s*\d+\s*[–-]\s*\d+', x['html']):
                zeilen_x = re.findall(r'<b>\s*\d+\s*[–-]\s*\d+\s*:?</b>|unter\s+\d+', x['html'])
                zeilen_y = re.findall(r'<b>\s*\d+\s*[–-]\s*\d+\s*:?</b>|(?:below|under)\s+\d+', y['html'])
                if len(zeilen_x) != len(zeilen_y):
                    b.f(p + '.html', f'Auswertungsstufen {len(zeilen_x)} → {len(zeilen_y)} (Muster „<b>40 – 44:</b>“ und „below N“ bleiben)')
            for k in ('audio',):
                if k in x and x[k] != y[k]:
                    b.f(p + '.' + k, 'audio verändert')
        elif t == 'vocab':
            if len(x['items']) != len(y['items']):
                b.f(p + '.items', f'Zahl der Wörter {len(x["items"])} → {len(y["items"])}'); continue
            for j, (u, v) in enumerate(zip(x['items'], y['items'])):
                q = f'{p}.items[{j}]'
                if set(u) != set(v):
                    b.f(q, f'Felder verschieden {sorted(u)} ↔ {sorted(v)}'); continue
                for k in ('pt', 'ipa', 'audio'):
                    if k in u and u[k] != v[k]:
                        b.f(f'{q}.{k}', f'{u[k]!r} → {v[k]!r}')
                vergleiche_text(b, q + '.de', u['de'], v['de'], 'de')
        elif t == 'reading':
            vergleiche_text(b, p + '.hint', x['hint'], y['hint'], 'mix')
            if len(x['lines']) != len(y['lines']):
                b.f(p + '.lines', f'Zahl der Zeilen {len(x["lines"])} → {len(y["lines"])}'); continue
            for j, (u, v) in enumerate(zip(x['lines'], y['lines'])):
                for k in u:
                    if u.get(k) != v.get(k):
                        b.f(f'{p}.lines[{j}].{k}', f'{u.get(k)!r:.60} → {v.get(k)!r:.60}')
        elif t == 'story':
            for k in ('audio', 'text', 'listen'):
                if x.get(k) != y.get(k):
                    b.f(f'{p}.{k}', 'verändert (Portugiesisch/Technik)')
            vergleiche_text(b, p + '.gloss', x['gloss'], y['gloss'], 'mix')
            if len(x['questions']) != len(y['questions']):
                b.f(p + '.questions', f'Zahl der Fragen {len(x["questions"])} → {len(y["questions"])}'); continue
            for j, (u, v) in enumerate(zip(x['questions'], y['questions'])):
                pruefe_item(b, f'{p}.questions[{j}]', u, v, 'story')
        elif t == 'exercise':
            if bool(x.get('intro')) != bool(y.get('intro')):
                b.f(p + '.intro', 'intro fehlt oder kommt neu dazu')
            elif x.get('intro'):
                vergleiche_text(b, p + '.intro', x['intro'], y['intro'], 'mix')
            if len(x['items']) != len(y['items']):
                b.f(p + '.items', f'Zahl der Aufgaben {len(x["items"])} → {len(y["items"])}'); continue
            for j, (u, v) in enumerate(zip(x['items'], y['items'])):
                pruefe_item(b, f'{p}.items[{j}]', u, v, 'ex')
    return b


def stand():
    ids = staffel1_ids()
    da = {os.path.basename(p)[:-5] for p in glob.glob(os.path.join(EN_DIR, 'tag*.json'))} | (
        {'sagres'} if os.path.exists(os.path.join(EN_DIR, 'sagres.json')) else set())
    print(f'Englische Lektionen: {len([i for i in ids if i in da])} von {len(ids)} (Staffel 1 mit Bonus)')
    print('fehlt:', ' '.join(i for i in ids if i not in da) or '-')
    sonst = sorted(da - set(ids))
    if sonst:
        print('außerhalb Staffel 1:', ' '.join(sonst))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    zeig_warn = '--warnungen' in sys.argv
    if '--stand' in sys.argv:
        stand(); return 0
    ids = args or sorted((os.path.basename(p)[:-5] for p in glob.glob(os.path.join(EN_DIR, '*.json'))
                          if os.path.basename(p) not in ('index.json', 'leseworte.json', 'beispiele.json', 'kernvokabeln.json')),
                         key=lambda x: lektions_ids().index(x) if x in lektions_ids() else 999)
    if not ids:
        print('keine englischen Lektionen gefunden (lektionen/en/)'); return 1
    nf = nw = 0
    for lid in ids:
        b = pruefe_lektion(lid)
        nf += len(b.fehler); nw += len(b.warn)
        status = 'OK ' if not b.fehler else 'FEHLER'
        print(f'{lid:8s} {status}  {len(b.fehler)} Fehler, {len(b.warn)} Warnungen')
        for f in b.fehler[:60]:
            print('   FEHLER', f)
        if len(b.fehler) > 60:
            print(f'   … und {len(b.fehler) - 60} weitere')
        if zeig_warn:
            for w in b.warn[:60]:
                print('   warn  ', w)
    print(f'\nGesamt: {len(ids)} Dateien, {nf} Fehler, {nw} Warnungen')
    return 1 if nf else 0


if __name__ == '__main__':
    sys.exit(main())
