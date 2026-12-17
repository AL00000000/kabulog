"""cache/ の日足から全検証を計算して results.json に書く。
使い方: python kensho_stoploss/analyze.py   （先に fetch.py でキャッシュを作る）
"""
import json, os
import numpy as np, pandas as pd
from engine import *

OUT = {}
D = lambda d, i: d.index[i].strftime('%Y-%m-%d')


def trades(d, tr):
    return [[D(d, i), round(o, 1), D(d, j) if j is not None else None, round(x, 1) if x else None] for i, o, j, x in tr]


def ix(d, s):
    return int(d.index.get_indexer([pd.Timestamp(s)], method='bfill')[0])


# ---------------------------------------------------------------- 1. キオクシア
k = load('285A'); pk_ = P(k)
a, z = ix(k, '2025-09-11'), len(k) - 1
ipk = ix(k, '2026-06-22')
H = hold(pk_, a, z)
OUT['asof'] = D(k, z)
OUT['kx_meta'] = dict(start=D(k, a), start_px=k.open.iloc[a], prev_high=float(k.high[:'2025-09-04'].max()),
                      signal_close=float(k.close.iloc[a - 1]), last=float(k.close.iloc[z]),
                      peak_day='2026-06-22', peak_close=float(k.close.iloc[ipk]), peak_high=float(k.high.max()),
                      low_close=float(k.close['2026-07':].min()))
OUT['kx_hold'] = dict(x=H[0], dd=H[1], tax=tax_after(k, [[a, pk_.o[a], None, None]], z), peak=hold(pk_, a, ipk)[0])
RULES = [(('trail', 15), ('hi', 20)), (('trail', 18), ('hi', 20)), (('trail', 25), ('hi', 20)), (('trail', 40), ('hi', 20)),
         (('lo', 40), ('hi', 20)), (('ma', 50), ('exitpx', 0)), (('ma', 25), ('hi', 20)), (('ma', 75), ('hi', 20))]
rows = []
for e, r in RULES:
    q = run(pk_, a, z, e, r); qp = run(pk_, a, ipk, e, r)
    rows.append(dict(ex=ex_name(e), re=re_name(r), x=q['x'], dd=q['dd'], n=q['n'], tax=tax_after(k, q['tr'], z),
                     peak=qp['x'], trades=trades(k, q['tr'])))
OUT['kx_rules'] = rows
g = grid(pk_, a, z); gp = grid(pk_, a, ipk); hp = hold(pk_, a, ipk)[0]
OUT['kx_grid'] = dict(ex=[ex_short(e) for e in EX], re=[re_short(r) for r in RE],
                      exl=[ex_name(e) for e in EX], rel=[re_name(r) for r in RE],
                      x=[[float(g.x[i * len(RE) + j]) for j in range(len(RE))] for i in range(len(EX))],
                      dd=[[float(g.dd[i * len(RE) + j]) for j in range(len(RE))] for i in range(len(EX))],
                      xp=[[float(gp.x[i * len(RE) + j]) for j in range(len(RE))] for i in range(len(EX))],
                      hold=H[0], hold_peak=hp, beat=int((g.x > H[0]).sum()), beat_peak=int((gp.x > hp).sum()),
                      median=float(g.x.median()))
# 期間分割
cuts = []
for cut in ('2025-12-30', '2026-03-31', '2026-06-22'):
    m = ix(k, cut); A = grid(pk_, a, m); B = grid(pk_, m + 1, z); hA, hB = hold(pk_, a, m)[0], hold(pk_, m + 1, z)[0]
    top = A.sort_values('x', ascending=False).head(5).index
    cuts.append(dict(cut=cut, hA=hA, hB=hB, beatA=int((A.x > hA).sum()), beatB=int((B.x > hB).sum()),
                     corr=float(A.x.corr(B.x, method='spearman')),
                     top=[dict(rule=f'{ex_name(A.ex[t])}／{re_name(A.re[t])}', A=float(A.x[t]), B=float(B.x[t])) for t in top]))
OUT['kx_cuts'] = cuts
OUT['kx_sens_trail'] = [[v, run(pk_, a, z, ('trail', v), ('hi', 20))['x']] for v in range(10, 42)]
OUT['kx_sens_re'] = [[n, run(pk_, a, z, ('trail', 15), ('hi', n))['x'], run(pk_, a, z, ('trail', 18), ('hi', n))['x']]
                     for n in (10, 12, 15, 18, 20, 22, 25, 30, 40)]
ss = []
for s in ('2025-09-08', '2025-09-11', '2025-10-01', '2025-11-04', '2025-12-01', '2026-01-05', '2026-03-02',
          '2026-04-01', '2026-05-01', '2026-06-01', '2026-06-22', '2026-07-01'):
    i = ix(k, s)
    ss.append(dict(d=D(k, i), hold=hold(pk_, i, z)[0], r=[run(pk_, i, z, e, r)['x'] for e, r in RULES[:3] + RULES[5:6]]))
OUT['kx_shift'] = ss

# ---------------------------------------------------------------- 2. 半導体の母集団
U = json.load(open(os.path.join(HERE, 'universe.json'), encoding='utf-8'))
uni = []
DATA = {}
for c, name in U.items():
    try:
        d = load(c)
    except Exception:
        uni.append(dict(c=c, name=name, err=True)); continue
    DATA[c] = d
    b = d.close[:'2025-12-31'].iloc[-1]
    uni.append(dict(c=c, name=name, ytd=float(d.close.iloc[-1] / b - 1),
                    val=float((d.close * d.volume).tail(20).mean() / 1e8)))
OUT['uni'] = uni
okU = [u for u in uni if not u.get('err')]
big = sorted([u for u in okU if u['val'] >= 100], key=lambda u: -u['ytd'])
SEL = [u['c'] for u in big[:12]]
WIDE = [u['c'] for u in okU if u['val'] >= 10]
NAME = {u['c']: u['name'] for u in uni}
OUT['sel'] = SEL; OUT['wide_n'] = len(WIDE); OUT['uni_err'] = [u['c'] for u in uni if u.get('err')]


def prep(c, s0='2025-09-01'):
    d = DATA[c]; hi = d.close.rolling(250, min_periods=100).max().shift()
    m = d.index[(d.close > hi) & (d.index >= (('2025-09-10') if c == '285A' else s0))]
    if not len(m): return None
    i = d.index.get_loc(m[0]) + 1
    return (d, P(d), i, len(d) - 1) if i < len(d) - 20 else None


ALL = {c: prep(c) for c in dict.fromkeys(SEL + WIDE)}
ALL = {c: v for c, v in ALL.items() if v}
R7 = [(('trail', 15), ('hi', 20)), (('trail', 18), ('hi', 20)), (('trail', 25), ('hi', 20)), (('trail', 40), ('hi', 20)),
      (('ma', 50), ('exitpx', 0)), (('ma', 75), ('hi', 20)), (('lo', 40), ('hi', 20))]
OUT['r7'] = [f'{ex_short(e)}／{re_short(r)}' for e, r in R7]
OUT['r7l'] = [f'{ex_name(e)}で売り、{re_name(r)}で再in' for e, r in R7]
sel_rows = []
for c in SEL:
    if c not in ALL: continue
    d, p, a2, z2 = ALL[c]; h = hold(p, a2, z2)
    ytd = next(u['ytd'] for u in uni if u['c'] == c)
    sel_rows.append(dict(c=c, name=NAME[c], ytd=ytd, start=D(d, a2), hold=h[0], hdd=h[1],
                         r=[[run(p, a2, z2, e, r)[kk] for kk in ('x', 'dd', 'n')] for e, r in R7]))
OUT['sel_rows'] = sel_rows
d, p, a2, z2 = ALL['4062']
OUT['ibiden_trades'] = {f'{ex_name(e)}': trades(d, run(p, a2, z2, e, r)['tr']) for e, r in R7[:3]}
gi = grid(p, a2, z2); OUT['ibiden_grid_beat'] = int((gi.x > hold(p, a2, z2)[0]).sum())


def pooled(cs):
    G = []
    for c in cs:
        d, p, a2, z2 = ALL[c]; gg = grid(p, a2, z2); h = hold(p, a2, z2)
        gg['lr'] = np.log(gg.x / h[0]); gg['win'] = gg.x > h[0]; gg['ddi'] = gg.dd - h[1]; G.append(gg)
    G = pd.concat(G); G['k'] = [f'{ex_name(e)}／{re_name(r)}' for e, r in zip(G.ex, G.re)]
    s = G.groupby('k', sort=False).agg(ratio=('lr', lambda v: float(np.exp(v.mean()))), win=('win', 'sum'), ddi=('ddi', 'mean'))
    keys = [f'{ex_name(e)}／{re_name(r)}' for e, r in R7]
    return dict(n=len(cs), beat=int((s.ratio > 1).sum()),
                top=[[i, float(v.ratio), int(v.win), float(v.ddi)] for i, v in s.sort_values('ratio', ascending=False).head(6).iterrows()],
                r7=[[float(s.loc[kk].ratio), int(s.loc[kk].win), float(s.loc[kk].ddi)] for kk in keys])


S2 = [c for c in SEL if c in ALL]; W2 = [c for c in WIDE if c in ALL]
OUT['pool'] = dict(sel=pooled(S2), selx=pooled([c for c in S2 if c != '285A']), wide=pooled(W2))
OUT['wide_hold_up'] = int(sum(hold(ALL[c][1], *ALL[c][2:])[0] > 1 for c in W2)); OUT['wide_n2'] = len(W2)

# ---------------------------------------------------------------- 3. イラン戦争の例外
def WAR(d):
    a3, b3, c3 = ix(d, '2026-03-02'), ix(d, '2026-04-08'), ix(d, '2026-07-09')
    return [('なし', {}), ('開戦から停戦まで損切りを止める', dict(nosell=[(a3, b3)])),
            ('開戦で売り、停戦で買い戻す', dict(force={a3: 'S', b3: 'B'})),
            ('停戦で買い戻すだけ', dict(force={b3: 'B'})),
            ('損切り停止＋戦闘再開(7/9)で売り', dict(nosell=[(a3, b3)], force={c3: 'S'})),
            ('停戦で買い戻し＋戦闘再開(7/9)で売り', dict(force={b3: 'B', c3: 'S'}))]


war = []
for e, r in R7[:6]:
    base = {c: run(ALL[c][1], *ALL[c][2:], e, r) for c in W2}
    rows = []
    for wi, (lab, _) in enumerate(WAR(ALL['285A'][0])):
        v = {c: run(ALL[c][1], *ALL[c][2:], e, r, **WAR(ALL[c][0])[wi][1]) for c in W2}
        f = lambda cs: float(np.exp(np.mean([np.log(v[c]['x'] / base[c]['x']) for c in cs])))
        rows.append(dict(lab=lab, kx=[v['285A']['x'], v['285A']['dd'], v['285A']['n']], ib=[v['4062']['x'], v['4062']['dd'], v['4062']['n']],
                         sel=f(S2), sel_up=sum(v[c]['x'] > base[c]['x'] * 1.0001 for c in S2),
                         wide=f(W2), wide_up=sum(v[c]['x'] > base[c]['x'] * 1.0001 for c in W2)))
    war.append(dict(rule=f'{ex_name(e)}／{re_name(r)}', rows=rows))
OUT['war'] = war

# ---------------------------------------------------------------- 4. 6/23から
R4 = [(('trail', 15), ('hi', 20)), (('trail', 18), ('hi', 20)), (('trail', 25), ('hi', 20)), (('ma', 50), ('exitpx', 0))]
OUT['r4'] = [f'{ex_name(e)}／{re_name(r)}' for e, r in R4]
jun = {}
for c in ('285A', '4062'):
    d = DATA[c]; p = P(d); a3 = ix(d, '2026-06-23'); z3 = len(d) - 1; h = hold(p, a3, z3)
    jun[c] = dict(hold=h, buy=[], flat=[], px=float(d.open.iloc[a3]))
    for e, r in R4:
        for mode in ('buy', 'flat'):
            q = run(p, a3, z3, e, r, start_in=(mode == 'buy'))
            jun[c][mode].append(dict(x=q['x'], dd=q['dd'], n=q['n'], trades=trades(d, q['tr'])))
pool4 = []
for lab, cs in (('選抜12銘柄', SEL), ('母集団', WIDE)):
    for mode in ('buy', 'flat'):
        X = {i: [] for i in range(3)}; Hs = []
        for c in cs:
            d = DATA[c]; p = P(d); a3 = ix(d, '2026-06-23'); z3 = len(d) - 1
            Hs.append(hold(p, a3, z3)[0])
            for i, (e, r) in enumerate(R4[:3]):
                X[i].append(run(p, a3, z3, e, r, start_in=(mode == 'buy'))['x'])
        Hs = np.array(Hs)
        pool4.append(dict(lab=lab, mode=mode, n=len(Hs), hold=float(np.exp(np.log(Hs).mean())),
                          r=[[float(np.exp(np.log(X[i]).mean())), int((np.array(X[i]) > Hs).sum())] for i in range(3)]))
OUT['jun'] = jun; OUT['jun_pool'] = pool4

# ---------------------------------------------------------------- 5. 過去の相場
HIST = [('2413', 'エムスリー', '2019-06-01', None), ('9101', '日本郵船', '2020-06-01', ('2021', '2022')),
        ('9104', '商船三井', '2020-06-01', ('2021', '2022')), ('9107', '川崎汽船', '2020-06-01', ('2021', '2022')),
        ('7011', '三菱重工', '2023-01-01', None), ('5803', 'フジクラ', '2024-01-01', None)]
hist = []
for c, nm, s0, pw in HIST:
    d = load(c, long=True, adj=True); raw = load(c, long=True); p = P(d)
    hi = d.close.rolling(750, min_periods=500).max().shift()
    m = d.index[(d.close > hi) & (d.index >= s0)][0]; a3 = d.index.get_loc(m) + 1; z3 = len(d) - 1
    pkd = (d.close[pw[0]:pw[1]] if pw else d.close[a3:]).idxmax(); ip = d.index.get_loc(pkd); i1 = min(z3, ip + 245)
    pts = []
    for lab, e3 in (('天井', ip), ('天井1年後', i1), ('現在', z3)):
        if lab == '天井1年後' and i1 == z3: continue
        h = hold(p, a3, e3); gg = grid(p, a3, e3)
        pts.append(dict(lab=lab, d=D(d, e3), hold=h, r=[[run(p, a3, e3, e, r)[kk] for kk in ('x', 'dd', 'n')] for e, r in R4],
                        beat=int((gg.x > h[0]).sum())))
    hist.append(dict(c=c, name=nm, start=D(d, a3), start_px=float(raw.open.iloc[a3]), peak=D(d, ip), peak_px=float(raw.close.iloc[ip]),
                     last_px=float(raw.close.iloc[z3]), pts=pts))
OUT['hist'] = hist

# ---------------------------------------------------------------- 6. 半導体全般・天井時点
R6 = [(('trail', 15), ('hi', 20)), (('trail', 18), ('hi', 20)), (('trail', 25), ('hi', 20)), (('trail', 35), ('ath', 0)),
      (('ma', 50), ('exitpx', 0)), (('ma', 25), ('hi', 20))]
OUT['r6'] = [f'{ex_name(e)}／{re_name(r)}' for e, r in R6]
cyc = []
for lab, (s0, s1, pend) in (('今回（2025年9月〜）', ('2025-09-01', None, None)), ('前回（2023〜24年）', ('2023-01-01', '2023-12-31', '2024-12-31'))):
    rows = []
    for c in WIDE:
        d = DATA[c]; hi = d.close.rolling(250, min_periods=120).max().shift()
        msk = (d.close > hi) & (d.index >= s0)
        if s1: msk &= (d.index <= s1)
        m = d.index[msk]
        if not len(m): continue
        a3 = d.index.get_loc(m[0]) + 1
        if a3 >= len(d) - 20: continue
        seg = d.close.iloc[a3:] if not pend else d.close.iloc[a3:][:pend]
        ip = d.index.get_loc(seg.idxmax())
        if ip - a3 < 20: continue
        p = P(d); h = hold(p, a3, ip); gg = grid(p, a3, ip)
        rows.append(dict(c=c, name=NAME[c], up=h[0], days=ip - a3, peak=D(d, ip), start=D(d, a3),
                         r=[run(p, a3, ip, e, r)['x'] / h[0] for e, r in R6], gwin=int((gg.x > h[0]).sum()),
                         gmed=float((gg.x / h[0]).median())))
    cyc.append(dict(lab=lab, rows=rows))
OUT['cyc'] = cyc

json.dump(OUT, open(os.path.join(HERE, 'results.json'), 'w', encoding='utf-8'), ensure_ascii=False, default=float)
print('ok', OUT['asof'], len(SEL), len(W2))
