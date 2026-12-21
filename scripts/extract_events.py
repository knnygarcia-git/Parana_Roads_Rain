"""Sentence-level extraction of road closures from cached AEN articles, then grouping into events.

The bulletins do not share one layout (lists "PR-477 (km 6) – place: ...", "PR-836 em União da Vitória – ...",
or plain prose), so every sentence that names a road and a closure word becomes a mention.
Mentions of the same road less than GAP days apart are one event.
Usage: python scripts/extract_events.py data/raw/articles data/interim/mentions.csv data/processed/events.csv
"""
import csv, html, os, re, sys, unicodedata
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from extract_bulletins import CAUSES, status, fold  # same vocab as the list parser

GAP = 30
ROAD = re.compile(r'\b(PRC|PR|BR)[-–\s]?(\d{2,3})\b')
CLOSE = re.compile(r'interdi|bloque|fechad|meia pista|pare[- e]+siga|pista (?:unica|simples)|desvio')
RAIN = re.compile(r'chuva|cheia|alag|transbord|enchente|temporal|tempestade|enxurr|nivel do rio|eros|desliz|queda de barreira|escorregament|aterro|cratera|bueiro')
PLANNED = re.compile(r'detona|obra|duplica|viga|passarela|viaduto|trincheira|pavimenta|reforma|manutencao|sinaliza|rede eletrica|transporte de|carga perigosa|acidente|caminhao|evento|prova|desfile')
# articles announcing scheduled closures (future tense, works, postponements) are not rain closures,
# even when they mention past rain damage ("será bloqueada para obras que corrigem problemas das chuvas")
PLANNED_TITLE = re.compile(r'\bser[aá] (?:bloquead|interditad)|\bter[aá] (?:bloqueio|interdi|desvio)|\bobras?\b|adiad|acontece nest|prorroga|program')
KM = re.compile(r'\bkm\s*(\d{1,3})(?:\s*\+\s*\d+)?', re.I)


def article(doc):
    m = re.search(r'Publica[çc][ãa]o\s*</[^>]+>\s*(?:<[^>]+>\s*)*(\d{2}/\d{2}/\d{4})', doc) or re.search(r'(\d{2}/\d{2}/\d{4})\s*-\s*\d{2}:\d{2}', doc)
    date = datetime.strptime(m.group(1), '%d/%m/%Y').date() if m else None
    t = re.search(r'<title>(.*?)</title>', doc, re.S)
    title = html.unescape(re.sub(r'\s*\|.*$', '', t.group(1)).strip()) if t else ''
    body = doc[doc.find('bloco-central'):] if 'bloco-central' in doc else doc
    end = body.find('Governo do Estado do Paraná')
    body = body[:end] if end > 0 else body
    paras = []
    for p in re.findall(r'<p[^>]*>(.*?)</p>', body, re.S):
        s = html.unescape(re.sub(r'<[^>]+>', ' ', p)).replace('\xa0', ' ')
        s = re.sub(r'\s+', ' ', s).strip()
        if len(s) > 25 and not s.lower().startswith('foto'):
            paras.append(s)
    return date, title, paras


def mentions(date, title, paras):
    ft = fold(title)
    if PLANNED_TITLE.search(ft):
        return []
    rain_article = bool(RAIN.search(ft))
    out = []
    for p in paras:
        for sent in re.split(r'(?<=[.;])\s+(?=[A-ZÁÉÍÓÚ\-])', p):
            fs = fold(sent)
            roads = {f'{a}-{b}' for a, b in ROAD.findall(sent.upper())}
            if not roads or not CLOSE.search(fs):
                continue
            st = status(sent)
            causes = [n for n, rx in CAUSES if re.search(rx, fs) and n != 'works']
            rain = bool(RAIN.search(fs)) or (rain_article and not PLANNED.search(fs))
            planned = bool(PLANNED.search(fs)) and not RAIN.search(fs)
            km = KM.search(sent)
            for r in sorted(roads):
                out.append({'date': date.isoformat(), 'road': r, 'km': km.group(1) if km else '', 'status': st,
                            'rain': int(rain and not planned), 'planned': int(planned), 'causes': '|'.join(causes),
                            'title': title, 'sentence': sent[:400]})
    return out


def main(cache, mentions_csv, events_csv):
    rows = []
    for fn in sorted(os.listdir(cache)):
        date, title, paras = article(open(os.path.join(cache, fn), errors='replace').read())
        if date:
            for m in mentions(date, title, paras):
                m['file'] = fn; rows.append(m)
    os.makedirs(os.path.dirname(mentions_csv), exist_ok=True); os.makedirs(os.path.dirname(events_csv), exist_ok=True)
    with open(mentions_csv, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    # events: rain-related closures (total or partial) of one road, merged when < GAP days apart
    closing = [r for r in rows if r['rain'] and r['status'] in ('total', 'partial')]
    closing.sort(key=lambda r: (r['road'], r['date']))
    events, cur = [], None
    for r in closing:
        d = datetime.fromisoformat(r['date']).date()
        if cur and cur['road'] == r['road'] and d - cur['_last'] <= timedelta(days=GAP):
            cur['_last'] = d; cur['end'] = r['date']; cur['n_mentions'] += 1
            cur['total'] |= r['status'] == 'total'; cur['causes'] |= set(filter(None, r['causes'].split('|')))
            cur['kms'] |= {r['km']} - {''}
        else:
            cur = {'road': r['road'], 'start': r['date'], 'end': r['date'], '_last': d, 'n_mentions': 1,
                   'total': r['status'] == 'total', 'causes': set(filter(None, r['causes'].split('|'))),
                   'kms': {r['km']} - {''}, 'first_title': r['title']}
            events.append(cur)
    with open(events_csv, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['road', 'start', 'end', 'n_mentions', 'total', 'causes', 'kms', 'first_title'])
        for e in events:
            w.writerow([e['road'], e['start'], e['end'], e['n_mentions'], int(e['total']), '|'.join(sorted(e['causes'])),
                        '|'.join(sorted(e['kms'], key=int)), e['first_title']])
    print('mentions', len(rows), 'rain closing mentions', len(closing), 'events', len(events))


if __name__ == '__main__':
    main(*sys.argv[1:4])
