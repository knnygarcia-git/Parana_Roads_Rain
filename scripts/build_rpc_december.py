"""December 2026 road facts reported by RPC (g1 Paraná), written as one row per fact.

The rows were read by hand from the articles cached in data/raw/g1 and keep only facts (date, road, place,
what happened, deaths, rain reading), never the articles' wording. Personal names are left out.
`roads_in_der` counts the roads named that have a DER-PR closure active (start to end, two days either side) in data/processed/events.csv.
Usage: python scripts/build_rpc_december.py
"""
import json
import pandas as pd

G1 = 'https://g1.globo.com/pr/'
FACTS = [
    dict(date='2026-12-09', kind='Bridge collapse', road='PR-082', place='Ivaté – Icaraíma', town='Icaraíma', deaths=1, rain_mm=None,
         what='Bridge collapsed during heavy overnight rain. A woman went missing and was found dead the next day.',
         url=G1 + 'norte-noroeste/noticia/2026/12/10/mulher-encontrada-ponte-parana.ghtml'),
    dict(date='2026-12-12', kind='Weather alert', road='', place='Whole state', town='', deaths=0, rain_mm=None,
         what='Every city in Paraná under an Inmet danger alert for storms, hail and winds up to 100 km/h.',
         url=G1 + 'oeste-sudoeste/noticia/2026/12/12/parana-tem-todas-as-cidades-sob-alerta-de-perigo.ghtml'),
    dict(date='2026-12-13', kind='Closures', road='PR-477 · PR-485 · PR-492 · PR-461 · PR-182 · PR-082 · PR-592', place='Northwest and southwest', town='', deaths=0, rain_mm=None,
         what='Seven state roads with total closures after the rain: eroded embankments, broken culverts, flooded lanes.',
         url=G1 + 'norte-noroeste/noticia/2026/12/13/interdicoes-rodovias-parana-chuvas-lista-erosao.ghtml'),
    dict(date='2026-12-14', kind='Storm', road='', place='Guarapuava', town='Guarapuava', deaths=0, rain_mm=None,
         what='Storm with winds above 120 km/h: roofs torn off, poles and trees down.',
         url=G1 + 'campos-gerais-sul/noticia/2026/12/14/tempestade-em-guarapuava.ghtml'),
    dict(date='2026-12-15', kind='Road collapse', road='PR-468', place='Mariluz – Umuarama', town='Mariluz', deaths=1, rain_mm=74.4,
         what='A car fell into a hole the rain opened in the asphalt and the driver died. Road fully closed. Simepar recorded 74.4 mm since midnight.',
         url=G1 + 'norte-noroeste/noticia/2026/12/15/carro-cai-buraco-rodovia-parana.ghtml'),
    dict(date='2026-12-15', kind='Landslide', road='PR-482', place='Maria Helena – Nova Olímpia', town='Maria Helena', deaths=1, rain_mm=None,
         what='A man died when an eroded stretch gave way while he photographed it. Road fully closed both ways.',
         url=G1 + 'norte-noroeste/noticia/2026/12/15/fazendeiro-se-aproxima-de-erosao-em-rodovia-para-tirar-foto-e-morre-soterrado-apos-novo-deslizamento-de-terra-no-parana.ghtml'),
    dict(date='2026-12-15', kind='Federal road closure', road='BR-487', place='Cruzeiro do Oeste (km 113)', town='Cruzeiro do Oeste', deaths=0, rain_mm=None,
         what='Bridge over the Rio da Areia damaged by rain, at risk of falling. Fully closed (PRF).',
         url=G1 + 'norte-noroeste/noticia/2026/12/15/fazendeiro-se-aproxima-de-erosao-em-rodovia-para-tirar-foto-e-morre-soterrado-apos-novo-deslizamento-de-terra-no-parana.ghtml'),
    dict(date='2026-12-15', kind='Federal road closure', road='BR-487', place='Icaraíma (km 37)', town='Icaraíma', deaths=0, rain_mm=None,
         what='Flooded and fully closed (PRF).',
         url=G1 + 'norte-noroeste/noticia/2026/12/15/fazendeiro-se-aproxima-de-erosao-em-rodovia-para-tirar-foto-e-morre-soterrado-apos-novo-deslizamento-de-terra-no-parana.ghtml'),
    dict(date='2026-12-15', kind='Federal road closure', road='BR-487', place='Alto Paraíso (km 6.9)', town='Alto Paraíso', deaths=0, rain_mm=None,
         what='Closed towards Mato Grosso do Sul after erosion at a bridge head (PRF).',
         url=G1 + 'norte-noroeste/noticia/2026/12/15/fazendeiro-se-aproxima-de-erosao-em-rodovia-para-tirar-foto-e-morre-soterrado-apos-novo-deslizamento-de-terra-no-parana.ghtml'),
    dict(date='2026-12-16', kind='River flood', road='', place='Rio Paraná, Itaipu', town='', deaths=0, rain_mm=None,
         what='Rain over the basin pushed the Rio Paraná to 115.3 m, with 120.4 m forecast for 17 Dec. Itaipu started a contingency plan in Paraguay.',
         url=G1 + 'oeste-sudoeste/noticia/2026/12/16/cheia-do-rio-paranaplano-de-contingencia-itaipu.ghtml'),
]

mu = pd.read_csv('data/external/municipios.csv')
mu = mu[mu.codigo_uf == 41].set_index('nome')
# the source file places Alto Paraíso (IBGE 4128625) in the southwest; the town is in the northwest, on BR-487 near Icaraíma
mu.loc['Alto Paraíso', ['latitude', 'longitude']] = [-23.513, -53.729]
ev = pd.read_csv('data/processed/events.csv', parse_dates=['start'])
rows = []
for f in FACTS:
    r = dict(f)
    r['lat'] = float(mu.loc[f['town'], 'latitude']) if f['town'] in mu.index else None
    r['lon'] = float(mu.loc[f['town'], 'longitude']) if f['town'] in mu.index else None
    d = pd.Timestamp(f['date'])
    roads = [x.strip() for x in f['road'].split('·') if x.strip()]
    ev['end'] = pd.to_datetime(ev['end'])
    active = lambda x: ((ev.road == x) & (ev.start - pd.Timedelta(days=2) <= d) & (d <= ev.end + pd.Timedelta(days=2))).any()
    r['roads_n'] = len(roads)
    r['roads_in_der'] = int(sum(bool(active(x)) for x in roads))
    r.pop('town')
    rows.append(r)
meta = [{'label': 'build_rpc_december.py', 'value': open(__file__).read(), 'type': 'code', 'lang': 'python'},
        {'label': 'Input', 'value': 'RPC reports published on g1 Paraná, 1–20 December 2026 (facts only, read by hand)'}]
json.dump({'rows': rows, 'meta': meta}, open('outputs/dashboard/rpc_december.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(pd.DataFrame(rows)[['date', 'road', 'place', 'deaths', 'roads_n', 'roads_in_der', 'lat']].to_string())
