"""Gives every event a municipality (and its coordinates) from the place names cited in its sentences.
Usage: python scripts/geocode_events.py data/interim/mentions.csv data/processed/events.csv data/external/municipios.csv data/processed/events_geo.csv
"""
import collections, re, sys
import pandas as pd
sys.path.insert(0, 'scripts')
from extract_bulletins import fold

ment, ev, mun, out = sys.argv[1:5]
m = pd.read_csv(ment, dtype=str).fillna('')
e = pd.read_csv(ev, dtype=str).fillna('')
mu = pd.read_csv(mun)
mu = mu[mu.codigo_uf == 41].copy()
mu['key'] = mu.nome.map(fold)
# longest names first so "Santa Cruz de Monte Castelo" wins over "Castelo"-like fragments
names = sorted(mu.key, key=len, reverse=True)
rx = re.compile(r'\b(' + '|'.join(re.escape(n) for n in names) + r')\b')
AMBIG = {'pinhao', 'palmeira', 'marilena', 'bela vista do paraiso', 'sao jorge', 'paraiso do norte', 'turvo'}  # kept; listed for review

MANUAL = {'PR-410': 'Morretes',  # Estrada da Graciosa: bulletins call it by name, not by town
          ('PR-170', '2026-10-26'): 'Pinhão'}  # km 466, next to Faxinal do Céu (km 468, Pinhão) in the 2023 bulletin
rows = []
for _, r in e.iterrows():
    sel = m[(m.road == r.road) & (m.date >= r.start) & (m.date <= r.end) & (m.rain == '1')]
    c = collections.Counter()
    for s in sel.sentence:
        # only names that sit near the road code count, to avoid picking towns cited for another road
        f = re.sub(r'\b(?:rio(?! (?:azul|bom|bonito do iguacu|branco do ivai|branco do sul|negro)\b)|ribeirao|arroio|bacia do|usina|ponte)\s+(?:d[aeo]s?\s+)?\w+', ' ', fold(s))
        code = fold(r.road).replace('-', '[-– ]?')
        pos = [mm.start() for mm in re.finditer(code, f)]
        wins = [f[p:p + 160] for p in pos] or [f]
        hits = [h for w in wins for h in rx.findall(w)] or rx.findall(f)
        for hit in hits:
            if hit not in ('parana',):
                c[hit] += 1
    fix = MANUAL.get((r.road, r.start)) or MANUAL.get(r.road)
    if fix:
        c = collections.Counter({fold(fix): 1})
    if not c:  # fall back to the titles
        for t in sel.title:
            for hit in rx.findall(fold(t)):
                if hit != 'parana':
                    c[hit] += 1
    if c:
        top = c.most_common(2)
        k = top[0][0]
        g = mu[mu.key == k].iloc[0]
        # midpoint when a stretch is cited "entre A e B" with both towns tied
        if len(top) > 1 and top[1][1] == top[0][1]:
            g2 = mu[mu.key == top[1][0]].iloc[0]
            lat, lon, name = (g.latitude + g2.latitude) / 2, (g.longitude + g2.longitude) / 2, f'{g.nome} – {g2.nome}'
        else:
            lat, lon, name = g.latitude, g.longitude, g.nome
        rows.append({**r, 'place': name, 'lat': round(lat, 4), 'lon': round(lon, 4)})
    else:
        rows.append({**r, 'place': '', 'lat': '', 'lon': ''})
pd.DataFrame(rows).to_csv(out, index=False)
d = pd.DataFrame(rows)
print('events', len(d), 'geocoded', (d.place != '').sum())
print(d[d.place == ''][['road', 'start', 'first_title']].to_string())
