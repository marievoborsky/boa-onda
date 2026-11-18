#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Wendet Prüf-Befunde auf die englischen Einheiten an (tools/uebersetzung-en/<lektion>.json) und baut die Lektionen neu.

Befund-Datei: JSON-Liste mit Objekten
  { "lektion": "tag12", "pfad": "sections.2.html", "vorher": "<Textstück, genau so im Feld>", "nachher": "<Ersatz>",
    "art": "natuerlich|treue|portugiesisch|sachlich|konsistenz|versprechen", "schwere": 1-3, "grund": "…" }
`vorher` ist ein Stück des Feldtextes (muss genau einmal vorkommen). Nicht anwendbare Befunde (Pfad fehlt, Stück nicht gefunden
oder mehrdeutig, schon von einem anderen Befund geändert) werden aufgelistet und bleiben für Handarbeit.

  python3 tools/en-anwenden.py BEFUNDE.json [BEFUNDE2.json …]       wendet an, baut neu, prüft
  python3 tools/en-anwenden.py --trocken BEFUNDE.json                nur zeigen, was passieren würde
"""
import json, os, subprocess, sys
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UE = os.path.join(BASE, 'tools', 'uebersetzung-en')


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    trocken = '--trocken' in sys.argv
    angewendet, offen, lektionen = [], [], set()
    cache = {}
    for datei in args:
        for b in json.load(open(datei, encoding='utf-8')):
            lid, pfad, vor, nach = b.get('lektion'), b.get('pfad'), b.get('vorher'), b.get('nachher')
            p = os.path.join(UE, f'{lid}.json')
            if not (lid and pfad and isinstance(vor, str) and isinstance(nach, str)) or not os.path.exists(p):
                offen.append((b, 'Angaben unvollständig oder Lektion unbekannt')); continue
            d = cache.setdefault(lid, json.load(open(p, encoding='utf-8')))
            if pfad not in d:
                offen.append((b, 'Pfad nicht in den Einheiten (Feld ist unverändert aus dem Deutschen)')); continue
            n = d[pfad].count(vor)
            if n != 1:
                offen.append((b, 'Textstück nicht gefunden (schon geändert?)' if n == 0 else f'Textstück {n}× vorhanden, mehrdeutig')); continue
            d[pfad] = d[pfad].replace(vor, nach)
            angewendet.append(b); lektionen.add(lid)
    print(f'angewendet: {len(angewendet)} · offen: {len(offen)}')
    for b, grund in offen:
        print(f'  OFFEN {b.get("lektion")} {b.get("pfad")}: {grund}\n     vorher: {str(b.get("vorher"))[:100]!r}\n     nachher: {str(b.get("nachher"))[:100]!r}')
    if trocken:
        return 0
    for lid in sorted(lektionen):
        with open(os.path.join(UE, f'{lid}.json'), 'w', encoding='utf-8') as f:
            json.dump(cache[lid], f, ensure_ascii=False, indent=1)
        subprocess.run(['python3', '-I', os.path.join(BASE, 'tools', 'en-bauen.py'), 'mischen', lid, os.path.join(UE, f'{lid}.json')], check=True, stdout=subprocess.DEVNULL)
    if lektionen:
        r = subprocess.run(['python3', '-I', os.path.join(BASE, 'tools', 'pruefe-sprachen.py')] + sorted(lektionen), capture_output=True, text=True)
        print(r.stdout[-1500:])
    log = os.path.join(BASE, 'tools', 'pruefung-en', 'angewendet.json')
    os.makedirs(os.path.dirname(log), exist_ok=True)
    alt = json.load(open(log, encoding='utf-8')) if os.path.exists(log) else []
    with open(log, 'w', encoding='utf-8') as f:
        json.dump(alt + angewendet, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
