import pandas as pd
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
import json, os, glob
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BARON_PIT = (5007, 10471)

def dist(x, y, pit):
    return ((x - pit[0])**2 + (y - pit[1])**2) ** 0.5

windows = [120, 90, 60, 45, 30, 25, 20, 15, 10, 5]
files = glob.glob('lck_livestats/*_riot.jsonl') + glob.glob('../game/*_riot.jsonl')
print(f'Processing {len(files)} files...')

all_obj = []
for fi, fp in enumerate(files):
    if (fi+1) % 50 == 0: print(f'  {fi+1}...')
    states = {}
    objs = []
    with open(fp, 'r', encoding='utf-8') as f:
        for line in f:
            try: e = json.loads(line)
            except: continue
            schema = e.get('rfc461Schema', '')
            gt = e.get('gameTime', 0)
            if schema == 'stats_update':
                ps = e.get('participants', [])
                bg, rg, bp, rp = 0, 0, [], []
                for p in ps:
                    pid = p.get('participantID', 0)
                    gs = p.get('goldStats', {})
                    g = sum(gs.values()) if gs else p.get('currentGold', 0)
                    pos = p.get('position', {})
                    x, z = pos.get('x', 0), pos.get('z', 0)
                    if 1 <= pid <= 5: bg += g; bp.append((x,z))
                    elif 6 <= pid <= 10: rg += g; rp.append((x,z))
                if bp and rp:
                    states[gt] = {'gd': bg-rg, 'bp': bp, 'rp': rp}
            if schema == 'epic_monster_kill':
                mt = e.get('monsterType', '').lower()
                if 'baron' in mt or 'atakhan' in mt:
                    objs.append({'type': 'baron' if 'baron' in mt else 'atakhan', 'time': gt, 'blue': e.get('killerTeamID')==100})
    for obj in objs:
        row = {'type': obj['type'], 'blue': 1 if obj['blue'] else 0}
        for w in windows:
            target = obj['time'] - w*1000
            if target < 0: continue
            if not states: continue
            closest = min(states.keys(), key=lambda t: abs(t-target))
            if abs(closest-target) < 15000:
                s = states[closest]
                bn = sum(1 for x,y in s['bp'] if dist(x,y,BARON_PIT)<3000)
                rn = sum(1 for x,y in s['rp'] if dist(x,y,BARON_PIT)<3000)
                row[f'pos_{w}'] = bn - rn
                row[f'gold_{w}'] = s['gd']
        if any(f'pos_{w}' in row for w in windows):
            all_obj.append(row)

print(f'Found {len(all_obj)} baron/atakhan objectives')
df = pd.DataFrame(all_obj)
print(df['type'].value_counts())

coefs = []
for w in windows:
    pc, gc = f'pos_{w}', f'gold_{w}'
    if pc not in df.columns: continue
    v = df[[pc, gc, 'blue']].dropna()
    if len(v) < 20: continue
    X = v[[pc, gc]].values
    y = v['blue'].values
    X_s = StandardScaler().fit_transform(X)
    m = LogisticRegression(max_iter=1000).fit(X_s, y)
    coefs.append({'sec': w, 'pos': m.coef_[0][0], 'gold': m.coef_[0][1], 'n': len(v)})

cdf = pd.DataFrame(coefs)
print('\nCoefficients:')
print(cdf.to_string(index=False))

fig, ax = plt.subplots(figsize=(10,6))
ax.plot(cdf['sec'], cdf['pos'], 'b-o', lw=2, ms=8, label='Position')
ax.plot(cdf['sec'], cdf['gold'], 'g-s', lw=2, ms=8, label='Gold')
ax.axhline(0, color='gray', ls='--', alpha=0.5)
ax.set_xlabel('Seconds Before Objective', fontsize=12)
ax.set_ylabel('Coefficient', fontsize=12)
ax.set_title('BARON/ATAKHAN: Position vs Gold Importance', fontsize=14)
ax.invert_xaxis()
ax.legend(fontsize=11)
ax.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig('preobjective_baron_atakhan.png', dpi=150)
cdf.to_csv('preobjective_baron_atakhan.csv', index=False)
print('\nSaved to preobjective_baron_atakhan.png and .csv')
