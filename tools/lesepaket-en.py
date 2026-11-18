#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Baut ein Lesepaket aus den englischen Lektionen: Englisch neben Deutsch, mit Spalte für Kommentare.

Zwei Dateien in 00_DOKU/lesepaket-en/ (zum Öffnen im Browser, auch zum Drucken):
  <name>-nebeneinander.html   Englisch | Deutsch | Kommentar   (für Marie)
  <name>-nur-englisch.html    Englisch | Kommentar             (für Testleserinnen, die kein Deutsch lesen)
Die Kommentarfelder kann man tippen; der Knopf „Kommentare speichern“ erzeugt eine Textdatei zum Zurückschicken.

Aufruf (von überall):
  python3 tools/lesepaket-en.py                      Woche 1 (tag01–tag07)
  python3 tools/lesepaket-en.py tag08 tag09 --name woche2
"""
import html as H, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sprachen_lib import BASE, LEK, lade

OUT = os.path.normpath(os.path.join(BASE, '..', '00_DOKU', 'lesepaket-en'))
EN_DIR = os.path.join(LEK, 'en')

FRAGEN = [
    'Does the English sound natural, like something a friendly teacher would say? Please mark anything stiff, odd or too “translated”.',
    'Are the pronunciation hints clear for your accent (US, UK, Irish, other)? Examples: “bayn” for the nasal sound in <i>bem</i>, “ny” as in canyon for <i>nh</i>, “aw” as in saw for the open <i>o</i>.',
    'Is it clear what “tu”, “você” and “o senhor / a senhora” are, and when to use which?',
    'Is “simple past” a good name for the tense (Day 26 onward), or would “preterite” or something else be clearer?',
    'Is the tone right? Warm and a bit cheeky, short sentences. Too cheeky? Too plain?',
    'Is anything missing for an English speaker (for example the word for your own country or nationality)?',
    'Would you carry on with Day 8? What would make you stop?',
]


def esc(s):
    return H.escape(s or '', quote=False)


def zeile(rid, label, en, de, nur_en, mono=False):
    k = f'<td class="kom"><textarea data-id="{rid}" rows="2" aria-label="Comment on {esc(rid)}"></textarea></td>'
    c = ' class="mono"' if mono else ''
    de_td = '' if nur_en else f'<td{c} lang="de">{de}</td>'
    return f'<tr><th scope="row">{esc(label)}</th><td{c} lang="en">{en}</td>{de_td}{k}</tr>'


def lektion(lid, nur_en):
    de, en = lade(os.path.join(LEK, lid + '.json')), lade(os.path.join(EN_DIR, lid + '.json'))
    out = [f'<section id="{lid}"><h2>{esc(en["title"])} <small>{esc(lid)}</small></h2>']
    cols = '<th></th><th>English</th>' + ('' if nur_en else '<th>Deutsch</th>') + '<th>Your comments</th>'
    out.append(f'<table><thead><tr>{cols}</tr></thead><tbody>')
    out.append(zeile(f'{lid}-subtitle', 'subtitle', esc(en['subtitle']), esc(de['subtitle']), nur_en))
    for i, (sd, se) in enumerate(zip(de['sections'], en['sections'])):
        t = sd['type']
        out.append(f'<tr class="kopf"><td colspan="{4 - nur_en}">{i + 1}. {esc(se["title"])}'
                   + ('' if nur_en else f' <span class="de">/ {esc(sd["title"])}</span>') + f' <em>({t})</em></td></tr>')
        if t in ('note', 'speak'):
            out.append(zeile(f'{lid}-s{i}', 'text', se['html'], sd['html'], nur_en))
        elif t == 'vocab':
            for j, (a, b) in enumerate(zip(sd['items'], se['items'])):
                out.append(zeile(f'{lid}-s{i}-w{j}', a['pt'], f'{esc(b["de"])} <span class="ipa">{esc(a["ipa"])}</span>', esc(a['de']), nur_en))
        elif t == 'reading':
            out.append(zeile(f'{lid}-s{i}-hint', 'hint', esc(se['hint']), esc(sd['hint']), nur_en))
            out.append(f'<tr><th>dialogue</th><td colspan="{3 - nur_en}" class="pt" lang="pt">'
                       + '<br>'.join(f'<b>{esc(l["who"])}:</b> {esc(l["pt"])}' for l in sd['lines']) + '</td></tr>')
        elif t == 'story':
            out.append(f'<tr><th>story (Portuguese)</th><td colspan="{3 - nur_en}" class="pt" lang="pt">{esc(sd["text"])}</td></tr>')
            out.append(zeile(f'{lid}-s{i}-gloss', 'note', esc(se['gloss']), esc(sd['gloss']), nur_en))
            for j, (a, b) in enumerate(zip(sd['questions'], se['questions'])):
                out.append(zeile(f'{lid}-s{i}-q{j}', 'question', f'<span lang="pt">{esc(b["q"])}</span><br>→ {esc(b["a"])}',
                                 f'<span lang="pt">{esc(a["q"])}</span><br>→ {esc(a["a"])}', nur_en))
        elif t == 'exercise':
            if sd.get('intro'):
                out.append(zeile(f'{lid}-s{i}-intro', 'intro', esc(se['intro']), esc(sd['intro']), nur_en))
            for j, (a, b) in enumerate(zip(sd['items'], se['items'])):
                def fmt(it):
                    s = esc(it['q'])
                    if it.get('opts'):
                        s += '<br><span class="opts">' + ' | '.join(esc(o) for o in it['opts']) + '</span>'
                    if it.get('satz'):
                        s += f'<br><span class="opts" lang="pt">{esc(it["satz"])}</span>'
                    return s + f'<br>→ <b>{esc(it["a"])}</b>'
                out.append(zeile(f'{lid}-s{i}-i{j}', f'{i + 1}.{j + 1}', fmt(b), fmt(a), nur_en))
    out.append('</tbody></table></section>')
    return '\n'.join(out)


CSS = '''
body{font:15px/1.5 -apple-system,Helvetica,Arial,sans-serif;max-width:1180px;margin:2rem auto;padding:0 1rem;color:#33294a;background:#f4eee2}
h1{font-size:1.6rem}h2{margin-top:2.5rem;border-bottom:2px solid #e0893a;padding-bottom:.2rem}h2 small{font-weight:400;color:#8a7f9f;font-size:.8rem}
table{border-collapse:collapse;width:100%;background:#fffdf6;margin:.5rem 0 1rem}
th,td{border:1px solid #ddd4c4;padding:.4rem .6rem;vertical-align:top;text-align:left}
thead th{background:#e6dff5}tbody th{width:7rem;font-weight:400;color:#5c5372;font-size:.8rem}
tr.kopf td{background:#cdeae4;font-weight:600}tr.kopf em{font-weight:400;color:#5c5372;font-size:.8rem}
.de{font-weight:400;color:#5c5372}.ipa{color:#8a7f9f;font-size:.85rem}.opts{color:#5c5372;font-size:.9rem}
td.pt{font-style:italic;background:#faf6ea}td.kom{width:22%}td.kom textarea{width:100%;border:1px solid #ddd4c4;border-radius:6px;font:inherit;padding:.3rem;box-sizing:border-box}
.fragen li{margin:.4rem 0}.box{background:#fffdf6;border:1.5px dashed #3fbfae;border-radius:10px;padding:.8rem 1.2rem}
button{background:#e0893a;color:#33294a;border:0;border-radius:999px;padding:.6rem 1.2rem;font:600 15px inherit;cursor:pointer}
@media print{button,td.kom textarea{display:none}td.kom{height:3rem}body{background:#fff}}
'''

JS = '''
function speichern(){
  var out=[];document.querySelectorAll('textarea[data-id]').forEach(function(t){if(t.value.trim())out.push('['+t.dataset.id+'] '+t.value.trim());});
  var gen=document.getElementById('allgemein');if(gen&&gen.value.trim())out.unshift('[general] '+gen.value.trim());
  var b=new Blob([out.join('\\n\\n')||'(no comments)'],{type:'text/plain'});var a=document.createElement('a');
  a.href=URL.createObjectURL(b);a.download='boa-onda-comments.txt';a.click();
}
'''


def bauen(ids, name, nur_en):
    titel = 'Boa Onda, English draft: reading pack' + (' (English only)' if nur_en else ' (English next to German)')
    teile = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(titel)}</title><style>{CSS}</style></head><body>']
    teile.append(f'<h1>{esc(titel)}</h1>')
    teile.append('<div class="box"><p><b>Thank you for reading.</b> Boa Onda is a course for <i>European</i> Portuguese (the Portuguese spoken in Portugal). '
                 'It follows Marie, a German student, who moves to Lisbon. This is a <b>draft</b> of the English version. The Portuguese is final; the English is what we want you to judge. '
                 'You do not need to know Portuguese. Italic lines are Portuguese.</p>'
                 '<p>Please type comments next to anything that sounds odd, is unclear, or feels wrong. At the end, press <b>Save comments</b> and send the text file back. '
                 'No need to comment on every line.</p>')
    teile.append('<p><b>Questions we would like you to think about:</b></p><ol class="fragen">' + ''.join(f'<li>{f}</li>' for f in FRAGEN) + '</ol></div>')
    for lid in ids:
        teile.append(lektion(lid, nur_en))
    teile.append('<h2>Your overall impression</h2><p><textarea id="allgemein" rows="6" style="width:100%;font:inherit" placeholder="Anything else?"></textarea></p>')
    teile.append('<p><button type="button" onclick="speichern()">Save comments</button></p>')
    teile.append(f'<script>{JS}</script></body></html>')
    os.makedirs(OUT, exist_ok=True)
    datei = os.path.join(OUT, f'{name}-{"nur-englisch" if nur_en else "nebeneinander"}.html')
    with open(datei, 'w', encoding='utf-8') as f:
        f.write('\n'.join(teile))
    return datei


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    name = 'woche1'
    if '--name' in sys.argv:
        name = sys.argv[sys.argv.index('--name') + 1]
        args = [a for a in args if a != name]
    ids = args or [f'tag{n:02d}' for n in range(1, 8)]
    for nur in (False, True):
        print(bauen(ids, name, nur))


if __name__ == '__main__':
    main()
