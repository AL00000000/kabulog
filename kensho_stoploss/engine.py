"""損切り・再inルールのバックテスト本体。

約定の決まり（すべての検証で共通）:
- 売買の判定は終値、約定は翌営業日の始値
- 高値=安値の日（寄らずのストップ安・高）は約定できず、翌日以降に持ち越す
- コストは片道0.1%
"""
import json, os
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'cache')
COST = 0.001


def load(code, long=False, adj=False):
    """Yahoo Finance 日足（分割調整済み）。adj=True で配当込みの調整後株価に換算"""
    f = os.path.join(CACHE, ('long_' if long else '') + f'{code}.json')
    r = json.load(open(f))['chart']['result'][0]
    q = r['indicators']['quote'][0]
    d = pd.DataFrame(q, index=pd.to_datetime([x + 32400 for x in r['timestamp']], unit='s').normalize())
    if adj:
        d['adj'] = r['indicators']['adjclose'][0]['adjclose']
    d = d.dropna()
    d = d[d.volume > 0]
    if adj:
        f = d.adj / d.close
        for k in ('open', 'high', 'low', 'close'):
            d[k] = d[k] * f
    return d[['open', 'high', 'low', 'close', 'volume']]


class P:
    def __init__(s, df):
        s.df = df
        s.o, s.h, s.l, s.c = [df[k].to_numpy(float) for k in ('open', 'high', 'low', 'close')]
        c = df.close
        s.ma = {n: c.rolling(n).mean().to_numpy() for n in (5, 10, 20, 25, 50, 75)}
        s.lo = {n: c.rolling(n).min().shift().to_numpy() for n in (5, 10, 20, 40, 60)}
        s.hi = {n: c.rolling(n).max().shift().to_numpy() for n in (5, 10, 12, 15, 18, 20, 22, 25, 30, 40, 60)}
        s.ath = c.cummax().shift().to_numpy()


# 売りルール（ex）と再inルール（re）
EX = [('trail', x) for x in (8, 10, 12, 15, 18, 20, 25, 30, 35, 40)] + \
     [('ma', n) for n in (5, 10, 20, 25, 50, 75)] + [('lo', n) for n in (5, 10, 20, 40, 60)]
RE = [('hi', n) for n in (5, 10, 20, 40, 60)] + [('ath', 0), ('exitpx', 0)] + \
     [('ma', n) for n in (5, 10, 20, 25, 50, 75)] + [('reb', y) for y in (10, 15, 20, 25, 30, 40, 50)] + [('never', 0)]


def ex_name(e):
    k, v = e
    return {'trail': f'高値から{v}%下落', 'ma': f'{v}日線割れ', 'lo': f'{v}日安値割れ'}[k]


def re_name(r):
    k, v = r
    return {'hi': f'{v}日高値更新', 'ath': '上場来高値更新', 'exitpx': '売値を上回る', 'ma': f'{v}日線回復',
            'reb': f'底から+{v}%', 'never': '再inしない'}[k]


def ex_short(e):
    k, v = e
    return {'trail': f'−{v}%', 'ma': f'{v}日線', 'lo': f'{v}日安値'}[k]


def re_short(r):
    k, v = r
    return {'hi': f'{v}日高値', 'ath': '最高値', 'exitpx': '売値超', 'ma': f'{v}日線', 'reb': f'底+{v}%', 'never': 'なし'}[k]


def _sell(p, i, ex, peak):
    k, v = ex
    if k == 'trail':
        return p.c[i] <= peak * (1 - v / 100)
    return p.c[i] < (p.ma if k == 'ma' else p.lo)[v][i]


def run(p, i0, i1, ex, re, start_in=True, nosell=(), force=None):
    """i0=最初の約定日, i1=最終評価日(含む)。
    start_in=False なら現金で始め、再inシグナルを待つ。
    nosell=[(a,b)]: 約定日 a<=t<b の売りを出さない（戦争例外）
    force={i:'S'|'B'}: i日の始値で強制的に売る/買う（戦争例外）"""
    force = force or {}
    o, h, l, c = p.o, p.h, p.l, p.c
    cash, sh = 1., 0.
    pend = 'B' if start_in else None
    eq, tr = [], []
    peak = 0.; xp = 0.; tro = c[i0 - 1] if not start_in else 1e18
    for i in range(i0, i1 + 1):
        if i in force:
            pend = force[i] if (force[i] == 'S') == (sh > 0) else None
        if pend and h[i] != l[i]:
            if pend == 'B':
                sh = cash * (1 - COST) / o[i]; cash = 0; peak = 0.; tr.append([i, o[i], None, None])
            else:
                cash = sh * o[i] * (1 - COST); sh = 0; tro = 1e18; xp = o[i]; tr[-1][2:] = [i, o[i]]
            pend = None
        eq.append(cash + sh * c[i])
        if sh:
            peak = max(peak, c[i])
            s = _sell(p, i, ex, peak)
            if any(a <= i + 1 < b for a, b in nosell):
                s = False
            pend = 'S' if s else None
        else:
            tro = min(tro, c[i]); k, v = re
            if k == 'hi': b = c[i] > p.hi[v][i]
            elif k == 'ath': b = c[i] > p.ath[i]
            elif k == 'exitpx': b = c[i] > xp if xp else c[i] > p.ma[50][i]
            elif k == 'ma': b = c[i] > p.ma[v][i]
            elif k == 'reb': b = c[i] >= tro * (1 + v / 100)
            else: b = False
            # 売り条件がまだ成り立っている日は買わない（移動平均・安値割れルールのみ）
            if b and ex[0] != 'trail' and _sell(p, i, ex, 0):
                b = False
            pend = 'B' if b else None
    e = np.array(eq); pk = np.maximum.accumulate(np.r_[1, e])[1:]
    return dict(x=float(e[-1]), dd=float((e / pk - 1).min()), n=len(tr), tr=tr, eq=e)


def hold(p, i0, i1):
    e = p.c[i0:i1 + 1] / p.o[i0] * (1 - COST)
    pk = np.maximum.accumulate(np.r_[1, e])[1:]
    return float(e[-1]), float((e / pk - 1).min())


def grid(p, i0, i1, **k):
    return pd.DataFrame([dict(ex=a, re=b, **{kk: v for kk, v in run(p, i0, i1, a, b, **k).items() if kk in ('x', 'dd', 'n')})
                         for a in EX for b in RE])


def tax_after(df, tr, i_last):
    """特定口座（源泉徴収あり）の近似。年内は損益通算、年越しの損は翌年以降に繰越。最終日に全部売ったとみなす"""
    cash = 1.; yr = None; pl = paid = cf = 0.
    last = df.close.iloc[i_last]
    for i, o, j, x in tr:
        x = x or last; j = j or i_last; y = df.index[j].year
        if y != yr:
            cf = min(0, cf + pl) if yr else 0; yr = y; pl = 0.; paid = 0.
        inv = cash; cash = inv * (1 - COST) / o * x * (1 - COST); pl += cash - inv
        due = .20315 * max(0, pl + cf); cash -= due - paid; paid = due
    return cash
