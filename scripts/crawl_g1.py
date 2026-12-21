"""Lists g1 Paraná (RPC) news links from the section feed between two dates, keeping titles about roads and rain.
Usage: python scripts/crawl_g1.py 2026-12-01 2026-12-21 data/raw/g1_links.csv
"""
import csv, html, re, sys, time, urllib.request

start, end, out = sys.argv[1:4]
UA = {'User-Agent': 'Mozilla/5.0'}
LINK = re.compile(r'<a[^>]+href="(https://g1\.globo\.com/pr/[a-z-]+/noticia/(\d{4})/(\d{2})/(\d{2})/[^"]+\.ghtml)"[^>]*>(.*?)</a>', re.S)
TOPIC = re.compile(r'(?i)rodovi|estrada|\b(?:BR|PR|PRC)[-–\s]?\d{2,3}|interdi|bloque|ponte|cratera|eros|desliz|barreira|alag|enchente|cheia|transbord|chuva|temporal|tempestade')


def get(url):
    for k in range(5):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read().decode('utf-8', 'replace')
        except Exception as e:
            err = e; time.sleep(3 * (k + 1))
    raise err


rows, seen = [], set()
for page in range(1, 80):
    url = 'https://g1.globo.com/pr/parana/' if page == 1 else f'https://g1.globo.com/pr/parana/index/feed/pagina-{page}.ghtml'
    doc = get(url)
    dates = []
    for href, y, m, d, text in LINK.findall(doc):
        day = f'{y}-{m}-{d}'; dates.append(day)
        title = html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', text))).strip()
        if href in seen or not (start <= day < end) or not title:
            continue
        seen.add(href)
        if TOPIC.search(title):
            rows.append({'date': day, 'url': href, 'title': title})
    print(page, min(dates) if dates else '-', len(rows), flush=True)
    if dates and max(dates) < start:
        break
    time.sleep(0.5)
with open(out, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['date', 'url', 'title']); w.writeheader(); w.writerows(sorted(rows, key=lambda r: r['date']))
print('links', len(rows))
