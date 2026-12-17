"""損切り・再inルールのバックテスト本体。

売り（3種類）:
- ('trail', x): 買ってからの最高終値から x% 下落した終値で売り
- ('vol', k)  : 同、下落幅を「買う前日までの60営業日の日次リターンの標準偏差 σ」の k 倍にする（買うたびに決め直す）
- ('atr', k)  : 同、下落幅を「その日の20日ATR（平均的な1日の値幅）」の k 倍にする（毎日変わる）
再in: 終値が直近20営業日の終値の最高値を超えたら買い直す

約定の決まり:
- 判定は終値、約定は翌営業日の始値
- 高値=安値の日（寄らずのストップ安・高）は約定できず、翌日以降に持ち越す
- コストは片道0.1%
"""
import json, os
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'cache')
COST = 0.001
SIG_N = 60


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
        s.hi20 = c.rolling(20).max().shift().to_numpy()
        s.sig = np.log(c).diff().rolling(SIG_N).std().to_numpy()
        tr = pd.concat([df.high - df.low, (df.high - c.shift()).abs(), (df.low - c.shift()).abs()], axis=1).max(axis=1)
        s.atr = tr.rolling(20).mean().to_numpy()


def name(ex):
    k, v = ex
    return {'trail': f'高値から{v}%下落', 'vol': f'高値からσの{v}倍下落', 'atr': f'高値からATRの{v}倍下落'}[k]


def short(ex):
    k, v = ex
    return {'trail': f'{v}%', 'vol': f'σ×{v}', 'atr': f'ATR×{v}'}[k]


def run(p, i0, i1, ex, start_in=True, nosell=(), force=None, fill='open', act=1.0):
    """i0=最初の約定日, i1=最終評価日(含む)。
    start_in=False なら現金で始め、再inシグナルを待つ。
    nosell=[(a,b)]: 約定日 a<=t<b の売りを出さない（戦争例外）
    force={i:'S'|'B'}: i日の始値で強制的に売る/買う
    fill='close': 合図の出た日の終値で約定する（既定は翌日始値。最初の買いはどちらも i0 の始値）
    act: 買値（買い直した値段）の act 倍まで上がるまで売りを出さない"""
    force = force or {}
    o, h, l, c = p.o, p.h, p.l, p.c
    k, v = ex
    cash, sh = 1., 0.
    pend = 'B' if start_in else None
    eq, tr, ws = [], [], []
    peak = 0.; w = None; ep = 0.
    if fill == 'close' and start_in:
        sh = cash * (1 - COST) / o[i0]; cash = 0; tr.append([i0, o[i0], None, None]); ep = o[i0]; pend = None
        w = v / 100 if k == 'trail' else (min(.9, v * p.sig[i0 - 1]) if k == 'vol' else None)
        if w is not None: ws.append(w)
    for i in range(i0, i1 + 1):
        if i in force:
            pend = force[i] if (force[i] == 'S') == (sh > 0) else None
        if pend and h[i] != l[i]:
            if pend == 'B':
                sh = cash * (1 - COST) / o[i]; cash = 0; peak = 0.; tr.append([i, o[i], None, None]); ep = o[i]
                w = v / 100 if k == 'trail' else (min(.9, v * p.sig[i - 1]) if k == 'vol' else None)
                if w is not None: ws.append(w)
            else:
                cash = sh * o[i] * (1 - COST); sh = 0; tr[-1][2:] = [i, o[i]]
            pend = None
        if sh:
            peak = max(peak, c[i])
            s = c[i] <= peak - v * p.atr[i] if k == 'atr' else c[i] <= peak * (1 - w)
            if act > 1 and peak < ep * act:
                s = False
            if any(a <= i + 1 < b for a, b in nosell):
                s = False
            pend = 'S' if s else None
        else:
            pend = 'B' if c[i] > p.hi20[i] else None
        if fill == 'close' and pend and h[i] != l[i]:
            if pend == 'B':
                sh = cash * (1 - COST) / c[i]; cash = 0; peak = c[i]; tr.append([i, c[i], None, None]); ep = c[i]
                w = v / 100 if k == 'trail' else (min(.9, v * p.sig[i]) if k == 'vol' else None)
                if w is not None: ws.append(w)
            else:
                cash = sh * c[i] * (1 - COST); sh = 0; tr[-1][2:] = [i, c[i]]
            pend = None
        elif fill == 'close':
            pend = None
        eq.append(cash + sh * c[i])
    e = np.array(eq); pk = np.maximum.accumulate(np.r_[1, e])[1:]
    return dict(x=float(e[-1]), dd=float((e / pk - 1).min()), n=len(tr), tr=tr, eq=e,
                w=float(np.mean(ws)) if ws else None)


def hold(p, i0, i1):
    e = p.c[i0:i1 + 1] / p.o[i0] * (1 - COST)
    pk = np.maximum.accumulate(np.r_[1, e])[1:]
    return float(e[-1]), float((e / pk - 1).min())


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
