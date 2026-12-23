# B案: 強い業種(33業種)を月1回入れ替えて持つ
import pickle, numpy as np, pandas as pd, csv, sys
sys.path.insert(0, '/tmp/claude-0/s/055070867326/scratchpad/ath')
from bt import TPX, N225, cal, measure
D = '/tmp/claude-0/s/055070867326/scratchpad/ath/data'
M = pickle.load(open(f'{D}/mat.pkl', 'rb'))
F = M['f']
sec = {}
for r in csv.DictReader(open('/home/user/al00000000/kabulog/sector33.csv', encoding='utf-8-sig')):
    sec[r['コード']] = r['33業種']
codes = [c for c in F['c'].columns if c in sec]
C = F['c'][codes]; O = F['o'][codes]; V = F['v'][codes]
Cf = C.ffill()
ret = C / Cf.shift(1) - 1
turn20 = (C * V).rolling(20, min_periods=10).mean()
sectors = sorted(set(sec[c] for c in codes))
secarr = np.array([sec[c] for c in codes])


def sector_index(min_turn=1e9):
    elig = (turn20.shift(1) >= min_turn)
    r = ret.where(elig)
    out = {}
    for s in sectors:
        m = secarr == s
        out[s] = r.loc[:, m].mean(axis=1).fillna(0)
    return (1 + pd.DataFrame(out)).cumprod()


month_end = pd.Series(cal, index=cal).groupby([cal.year, cal.month]).last().values
SI = {}


def run(start, end, lb=6, skip=0, K=3, Mn=5, expo=1.0, min_turn=1e9, stock_turn=3e9, cost=0.0, rate=0.028, pick='turn', regime=None, daily_regime=False, min_names=3):
    if min_turn not in SI:
        SI[min_turn] = sector_index(min_turn)
    si = SI[min_turn]
    days = cal[(cal >= start) & (cal <= end)]
    rebal = set(d for d in month_end if d >= pd.Timestamp(start) - pd.Timedelta(days=40) and d <= pd.Timestamp(end))
    Cv = Cf; cash = 1.0; sh = {}; pending = None
    navs = []; grosses = []; hold_log = []
    first = True
    pos = {d: i for i, d in enumerate(cal)}
    for d in days:
        i = pos[d]
        px = Cv.iloc[i]
        if cash < 0:
            cash -= -cash * rate / 245
        if pending is not None:  # 寄付で入れ替え
            op = O.iloc[i].fillna(px)
            nav = cash + sum(q * op[c] for c, q in sh.items())
            tgt = {c: expo * nav / len(pending) for c in pending} if pending else {}
            for c in set(sh) | set(tgt):
                cur = sh.get(c, 0) * op[c]
                diff = tgt.get(c, 0) - cur
                if abs(diff) < 1e-12 or np.isnan(op[c]):
                    continue
                cash -= diff + abs(diff) * cost
                sh[c] = sh.get(c, 0) + diff / op[c]
                if tgt.get(c, 0) == 0:
                    del sh[c]
            pending = None
        mv = sum(q * px[c] for c, q in sh.items())
        nav = cash + mv
        navs.append(nav); grosses.append(mv / nav)
        bad = False
        if regime is not None:
            kind, n = regime
            tp = TPX.loc[:d]
            if kind == 'ma':
                bad = tp.iloc[-1] < tp.iloc[-n:].mean()
            else:
                bad = tp.iloc[-1] < tp.iloc[-n]
        if daily_regime and bad and sh and pending is None:
            pending = []
            continue
        if d in rebal or (first and d >= days[0]):
            if bad:
                pending = []; first = False; hold_log.append((d, [])); continue
            first = False
            j = si.index.get_loc(d)
            mom = si.iloc[j - skip * 21] / si.iloc[j - lb * 21] - 1
            picks = []; top = []
            for s in mom.sort_values(ascending=False).index:
                if len(top) >= K:
                    break
                m = (secarr == s)
                t = turn20.iloc[i, m]
                t = t[t >= stock_turn]
                if len(t) < min_names:
                    continue
                top.append(s)
                if pick == 'mom':
                    r = (Cf.iloc[i][t.index] / Cf.iloc[i - lb * 21][t.index] - 1)
                    picks += list(r.sort_values(ascending=False).index[:Mn])
                else:
                    picks += list(t.sort_values(ascending=False).index[:Mn])
            pending = picks
            hold_log.append((d, top))
    return pd.Series(navs, days), pd.Series(grosses, days), hold_log
