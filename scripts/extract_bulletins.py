"""Downloads AEN articles that look like DER/PR road bulletins and extracts one row per road entry.

An entry is a paragraph such as
  "PR-477 (km 6) – Entre Cruzeiro do Oeste e Nova Olímpia: interdição total nos dois sentidos devido à ..."
Usage: python scripts/extract_bulletins.py data/raw/aen_infra_links.csv data/raw/articles data/interim/entries.csv
"""
import csv, html, os, re, sys, time, unicodedata, urllib.request

UA = {'User-Agent': 'Mozilla/5.0'}
TITLE = re.compile(r'(?i)interdi|bloque|bloqueio|chuva|liberad|eros|alag|barreira|aterro|transbord|situa[cç][aã]o das rodovias|rodovias estaduais')
ENTRY = re.compile(r'^\s*((?:PR|BR|PRC)[-–\s]?\d{2,3}(?:\s*/\s*(?:PR|BR)[-–\s]?\d{2,3})?)\s*(\([^)]*\))?\s*[–—-]\s*(.{3,160}?)\s*:\s*(.+)$', re.S)


def fold(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s.lower()) if unicodedata.category(c) != 'Mn')


def get(url):
    for k in range(5):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode('utf-8', 'replace')
        except Exception as e:
            err = e; time.sleep(3 * (k + 1))
    raise err


def status(t):
    f = fold(t)
    if re.search(r'liberad|reabert|normalizad|trafego (?:foi )?restabelecid', f) and not re.search(r'interdicao total|bloqueio total|totalmente (?:interditad|bloquead)', f[:120]):
        return 'released'
    if re.search(r'parcial|meia pista|pare e siga|siga e pare|faixa (?:unica|interditada)|uma das pistas|pista simples', f[:200]):
        return 'partial'
    if re.search(r'total|totalmente|dois sentidos|ambos os sentidos|bloquead|interditad|interdicao|fechad', f[:200]):
        return 'total'
    return 'other'


CAUSES = [('flooding', r'alag|agua sobre|acumulo de agua|transbord|cheia|enchente|lamina d|nivel d[oa]s? (?:rio|agua)'),
          ('erosion', r'eros|cratera|buraco|afundament|solapament'),
          ('embankment', r'aterro|rompiment|desmoron|cedeu|ruptura'),
          ('landslide', r'desliz|queda de barreira|barranc|encosta|queda de (?:terra|pedra|rocha)'),
          ('bridge_culvert', r'ponte|bueiro|galeria|cabeceira|tubula|travessia'),
          ('tree_debris', r'queda de arvore|arvores? caid|galhos'),
          ('works', r'\bobra|pavimenta|recape|detona|manutencao|duplica|implanta|restaura|servicos? de|conserva')]


def causes(t):
    f = fold(t)
    return [name for name, rx in CAUSES if re.search(rx, f)]


def parse(doc):
    m = re.search(r'Publica[çc][ãa]o\s*</[^>]+>\s*(?:<[^>]+>\s*)*(\d{2}/\d{2}/\d{4})', doc) or re.search(r'(\d{2}/\d{2}/\d{4})\s*-\s*\d{2}:\d{2}', doc)
    date = m.group(1) if m else ''
    title = re.search(r'<title>(.*?)</title>', doc, re.S)
    title = html.unescape(re.sub(r'\s*\|.*$', '', title.group(1)).strip()) if title else ''
    body = doc[doc.find('bloco-central'):] if 'bloco-central' in doc else doc
    out = []
    for p in re.findall(r'<p[^>]*>(.*?)</p>', body, re.S):
        t = html.unescape(re.sub(r'<[^>]+>', '', p)).replace('\xa0', ' ').strip()
        m = ENTRY.match(t)
        if not m:
            continue
        road, km, place, text = m.groups()
        road = re.sub(r'[-–\s]+', '-', road.upper().replace(' ', ''))
        out.append({'date': date, 'title': title, 'road': road, 'km': (km or '').strip('() '), 'place': place.strip(),
                    'status': status(text), 'causes': '|'.join(causes(text)), 'text': text[:600]})
    return out


def main(links_csv, cache, out_csv):
    os.makedirs(cache, exist_ok=True); os.makedirs(os.path.dirname(out_csv), exist_ok=True)
    links = [r for r in csv.DictReader(open(links_csv)) if TITLE.search(r['title'] + ' ' + r['url'])]
    print('candidate articles', len(links), flush=True)
    rows, n_with = [], 0
    for i, r in enumerate(links):
        fn = os.path.join(cache, r['url'].rsplit('/', 1)[-1][:180] + '.html')
        if not os.path.exists(fn):
            open(fn, 'w').write(get(r['url'])); time.sleep(0.4)
        found = parse(open(fn, errors='replace').read())
        for e in found:
            e['url'] = r['url']
        rows += found; n_with += bool(found)
        if i % 50 == 0:
            print(i, len(rows), flush=True)
    keys = ['date', 'road', 'km', 'place', 'status', 'causes', 'title', 'url', 'text']
    with open(out_csv, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    print('articles with entries', n_with, 'entries', len(rows))


if __name__ == '__main__':
    main(*sys.argv[1:4])
