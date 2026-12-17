"""cache/ の日足から全検証を計算して results.json に書く。
使い方: python kensho_stoploss/analyze.py   （先に fetch.py でキャッシュを作る）
"""
import json, os
import numpy as np, pandas as pd
from engine import *

OUT = {}
D = lambda d, i: d.index[i].strftime('%Y-%m-%d')
G = lambda v: float(np.exp(np.mean(np.log(v))))
R3 = [('trail', 15), ('trail', 25), ('trail', 40)]
VOLR = [('trail', 15), ('trail', 25), ('trail', 40), ('vol', 4), ('vol', 7), ('vol', 10), ('atr', 3), ('atr', 5), ('atr', 8)]
OUT['r3'] = [name(e) for e in R3]; OUT['r3s'] = [short(e) for e in R3]
OUT['volr'] = [name(e) for e in VOLR]; OUT['volrs'] = [short(e) for e in VOLR]


def trades(d, tr):
    return [[D(d, i), round(o, 1), D(d, j) if j is not None else None, round(x, 1) if x else None] for i, o, j, x in tr]


def ix(d, s):
    return int(d.index.get_indexer([pd.Timestamp(s)], method='bfill')[0])


# ---------------------------------------------------------------- キオクシア
k = load('285A'); pk_ = P(k)
a, z = ix(k, '2025-09-11'), len(k) - 1
ipk = ix(k, '2026-06-22')
H = hold(pk_, a, z)
OUT['asof'] = D(k, z)
OUT['kx_meta'] = dict(start=D(k, a), start_px=float(k.open.iloc[a]), prev_high=float(k.high[:'2025-09-04'].max()),
                      signal_close=float(k.close.iloc[a - 1]), last=float(k.close.iloc[z]))
OUT['kx_hold'] = dict(x=H[0], dd=H[1], tax=tax_after(k, [[a, pk_.o[a], None, None]], z), peak=hold(pk_, a, ipk)[0])
OUT['kx_rules'] = []
for e in VOLR:
    q = run(pk_, a, z, e); qp = run(pk_, a, ipk, e)
    OUT['kx_rules'].append(dict(name=name(e), kind=e[0], x=q['x'], dd=q['dd'], n=q['n'], tax=tax_after(k, q['tr'], z),
                                peak=qp['x'], w=q['w'], trades=trades(k, q['tr'])))
OUT['kx_sig'] = float(pk_.sig[a - 1])
ss = []
for s in ('2025-09-08', '2025-09-11', '2025-10-01', '2025-11-04', '2025-12-01', '2026-01-05', '2026-03-02',
          '2026-04-01', '2026-05-01', '2026-06-01'):
    i = ix(k, s)
    ss.append(dict(d=D(k, i), hold=hold(pk_, i, z)[0], r=[run(pk_, i, z, e)['x'] for e in R3]))
OUT['kx_shift'] = ss

# ---------------------------------------------------------------- 半導体の母集団
U = json.load(open(os.path.join(HERE, 'universe.json'), encoding='utf-8'))
uni = []; DATA = {}
for c, nm in U.items():
    try:
        d = load(c)
    except Exception:
        uni.append(dict(c=c, name=nm, err=True)); continue
    DATA[c] = d
    b = d.close[:'2025-12-31'].iloc[-1]
    uni.append(dict(c=c, name=nm, ytd=float(d.close.iloc[-1] / b - 1), val=float((d.close * d.volume).tail(20).mean() / 1e8)))
OUT['uni'] = uni
okU = [u for u in uni if not u.get('err')]
big = sorted([u for u in okU if u['val'] >= 100], key=lambda u: -u['ytd'])
SEL = [u['c'] for u in big[:12]]
WIDE = [u['c'] for u in okU if u['val'] >= 10]
NAME = {u['c']: u['name'] for u in uni}
OUT['uni_err'] = [u['c'] for u in uni if u.get('err')]


def prep(c, s0='2025-09-01'):
    d = DATA[c]; hi = d.close.rolling(250, min_periods=100).max().shift()
    m = d.index[(d.close > hi) & (d.index >= ('2025-09-10' if c == '285A' else s0))]
    if not len(m): return None
    i = d.index.get_loc(m[0]) + 1
    return (d, P(d), i, len(d) - 1) if i < len(d) - 20 else None


ALL = {c: prep(c) for c in dict.fromkeys(SEL + WIDE)}
ALL = {c: v for c, v in ALL.items() if v}
S2 = [c for c in SEL if c in ALL]; W2 = [c for c in WIDE if c in ALL]
OUT['wide_n2'] = len(W2)
sel_rows = []
for c in S2:
    d, p, a2, z2 = ALL[c]; h = hold(p, a2, z2)
    ytd = next(u['ytd'] for u in uni if u['c'] == c)
    sel_rows.append(dict(c=c, name=NAME[c], ytd=ytd, start=D(d, a2), hold=h[0], hdd=h[1],
                         r=[[run(p, a2, z2, e)[kk] for kk in ('x', 'dd', 'n')] for e in R3]))
OUT['sel_rows'] = sel_rows
d, p, a2, z2 = ALL['4062']
OUT['ibiden_trades'] = {name(e): trades(d, run(p, a2, z2, e)['tr']) for e in R3}


def pooled(cs):
    out = []
    for e in R3:
        rr = []; dd = []
        for c in cs:
            d, p, a2, z2 = ALL[c]; h = hold(p, a2, z2); q = run(p, a2, z2, e)
            rr.append(q['x'] / h[0]); dd.append(q['dd'] - h[1])
        rr = np.array(rr)
        out.append([G(rr), int((rr >= 1.005).sum()), float(np.mean(dd))])
    return dict(n=len(cs), r=out)


OUT['pool'] = dict(sel=pooled(S2), selx=pooled([c for c in S2 if c != '285A']), wide=pooled(W2))

# ---------------------------------------------------------------- 6/23から
jun = {}
for c in ('285A', '4062'):
    d = DATA[c]; p = P(d); a3 = ix(d, '2026-06-23'); z3 = len(d) - 1; h = hold(p, a3, z3)
    jun[c] = dict(hold=h, buy=[], flat=[], px=float(d.open.iloc[a3]))
    for e in R3:
        for mode in ('buy', 'flat'):
            q = run(p, a3, z3, e, start_in=(mode == 'buy'))
            jun[c][mode].append(dict(x=q['x'], dd=q['dd'], n=q['n'], trades=trades(d, q['tr'])))
pool4 = []
for lab, cs in (('選抜12銘柄', SEL), ('母集団', WIDE)):
    for mode in ('buy', 'flat'):
        X = {i: [] for i in range(3)}; Hs = []
        for c in cs:
            d = DATA[c]; p = P(d); a3 = ix(d, '2026-06-23'); z3 = len(d) - 1
            Hs.append(hold(p, a3, z3)[0])
            for i, e in enumerate(R3):
                X[i].append(run(p, a3, z3, e, start_in=(mode == 'buy'))['x'])
        Hs = np.array(Hs)
        pool4.append(dict(lab=lab, mode=mode, n=len(Hs), hold=G(Hs),
                          r=[[G(X[i]), int((np.array(X[i]) > Hs * 1.005).sum())] for i in range(3)]))
OUT['jun'] = jun; OUT['jun_pool'] = pool4

# ---------------------------------------------------------------- 過去の相場
HIST = [('9101', '日本郵船', '2020-06-01', ('2021', '2022')),
        ('9104', '商船三井', '2020-06-01', ('2021', '2022')), ('9107', '川崎汽船', '2020-06-01', ('2021', '2022')),
        ('7011', '三菱重工', '2023-01-01', None), ('5803', 'フジクラ', '2024-01-01', None),
        ('8058', '三菱商事', '2020-09-01', None), ('8031', '三井物産', '2020-09-01', None), ('8001', '伊藤忠', '2020-09-01', None),
        ('8002', '丸紅', '2020-09-01', None), ('8053', '住友商事', '2020-09-01', None)]
hist = []; EPS = [('キオクシア', pk_, a, ipk, z)]
for c, nm, s0, pw in HIST:
    d = load(c, long=True, adj=True); raw = load(c, long=True); p = P(d)
    hi = d.close.rolling(750, min_periods=500).max().shift()
    m = d.index[(d.close > hi) & (d.index >= s0)][0]; a3 = d.index.get_loc(m) + 1; z3 = len(d) - 1
    pkd = (d.close[pw[0]:pw[1]] if pw else d.close[a3:]).idxmax(); ip = d.index.get_loc(pkd); i1 = min(z3, ip + 245)
    pts = []
    for lab, e3 in (('天井', ip), ('天井1年後', i1), ('現在', z3)):
        if lab == '天井1年後' and i1 == z3: continue
        h = hold(p, a3, e3)
        pts.append(dict(lab=lab, d=D(d, e3), hold=h, r=[[run(p, a3, e3, e)[kk] for kk in ('x', 'dd', 'n')] for e in VOLR]))
    EPS.append(('過去の大相場10銘柄', p, a3, ip, z3))
    hist.append(dict(c=c, name=nm, start=D(d, a3), start_px=float(raw.open.iloc[a3]), peak=D(d, ip), peak_px=float(raw.close.iloc[ip]),
                     last_px=float(raw.close.iloc[z3]), sig=float(p.sig[a3 - 1]), pts=pts))
OUT['hist'] = hist

# ---------------------------------------------------------------- 一過性大相場銘柄（終値で約定）
SPIKE = [('2413', 'エムスリー', '2019-06-01', None), ('2700', '木徳神糧', '2024-06-01', None), ('3778', 'さくらインターネット', '2023-06-01', None),
         ('278A', 'テラドローン', '2026-01-01', None), ('186A', 'アストロスケールHD', '2025-01-01', None),
         ('3103', 'ユニチカ', '2024-06-01', None), ('3350', 'メタプラネット', '2024-01-01', ('2024', '2025'))]
TR3 = [('trail', 15), ('trail', 25), ('trail', 40)]
spike = []
for c, nm, s0, pw in SPIKE:
    d = load(c, long=True, adj=True); raw = load(c, long=True); p = P(d)
    hi = d.close.rolling(750, min_periods=60).max().shift()
    m = d.index[(d.close > hi) & (d.index >= s0)][0]; a3 = d.index.get_loc(m) + 1; z3 = len(d) - 1
    ip = d.index.get_loc((d.close[pw[0]:pw[1]] if pw else d.close[a3:]).idxmax())
    pts = []
    for lab, e3 in (('天井', ip), ('現在', z3)):
        h = hold(p, a3, e3)
        pts.append(dict(lab=lab, d=D(d, e3), hold=h, r=[[run(p, a3, e3, e, fill='close')[kk] for kk in ('x', 'dd', 'n')] for e in TR3]))
    q = run(p, a3, z3, ('trail', 15), fill='close')
    spike.append(dict(c=c, name=nm, start=D(d, a3), start_px=float(raw.open.iloc[a3]), peak=D(d, ip), peak_px=float(raw.close.iloc[ip]),
                      last_px=float(raw.close.iloc[z3]), sig=float(p.sig[a3 - 1]), pts=pts,
                      tr15=[[D(d, i), float(raw.open.iloc[i] if i == a3 else raw.close.iloc[i]), D(d, j) if j is not None else None,
                             float(raw.close.iloc[j]) if j is not None else None] for i, o, j, x in q['tr']]))
OUT['spike'] = spike

# ---------------------------------------------------------------- 半導体全般：天井時点と期末（固定％とボラ比例）
cyc = []
for lab, endlab, (s0, s1, end) in (('今回（2025年9月〜）', '現在', ('2025-09-01', None, None)),
                                   ('前回（2023〜24年）', '2024年末', ('2023-01-01', '2023-12-31', '2024-12-30'))):
    rows = []
    for c in WIDE:
        d = DATA[c]; p = P(d); hi = d.close.rolling(250, min_periods=120).max().shift()
        msk = (d.close > hi) & (d.index >= s0)
        if s1: msk &= (d.index <= s1)
        m = d.index[msk]
        if not len(m): continue
        a3 = d.index.get_loc(m[0]) + 1
        if a3 >= len(d) - 20 or np.isnan(p.sig[a3 - 1]): continue
        z3 = len(d) - 1 if not end else int(d.index.get_indexer([pd.Timestamp(end)], method='ffill')[0])
        ip = a3 + int(np.argmax(p.c[a3:z3 + 1]))
        if ip - a3 < 20: continue
        hp, hz = hold(p, a3, ip), hold(p, a3, z3)
        EPS.append((lab, p, a3, ip, z3))
        post = np.diff(np.log(p.c[a3:min(z3, a3 + 60) + 1])).std()
        row = dict(c=c, name=NAME[c], up=hp[0], days=ip - a3, peak=D(d, ip), start=D(d, a3), sig=float(p.sig[a3 - 1]),
                   sig_post=float(post), hz=hz[0], rp=[], rz=[], ddi=[], w=[], n=[])
        for e in VOLR:
            qp = run(p, a3, ip, e); qz = run(p, a3, z3, e)
            row['rp'].append(qp['x'] / hp[0]); row['rz'].append(qz['x'] / hz[0]); row['ddi'].append(qz['dd'] - hz[1])
            row['w'].append(qz['w']); row['n'].append(qz['n'])
        rows.append(row)
    cyc.append(dict(lab=lab, endlab=endlab, rows=rows))
OUT['cyc'] = cyc

# ---------------------------------------------------------------- 終値で約定・何倍から損切りを効かせるか
ACT = []
for grp in dict.fromkeys(e[0] for e in EPS):
    eps = [e for e in EPS if e[0] == grp]
    rows = []
    for w in (15, 25, 40):
        for act in (1.0, 2.0, 3.0):
            cells = []
            for fill in ('open', 'close'):
                rz = []; rp = []
                for _, p, a3, ip, z3 in eps:
                    rz.append(run(p, a3, z3, ('trail', w), fill=fill, act=act)['x'] / hold(p, a3, z3)[0])
                    rp.append(run(p, a3, ip, ('trail', w), fill=fill, act=act)['x'] / hold(p, a3, ip)[0])
                cells.append([G(rz), G(rp), int((np.array(rz) >= 1.005).sum())])
            rows.append(dict(w=w, act=act, cells=cells))
    ACT.append(dict(grp=grp, n=len(eps), rows=rows))
OUT['act'] = ACT

json.dump(OUT, open(os.path.join(HERE, 'results.json'), 'w', encoding='utf-8'), ensure_ascii=False, default=float)
print('ok', OUT['asof'], len(S2), len(W2))
