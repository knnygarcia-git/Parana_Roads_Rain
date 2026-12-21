"""Writes the dashboard's data files ({rows, meta} JSON) from the pipeline outputs.
Usage: python scripts/export_dashboard.py
"""
import csv, json, os
import numpy as np
import pandas as pd

OUT = 'outputs/dashboard'
os.makedirs(OUT, exist_ok=True)
code = lambda f: open(f).read()
s = json.load(open('outputs/summary.json'))


def dump(name, rows, meta):
    rows = json.loads(pd.DataFrame(rows).to_json(orient='records', double_precision=4)) if not isinstance(rows, dict) else rows
    json.dump({'rows': rows, 'meta': meta}, open(f'{OUT}/{name}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print(name, os.path.getsize(f'{OUT}/{name}.json'))


# events, with the AEN bulletin that first reported each one
links = {r['url'].rsplit('/', 1)[-1][:180]: r['url'] for r in csv.DictReader(open('data/raw/aen_infra_links.csv'))}
m = pd.read_csv('data/interim/mentions.csv', dtype=str)
e = pd.read_csv('outputs/events_with_rain.csv', dtype={'kms': str})
first = []
for _, r in e.iterrows():
    sel = m[(m.road == r.road) & (m.date == r.start) & (m.rain == '1')]
    f = sel.file.iloc[0] if len(sel) else ''
    first.append(links.get(f[:-5], ''))
e['source_url'] = first
order = ['flooding', 'landslide', 'embankment', 'erosion', 'bridge_culvert', 'tree_debris']
nice = {'flooding': 'Flooding', 'landslide': 'Landslide', 'embankment': 'Embankment failure', 'erosion': 'Erosion / crater',
        'bridge_culvert': 'Bridge or culvert', 'tree_debris': 'Fallen trees'}
def main_cause(c):
    cs = str(c).split('|') if isinstance(c, str) else []
    for k in order:
        if k in cs:
            return nice[k]
    return 'Not stated'
e['cause'] = e.causes.map(main_cause)
e['in_model'] = (e.code.notna() & (e.start >= s['window'][0]) & (e.start <= s['window'][1])).astype(int)
e['status'] = np.where(e.total == 1, 'Total', 'Partial')
cols = ['road', 'start', 'end', 'place', 'lat', 'lon', 'status', 'cause', 'causes', 'kms', 'n_mentions', 'station', 'dist_km',
        'r24', 'r72', 'r7d', 'in_model', 'first_title', 'source_url']
ev = e[cols].rename(columns={'first_title': 'headline'})
ev['headline'] = ev.headline.str.replace(r'\s+', ' ', regex=True).str.strip()
ev.loc[ev.in_model == 0, ['station', 'dist_km', 'r24', 'r72', 'r7d']] = None
dump('events', ev, [{'label': 'extract_events.py', 'value': code('scripts/extract_events.py'), 'type': 'code', 'lang': 'python'},
                    {'label': 'geocode_events.py', 'value': code('scripts/geocode_events.py'), 'type': 'code', 'lang': 'python'},
                    {'label': 'Input', 'value': 'DER-PR road bulletins published by Agência Estadual de Notícias (aen.pr.gov.br), 2019–2026'}])

thr_meta = [{'label': 'rain_threshold.py', 'value': code('scripts/rain_threshold.py'), 'type': 'code', 'lang': 'python'},
            {'label': 'Input', 'value': 'INMET automatic stations in Paraná, hourly rain (portal.inmet.gov.br), joined with the closure events'}]
sd = pd.read_csv('outputs/station_days.csv', parse_dates=['date'])
y = sd.y.values
dump('risk_bins', [{'band': b['bin72'], 'days': b['days'], 'closures': b['closures'], 'p_pct': b['p_closure_%']} for b in s['bins']], thr_meta)
dump('curve', [{'r72': a, 'p_pct': round(100 * p, 3)} for a, p in zip(s['curve']['r72'], s['curve']['p'])], thr_meta)
alert = []
for t in range(0, 205, 5):
    f = sd.r72 >= t
    alert.append({'mm': t, 'days_flagged': int(f.sum()), 'days_pct': round(100 * f.mean(), 2), 'caught': int(y[f].sum()),
                  'caught_pct': round(100 * y[f].sum() / y.sum(), 1), 'precision_pct': round(100 * y[f].mean(), 2) if f.any() else None})
dump('alert', alert, thr_meta)
mods = []
for k, v in s['models'].items():
    feats, kind = [x.strip() for x in k.split('|')]
    mods.append({'features': feats, 'model': 'Logistic regression' if kind == 'logit' else 'Gradient boosting', 'auc': v['auc'], 'avg_precision': v['ap']})
dump('models', mods, thr_meta)
st = pd.read_csv('data/processed/stations.csv')
cnt = sd.groupby('code').size().rename('days').reset_index()
st = st.merge(cnt, on='code', how='left').fillna({'days': 0})
st['name'] = st.name.str.title()
dump('stations', st[['code', 'name', 'lat', 'lon', 'days']], thr_meta)
dump('baseline', [{'station_days': len(sd), 'closure_days': int(y.sum()), 'stations': int(sd.code.nunique()),
                   'median_r72_all': round(float(sd.r72.median()), 1), 'p90_r72_all': round(float(sd.r72.quantile(.9)), 1),
                   'window_start': s['window'][0], 'window_end': str(sd.date.max().date())}], thr_meta)

# Paraná outline, simplified
from shapely.geometry import shape, mapping
g = json.load(open(os.environ['PR_GEOJSON']))
geom = shape(g['features'][0]['geometry']).simplify(0.01, preserve_topology=True)
polys = sorted(getattr(geom, 'geoms', [geom]), key=lambda p: p.area, reverse=True)[:1]
ring = [[round(x, 3), round(y_, 3)] for x, y_ in polys[0].exterior.coords]
json.dump({'type': 'Feature', 'properties': {'name': 'Paraná'}, 'geometry': {'type': 'Polygon', 'coordinates': [ring]}},
          open(f'{OUT}/outline.json', 'w'), separators=(',', ':'))
print('outline points', len(ring))
