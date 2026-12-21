"""How much rain closes a Paraná state road? Joins closure events with the nearest INMET station's rainfall.

Unit of analysis: station-day. A station-day is positive when a rain closure, located within MAX_KM of that station
(and closer to it than to any other station with data), shows up in a DER-PR bulletin that day.
Rain features use the larger of the window ending on the bulletin day and the one ending the day before,
because bulletins often come out the morning after the storm:
  r24 = max(rain[d], rain[d-1]);  r72 = max(sum d-2..d, sum d-3..d-1);  r7d = sum d-6..d (antecedent wetness)
Usage: python scripts/rain_threshold.py data/processed outputs
"""
import json, os, sys
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score, average_precision_score

proc, outdir = sys.argv[1:3]
os.makedirs(outdir, exist_ok=True)
MAX_KM = 80
START, END = '2023-01-01', '2026-12-20'   # years where the AEN archive holds DER-PR rain bulletins consistently

st = pd.read_csv(f'{proc}/stations.csv')
rain = pd.read_csv(f'{proc}/rain_daily.csv', parse_dates=['date'])
ev = pd.read_csv(f'{proc}/events_geo.csv', parse_dates=['start']).dropna(subset=['lat'])


def km(lat1, lon1, lat2, lon2):
    p = np.pi / 180
    a = np.sin((lat2 - lat1) * p / 2) ** 2 + np.cos(lat1 * p) * np.cos(lat2 * p) * np.sin((lon2 - lon1) * p / 2) ** 2
    return 12742 * np.arcsin(np.sqrt(a))


# full daily grid per station so rolling windows see gaps as NaN, not as neighbours
grid = []
for code, g in rain.groupby('code'):
    s = g.set_index('date')['mm'].asfreq('D')
    f = pd.DataFrame({'mm': s})
    f['r24'] = np.fmax(f.mm, f.mm.shift(1)).where(f.mm.notna() | f.mm.shift(1).notna())
    s3 = f.mm.rolling(3, min_periods=3).sum()
    f['r72'] = np.fmax(s3, s3.shift(1))
    f['r7d'] = f.mm.rolling(7, min_periods=6).sum()
    f['code'] = code
    grid.append(f.reset_index())
grid = pd.concat(grid).rename(columns={'index': 'date'})
grid = grid.merge(st[['code', 'name', 'lat', 'lon']], on='code')

# attach every event to the nearest station that has r72 on the bulletin day
rows = []
for _, e in ev.iterrows():
    day = grid[(grid.date == e.start) & grid.r72.notna()].copy()
    if day.empty:
        rows.append({**e, 'code': None}); continue
    day['dist'] = km(e.lat, e.lon, day.lat, day.lon)
    b = day.sort_values('dist').iloc[0]
    rows.append({**e, 'code': b.code if b.dist <= MAX_KM else None, 'station': b['name'], 'dist_km': round(b.dist, 1),
                 'mm_day': b.mm, 'r24': b.r24, 'r72': b.r72, 'r7d': b.r7d})
evr = pd.DataFrame(rows)
evr.to_csv(f'{outdir}/events_with_rain.csv', index=False)
matched = evr[evr.code.notna()]
print(f'events {len(ev)}, matched to a station <= {MAX_KM} km with data: {len(matched)}')
print(matched[['road', 'start', 'place', 'station', 'dist_km', 'r24', 'r72', 'r7d']].round(1).to_string())

# station-day table
sd = grid[(grid.date >= START) & (grid.date <= END)].dropna(subset=['r24', 'r72', 'r7d']).copy()
pos = set(zip(matched.code, matched.start))
sd['y'] = [int((c, d) in pos) for c, d in zip(sd.code, sd.date)]
sd['year'] = sd.date.dt.year
sd['month'] = sd.date.dt.month
print('station-days', len(sd), 'positive', sd.y.sum(), 'events lost to the window/coverage', len(matched) - sd.y.sum())

# empirical probability by 72 h bins
bins = [0, 10, 25, 50, 75, 100, 150, 1000]
lab = ['<10', '10–25', '25–50', '50–75', '75–100', '100–150', '≥150']
sd['bin72'] = pd.cut(sd.r72, bins, right=False, labels=lab)
tab = sd.groupby('bin72', observed=False).agg(days=('y', 'size'), closures=('y', 'sum'))
tab['p_closure_%'] = (100 * tab.closures / tab.days).round(2)
tab['share_of_closures_%'] = (100 * tab.closures / tab.closures.sum()).round(1)
print(tab.to_string())

# models, validated leaving one year out (positives cluster in 2023 and 2026, so this is the honest test)
X = pd.DataFrame({'l24': np.log1p(sd.r24), 'l72': np.log1p(sd.r72), 'l7d': np.log1p(sd.r7d),
                  'ms': np.sin(2 * np.pi * sd.month / 12), 'mc': np.cos(2 * np.pi * sd.month / 12)})
y = sd.y.values
specs = {'r24 only': ['l24'], 'r72 only': ['l72'], 'r24+r72+r7d': ['l24', 'l72', 'l7d'],
         'rain + season': ['l24', 'l72', 'l7d', 'ms', 'mc']}
res = {}
for name, cols in specs.items():
    for kind in ['logit', 'gbm']:
        p = np.zeros(len(y))
        for yr in sorted(sd.year.unique()):
            tr, te = sd.year.values != yr, sd.year.values == yr
            if y[tr].sum() < 5:
                continue
            m = (LogisticRegression(class_weight='balanced', max_iter=1000) if kind == 'logit'
                 else HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, class_weight='balanced',
                                                     min_samples_leaf=50, random_state=0))
            m.fit(X.loc[tr, cols], y[tr]); p[te] = m.predict_proba(X.loc[te, cols])[:, 1]
        res[f'{name} | {kind}'] = {'auc': round(roc_auc_score(y, p), 3), 'ap': round(average_precision_score(y, p), 4)}
base = y.mean()
print('base rate', round(base, 5)); print(pd.DataFrame(res).T.to_string())

# final curve: logistic on log1p(r72), unweighted, so the output is a real probability per station-day
lr = LogisticRegression(max_iter=1000).fit(X[['l72']], y)
grid72 = np.arange(0, 251, 5)
curve = lr.predict_proba(pd.DataFrame({'l72': np.log1p(grid72)}))[:, 1]
# alert threshold table: if we flag days with r72 >= t, how many closures do we catch and how many days do we flag
thr = []
for t in [25, 50, 75, 100, 125, 150]:
    flag = sd.r72 >= t
    thr.append({'r72_mm': t, 'days_flagged_%': round(100 * flag.mean(), 2), 'closures_caught_%': round(100 * sd.y[flag].sum() / y.sum(), 1),
                'precision_%': round(100 * sd.y[flag].mean(), 2)})
thr = pd.DataFrame(thr); print(thr.to_string())

summary = {'n_events': int(len(ev)), 'n_matched': int(len(matched)), 'n_positive_station_days': int(y.sum()),
           'station_days': int(len(sd)), 'stations': int(sd.code.nunique()), 'window': [START, END], 'max_km': MAX_KM,
           'median_r24_events': float(matched.r24.median()), 'median_r72_events': float(matched.r72.median()),
           'median_r7d_events': float(matched.r7d.median()),
           'median_r72_all_days': float(sd.r72.median()), 'p90_r72_all_days': float(sd.r72.quantile(.9)),
           'models': res, 'base_rate': float(base),
           'curve': {'r72': grid72.tolist(), 'p': [float(v) for v in curve]},
           'bins': tab.reset_index().astype({'bin72': str}).to_dict('records'), 'thresholds': thr.to_dict('records')}
json.dump(summary, open(f'{outdir}/summary.json', 'w'), indent=1, ensure_ascii=False)
sd[['code', 'name', 'lat', 'lon', 'date', 'mm', 'r24', 'r72', 'r7d', 'y']].to_csv(f'{outdir}/station_days.csv', index=False)
