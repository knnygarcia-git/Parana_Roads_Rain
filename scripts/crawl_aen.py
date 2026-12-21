"""Lists every news link in an AEN (Agência Estadual de Notícias do Paraná) editorial section, page by page.
Usage: python scripts/crawl_aen.py <editoria> <out.csv>"""
import csv, re, sys, time, urllib.request

BASE = 'https://www.parana.pr.gov.br'
UA = {'User-Agent': 'Mozilla/5.0'}

def get(url):
    for k in range(6):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read().decode('utf-8', 'replace')
        except Exception as e:
            time.sleep(3 * (k + 1)); err = e
    raise err

def links(html):
    out = []
    for href, text in re.findall(r'<a[^>]+href="(/aen/Noticia/[^"]+)"[^>]*>(.*?)</a>', html, re.S):
        t = re.sub(r'<[^>]+>', ' ', text); t = re.sub(r'\s+', ' ', t).strip()
        out.append((href, t))
    return out

editoria, out = sys.argv[1], sys.argv[2]
import os
seen, rows, page = set(), [], 0
if os.path.exists(out):  # resume
    rows = list(csv.DictReader(open(out))); seen = {r['url'][len(BASE):] for r in rows}
    page = max(int(r['page']) for r in rows) + 1 if rows else 0
def save():
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['page', 'url', 'title']); w.writeheader(); w.writerows(rows)
while True:
    found = links(get(f'{BASE}/aen/Editoria/{editoria}?page={page}'))
    if not found:
        break
    for href, t in found:
        if href not in seen:
            seen.add(href); rows.append({'page': page, 'url': BASE + href, 'title': t})
    page += 1
    if page % 10 == 0:
        save(); print(page, len(rows), flush=True)
    time.sleep(0.4)
save()
print('pages', page, 'links', len(rows))
