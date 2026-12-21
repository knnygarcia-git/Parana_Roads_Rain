"""Daily rainfall per INMET automatic station in Paraná, from the hourly yearly CSVs.

Hours are UTC; a day here is the local day (UTC-3). A station-day counts as valid with >= 20 valid hours.
Usage: python scripts/build_rain.py data/raw/inmet data/processed/rain_daily.csv data/processed/stations.csv
"""
import glob, io, os, sys
import pandas as pd

root, out_daily, out_st = sys.argv[1:4]
days, stations = [], {}
for fn in sorted(glob.glob(os.path.join(root, '*', '*.CSV')) + glob.glob(os.path.join(root, '*', '*.csv'))):
    raw = open(fn, encoding='latin-1').read().splitlines()
    head = dict(l.split(';')[:2] for l in raw[:8] if ';' in l)
    code = head.get('CODIGO (WMO):', '').strip()
    st = {'code': code, 'name': head.get('ESTACAO:', '').strip(),
          'lat': float(head.get('LATITUDE:', 'nan').replace(',', '.')), 'lon': float(head.get('LONGITUDE:', 'nan').replace(',', '.'))}
    stations[code] = st
    df = pd.read_csv(io.StringIO('\n'.join(raw[8:])), sep=';', decimal=',', usecols=[0, 1, 2], names=['d', 'h', 'mm'], header=0, dtype=str)
    df['d'] = df.d.str.replace('/', '-')
    df['h'] = df.h.str.replace(' UTC', '').str.replace(':', '').str.zfill(4).str[:2]
    ts = pd.to_datetime(df.d + ' ' + df.h, format='%Y-%m-%d %H', errors='coerce') - pd.Timedelta(hours=3)
    mm = pd.to_numeric(df.mm.str.replace(',', '.'), errors='coerce')
    mm = mm.where((mm >= 0) & (mm < 200))  # -9999 = missing; >200 mm/h is a sensor error
    g = pd.DataFrame({'date': ts.dt.date, 'mm': mm}).dropna(subset=['date']).groupby('date')['mm'].agg(['sum', 'count']).reset_index()
    g.columns = ['date', 'mm', 'hours']
    g['code'] = code
    days.append(g)
d = pd.concat(days).groupby(['code', 'date'], as_index=False).agg(mm=('mm', 'sum'), hours=('hours', 'sum'))
d = d[d.hours >= 20]
os.makedirs(os.path.dirname(out_daily), exist_ok=True)
d.to_csv(out_daily, index=False)
pd.DataFrame(stations.values()).to_csv(out_st, index=False)
print('stations', len(stations), 'valid station-days', len(d), d.date.min(), d.date.max())
