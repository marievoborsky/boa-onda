#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gemeinsame Hilfen für die Sprachwerkzeuge (pruefe-sprachen.py, lesepaket-en.py, leftover-scan.py).

Erkennung Deutsch / Portugiesisch / Englisch Wort für Wort, im Geist von zaehlskripte/zaehlen.py:
Die Wortlisten (Lexika) entstehen aus Feldern, die eindeutig eine Sprache haben (pt-Felder, de-Felder),
dazu eine Liste englischer Wörter aus /usr/share/dict/words mit einfacher Wortstammbildung.
Nur lesen, nichts im Projekt ändern.
"""
import collections, glob, json, os, re

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # …/01_APP(-englisch)
LEK = os.path.join(BASE, 'lektionen')

TAG = re.compile(r'<[^>]+>')
IPA = re.compile(r'\[[^\]]*\]')
TOK = re.compile(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*", re.U)
SPLIT = re.compile(r'\s[⏎]\s|\s[·–→=]\s|[:;.!?()«»„“”"]|\s—\s|\s/\s')


def plain(s):
    s = re.sub(r'<br\s*/?>', ' ⏎ ', s or '')
    s = TAG.sub('', s)
    s = s.replace('&nbsp;', ' ').replace('&amp;', '&')
    return re.sub(r'\s+', ' ', s).strip()


def toks(s):
    s = IPA.sub(' ', s)
    out = []
    for t in TOK.findall(s):
        if len(t) == 1 and t.lower() not in 'aeoàáéóôi':
            continue
        out.append(t)
    return out


def lade(pfad):
    with open(pfad, encoding='utf-8') as f:
        return json.load(f)


def lektions_ids():
    """Alle deutschen Lektionen in App-Reihenfolge: tag01 … tag28, sagres, tag29 …"""
    ids = sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(LEK, 'tag*.json')))
    ids.insert(28, 'sagres')
    return ids


def staffel1_ids():
    return lektions_ids()[:29]


# ---------------------------------------------------------------- Felder, die sicher eine Sprache haben
def sichere_felder(d):
    """Liefert (pt_texte, de_texte) aus einer deutschen Lektion."""
    pt, de = [], []
    de.append(d.get('subtitle', ''))
    for s in d['sections']:
        t = s['type']
        if t == 'vocab':
            for it in s['items']:
                pt.append(it['pt']); de.append(it['de'])
        elif t == 'reading':
            for l in s['lines']:
                pt.append(l['pt'])
        elif t == 'story':
            pt.append(s['text'])
        elif t == 'exercise':
            if s.get('intro'):
                de.append(s['intro'])
            for it in s['items']:
                if 'satz' in it:
                    pt.append(it['satz'])
    return pt, de


# ---------------------------------------------------------------- Englisch
_ENG = None
EXTRA_ENG = set('''app apps audio phone phones email online website podcast ok okay wi-fi wifi smartphone
 hi hello bye yes no hey wow oops boom hmm ah oh mhm shh ugh yeah nope yep café cafe pasta pizza taxi hotel hostel menu
 ana joão marie vasco inês tomás tiago martim carolina lisbon porto sagres lagos coimbra algarve portugal portuguese
 german germany hamburg berlin english spanish french italian brazilian european europe dialogue dialogues
 simple infinitive imperative subjunctive pronoun pronouns masculine feminine vowel vowels consonant consonants nasal
 stressed unstressed syllable syllables tap tapped tapping quiz quizzes streak streaks tricky wobblers
 tu você senhor senhora vocês vós obrigado obrigada boa onda dica dicas caderno textos jogos mais hoje'''.split())
SUFFIXE = ['', 's', 'es', 'ed', 'd', 'ing', 'ly', 'er', 'est', 'ier', 'iest', 'ness', 'ful', 'less', 'ish', 'y', 'en',
           "'s", '’s', "n't", 'n’t', "'re", '’re', "'ll", '’ll', "'ve", '’ve', "'d", '’d', "'m", '’m']


def english_lexikon():
    global _ENG
    if _ENG is None:
        w = set()
        pfad = '/usr/share/dict/words'
        if os.path.exists(pfad):
            with open(pfad, encoding='utf-8', errors='ignore') as f:
                for z in f:
                    z = z.strip().lower()
                    if z.isalpha() and len(z) > 1:
                        w.add(z)
        w.update(EXTRA_ENG)
        _ENG = w
    return _ENG


def ist_englisch(token):
    """Wort ist (mit einfacher Stammbildung) ein englisches Wort."""
    E = english_lexikon()
    t = token.lower().replace('’', "'")
    if t in E:
        return True
    for suf in ("'s", "n't", "'re", "'ll", "'ve", "'d", "'m"):
        if t.endswith(suf) and (t[:-len(suf)] in E or suf == "n't"):
            return True
    cands = set()
    for suf, ers in (('s', ''), ('es', ''), ('ies', 'y'), ('ed', ''), ('ed', 'e'), ('d', ''), ('ing', ''), ('ing', 'e'),
                     ('ly', ''), ('ily', 'y'), ('er', ''), ('er', 'e'), ('est', ''), ('est', 'e'), ('ier', 'y'), ('iest', 'y'),
                     ('ness', ''), ('ful', ''), ('less', ''), ('ish', ''), ('en', ''), ('y', ''), ('ier', 'y'), ('ied', 'y')):
        if t.endswith(suf) and len(t) - len(suf) >= 2:
            b = t[:-len(suf)] + ers
            cands.add(b)
            if len(b) > 2 and b[-1] == b[-2]:      # running → run, stopped → stop
                cands.add(b[:-1])
    if '-' in t:
        return all(ist_englisch(p) for p in t.split('-') if p)
    return any(c in E for c in cands)


# ---------------------------------------------------------------- Deutsch / Portugiesisch aus dem Korpus
_LEX = None


def korpus_lexika():
    """(PT, DE) als Zähler kleingeschriebener Wörter, gebaut aus allen deutschen Lektionen,
    Beispielsätzen, Lesewörterbuch und Kernvokabeln (deutsche Originale, nie aus lektionen/en)."""
    global _LEX
    if _LEX is not None:
        return _LEX
    PT, DE = collections.Counter(), collections.Counter()

    def add(c, s):
        for t in toks(plain(s)):
            c[t.lower()] += 1
    for lid in lektions_ids():
        pfad = os.path.join(LEK, lid + '.json')
        if not os.path.exists(pfad):
            continue
        d = lade(pfad)
        pts, des = sichere_felder(d)
        for s in pts:
            add(PT, s)
        for s in des:
            add(DE, s)
    for name, kp, kd in (('beispiele.json', 'pt', 'de'),):
        pfad = os.path.join(LEK, name)
        if os.path.exists(pfad):
            for v in lade(pfad).values():
                if isinstance(v, dict):
                    add(PT, v.get(kp, '')); add(DE, v.get(kd, ''))
    pfad = os.path.join(LEK, 'leseworte.json')
    if os.path.exists(pfad):
        for v in lade(pfad):
            add(PT, v['pt']); add(DE, v['de'])
    src = os.path.join(BASE, 'data.js')
    if os.path.exists(src):
        txt = open(src, encoding='utf-8').read()
        for v in json.loads(txt[txt.index('['):txt.rindex(']') + 1]):
            add(PT, v['pt']); add(DE, v['de'])
    _LEX = (PT, DE)
    return _LEX


# Häufige deutsche Wörter, die auch in englischen Wörterlisten vorkommen können: sie gelten trotzdem als deutsch,
# wenn sie in einem englischen Text mit mehreren deutschen Wörtern zusammen stehen.
DE_FUNKTION = set('''der die das den dem des ein eine einen einem einer eines und oder aber nicht kein keine keinen mit für von zu zum zur
 bei nach aus auf über unter vor durch um wie wenn dann dass weil auch noch nur schon sehr mehr alle alles jede jeder jedes
 ich du er sie es wir ihr mein dein sein unser euer ist sind bin bist war waren wird werden hat haben hast habe kann kannst können
 muss musst müssen soll sollst will willst wollen darf dürfen heißt heißen gibt gehört gehen geht sagt sagen macht machen
 hier da dort jetzt heute morgen gestern immer nie oft manchmal ganz etwas nichts viel wenig mal doch ja nein bitte danke
 deutsch deutsche deutschen englisch englische richtig falsch wort wörter satz sätze beispiel beispiele frage fragen antwort
 lösung aufgabe übung übungen lektion woche tag tage'''.split())
# Wörter, die zugleich englisch sind (oder portugiesisch) und deshalb nie allein als „deutsch“ zählen
MEHRDEUTIG = set('''in an so man war bin hat will also die all me one hell rat art gift kind rock bad was sie es um ist
 den dem des er wir ihr sein dann viel will mal ja no nein da dort'''.split())


def deutsch_woerter(text, whitelist=()):
    """Gibt die Wörter eines (englisch gemeinten) Textes zurück, die nach Deutsch aussehen.
    Regeln: Umlaut/ß; Wort aus der deutschen Liste, das nicht englisch ist; oder ein mehrdeutiges Funktionswort,
    wenn im selben Satzteil mindestens ein weiteres deutsches Wort steht."""
    PT, DE = korpus_lexika()
    wl = {w.lower() for w in whitelist}
    treffer = []
    for seg in SPLIT.split(plain(text)):
        tk = toks(seg)
        if not tk:
            continue
        lab = []
        for t in tk:
            w = t.lower()
            if w in wl:
                lab.append('-'); continue
            if re.search(r'[äöüß]', w):
                lab.append('D'); continue
            if re.search(r'[ãõçêôâàáéíóú]', w):          # portugiesische Buchstaben: nie deutsch
                lab.append('P'); continue
            if re.search(r'-(se|me|te|lhe|lhes|nos|vos|o|a|os|as|lo|la|los|las|no|na)$', w):   # Verb mit Fürwort: atrasar-se, dá-lhe
                lab.append('P'); continue
            if PT[w] and not DE[w] and not ist_englisch(w):
                lab.append('P'); continue
            if ist_englisch(w):
                lab.append('M' if (w in MEHRDEUTIG or w in DE_FUNKTION) and DE[w] > 0 else 'E'); continue
            if DE[w] and DE[w] >= PT[w]:
                lab.append('D'); continue
            if w in DE_FUNKTION:
                lab.append('D'); continue
            lab.append('?')
        harte = [t for t, l in zip(tk, lab) if l == 'D']
        weich = [t for t, l in zip(tk, lab) if l == 'M']
        treffer.extend(harte)
        if len(harte) >= 1 or len([w for w in weich if w.lower() in DE_FUNKTION]) >= 2:
            treffer.extend(w for w in weich if w.lower() in DE_FUNKTION)
    return treffer


def nicht_pt_woerter(text):
    """Wörter eines Feldes, die nicht eindeutig Portugiesisch sind (also Deutsch, Englisch oder unbekannt).
    Ein Feld ohne solche Wörter ist reines Portugiesisch und bleibt in der englischen Fassung unverändert."""
    PT, DE = korpus_lexika()
    out = []
    for t in toks(plain(text)):
        w = t.lower()
        if PT[w] and PT[w] >= DE[w]:
            continue
        out.append(t)
    return out


def klartext(h):
    return plain(h)


if __name__ == '__main__':
    PT, DE = korpus_lexika()
    print('PT:', sum(PT.values()), 'Wörter,', len(PT), 'verschiedene | DE:', sum(DE.values()), 'Wörter,', len(DE), 'verschiedene')
    for probe in ['Hello, I am Marie. This is a simple test.', 'Hallo, ich bin Marie. Das ist ein einfacher Test.',
                  'Say it out loud: obrigado, and you are done. Aber nicht heute.']:
        print(probe, '→', deutsch_woerter(probe))
