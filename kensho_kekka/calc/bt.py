# A案: 上場来高値(ザラ場高値)更新の日に終値で1%ずつ買い、抜けた水準を終値で割った日を数えて1/3→1/2→全部と売る
import pickle, numpy as np, pandas as pd, json, sys
D = '/tmp/claude-0/s/055070867326/scratchpad/ath/data'
M = pickle.load(open(f'{D}/mat.pkl', 'rb'))
F = M['f']; N225 = M['n225']
C = F['c']; H = F['h']; V = F['v']
_t = C['1306'].ffill(); _t[_t.index < '2015-01-05'] *= 0.1; _med = _t.rolling(21, center=True, min_periods=5).median()
TPX = _t.where((_t / _med).between(0.6, 1.6)).ffill()
stocks = [c for c in C.columns if c != '1306']
C = C[stocks]; H = H[stocks]; V = V[stocks]
cal = C.index
Cf = C.ffill()
hist = C.notna().cumsum()
prevATH = H.fillna(0).cummax().shift(1)
prevC = Cf.shift(1)
_cm = H.fillna(0).cummax()
_isnew = (_cm > _cm.shift(1)).values
_age = np.zeros(_isnew.shape); _last = np.full(_isnew.shape[1], -10**6)
for _t in range(_isnew.shape[0]):
    _age[_t] = _t - _last
    _last = np.where(_isnew[_t], _t, _last)
ATH_AGE = pd.DataFrame(_age, index=cal, columns=C.columns)  # その日より前に最後に上場来高値を付けてからの営業日数
turn20 = (C * V).rolling(20, min_periods=10).mean().shift(1)


def make_signal(min_turn=1e8, min_hist=250, by='high', mom=None, mom_n=120):
    s = ((H if by == 'high' else C) > prevATH) & (hist >= min_hist) & C.notna() & (turn20 >= min_turn) & (H < prevC * 1.5)
    if mom is not None:
        s = s & (C / Cf.shift(mom_n) - 1 >= mom)
    return s


def run(start, end, sig, unit=0.01, cap=1.30, per_cap=0.50, cost=0.0, rate=0.028,
        prio='held', n_cut=3, relevel=True, add_only_gain=False, rotate=False, new_sig=None, max_names=999, ma_n=50, regime=None, news=None, xmask=None, xfrac=1.0, cut_mode='level', trail=0.15, trace=False):
    cols = np.array(stocks)
    ti = cal.get_indexer(cal[(cal >= start) & (cal <= end)])
    Cv = Cf.values; Hv = H.values; Pv = prevATH.values; Tv = turn20.values; Sv = sig.values
    Craw = C.values
    ep_idx.clear()
    if trace: TRACE_NAV.clear(); TRACE_POS.clear()
    cash = 1.0; sh = {}; L = {}; cnt = {}; peak = {}
    pnl = {}; cost_basis = {}; eps = []  # episodes
    nav_l = []; gross_l = []
    for t in ti:
        px = Cv[t]
        # 金利(前日の借入に対して)
        mv = sum(sh[j] * px[j] for j in sh)
        if cash < 0:
            cash -= -cash * rate / 245
        nav = cash + mv
        # 売り
        today = set(np.nonzero(Sv[t])[0])
        if regime is not None and REG[regime][t]:
            today = set()
        for j in list(sh):
            if j in today or np.isnan(Craw[t, j]):
                continue
            peak[j] = max(peak[j], px[j])
            if xmask is not None and xmask[t, j]:
                q = sh[j] * xfrac
                g = q * px[j] * (1 - cost) - cost_basis[j] * xfrac
                cash += q * px[j] * (1 - cost); pnl[j] = pnl.get(j, 0) + g; eps[ep_idx[j]][2] += g
                cost_basis[j] *= (1 - xfrac); sh[j] -= q
                if xfrac >= 1.0:
                    eps[ep_idx[j]][3] = cal[t]; del sh[j], L[j], cnt[j], peak[j], cost_basis[j]
                    continue
            if news is not None:
                gp = GAPOPEN[news][t, j]
                if not np.isnan(gp) and px[j] < gp and Craw[t, j] == Craw[t, j]:
                    q = sh[j] * NEWS_FRAC[news]
                    g = q * px[j] * (1 - cost) - cost_basis[j] * NEWS_FRAC[news]
                    cash += q * px[j] * (1 - cost); pnl[j] = pnl.get(j, 0) + g; eps[ep_idx[j]][2] += g
                    cost_basis[j] *= (1 - NEWS_FRAC[news]); sh[j] -= q
                    if NEWS_FRAC[news] >= 1.0:
                        eps[ep_idx[j]][3] = cal[t]; del sh[j], L[j], cnt[j], peak[j], cost_basis[j]
                        continue
                    GAPOPEN[news][t:t + 30, j] = np.nan  # 同じ窓では1回だけ
            if cut_mode == 'level':
                hit = px[j] < L[j]
            elif cut_mode == 'ma':
                hit = px[j] < MA[ma_n][t, j]
            elif cut_mode == 'trail_ma':
                hit = px[j] < peak[j] * (1 - trail) or px[j] < MA[ma_n][t, j]
            else:
                hit = px[j] < peak[j] * (1 - trail)
            if hit:
                cnt[j] += 1
                frac = 1.0 if cnt[j] >= n_cut else 1.0 / (n_cut - cnt[j] + 1)
                q = sh[j] * frac
                cash += q * px[j] * (1 - cost)
                g = q * px[j] * (1 - cost) - cost_basis[j] * frac
                pnl[j] = pnl.get(j, 0) + g; eps[ep_idx[j]][2] += g
                cost_basis[j] *= (1 - frac)
                sh[j] -= q
                if frac >= 1.0:
                    eps[ep_idx[j]][3] = cal[t]
                    del sh[j], L[j], cnt[j], peak[j], cost_basis[j]
        # 買い
        mv = sum(sh[j] * px[j] for j in sh)
        nav = cash + mv
        if today:
            held = [j for j in today if j in sh]
            new = [j for j in today if j not in sh and (new_sig is None or new_sig[t, j])]
            key = lambda j: -Tv[t, j]
            if prio == 'held':
                order = sorted(held, key=key) + sorted(new, key=key)
            elif prio == 'new':
                order = sorted(new, key=key) + sorted(held, key=key)
            else:
                order = sorted(today, key=key)
            for j in order:
                if j in sh:  # 新高値で数え直し
                    cnt[j] = 0; L[j] = Pv[t, j] if relevel else L[j]; peak[j] = max(peak[j], px[j])
                amt = unit * nav
                room = cap * nav - mv
                if room < amt * 0.999 and rotate:
                    cands = [k for k in sh if k not in today and not np.isnan(Craw[t, k])]
                    if cands:
                        k = min(cands, key=lambda k: sh[k] * px[k] / cost_basis[k] if cost_basis[k] > 0 else 9)
                        if sh[k] * px[k] < cost_basis[k] * (1 if rotate is True else rotate):
                            g = sh[k] * px[k] * (1 - cost) - cost_basis[k]
                            cash += sh[k] * px[k] * (1 - cost); mv -= sh[k] * px[k]
                            pnl[k] = pnl.get(k, 0) + g; eps[ep_idx[k]][2] += g; eps[ep_idx[k]][3] = cal[t]
                            del sh[k], L[k], cnt[k], peak[k], cost_basis[k]
                            nav = cash + mv
                            room = cap * nav - mv
                if room <= 0:
                    continue
                cur = sh.get(j, 0) * px[j]
                if add_only_gain and j in sh and cur < cost_basis[j]:
                    continue
                amt = min(amt, room, per_cap * nav - cur)
                if amt <= 0:
                    continue
                if j not in sh and len(sh) >= max_names:
                    continue
                if j not in sh:
                    sh[j] = 0; L[j] = Pv[t, j]; cnt[j] = 0; peak[j] = px[j]; cost_basis[j] = 0
                    ep_idx[j] = len(eps); eps.append([cols[j], cal[t], 0, None])
                sh[j] += amt / px[j]
                cash -= amt * (1 + cost)
                cost_basis[j] += amt * (1 + cost)
                mv += amt
        mv = sum(sh[j] * px[j] for j in sh)
        nav = cash + mv
        nav_l.append(nav); gross_l.append(mv / nav if nav > 0 else np.nan)
        if POSW is not None:
            POSW.append((cal[t], {cols[j]: sh[j] * px[j] / nav for j in sh}))
        if trace:
            TRACE_NAV.append((cal[t], nav, mv, cash))
            for j in sh:
                if sh[j] > 0: TRACE_POS.append((cal[t], cols[j], sh[j], px[j], sh[j] * px[j]))
    # 期末に残った分は時価で評価
    for j in sh:
        g = sh[j] * Cv[ti[-1], j] - cost_basis[j]
        pnl[j] = pnl.get(j, 0) + g; eps[ep_idx[j]][2] += g
    idx = cal[ti]
    return pd.Series(nav_l, idx), pd.Series(gross_l, idx), pnl, eps


ep_idx = {}
TRACE_NAV = []; TRACE_POS = []
POSW = None


def measure(nav, gross, thr=0.70):
    ok = gross[gross >= thr]
    if ok.empty:
        return None
    s = ok.index[0]
    w = nav[s:]
    r = w.iloc[-1] / w.iloc[0] - 1
    mdd = (w / w.cummax() - 1).min()
    tp = TPX[s:w.index[-1]]; nk = N225[s:w.index[-1]]
    return dict(start=str(s.date()), end=str(w.index[-1].date()), ret=r, mdd=mdd,
                tpx=tp.iloc[-1] / tp.iloc[0] - 1, n225=nk.iloc[-1] / nk.iloc[0] - 1,
                tpx_mdd=(tp / tp.cummax() - 1).min(),
                expo=gross[s:].mean(), expo_min=gross[s:].min(), expo_max=gross[s:].max())

MA = {n: Cf.rolling(n, min_periods=int(n * 0.8)).mean().values for n in (25, 50, 75, 100, 200)}
REG = {}
for n in (100, 200):
    REG[('ma', n)] = (TPX < TPX.rolling(n).mean()).values

O = F['o'][stocks]
GAPOPEN = {}; NEWS_FRAC = {}
def make_news(gap=0.05, n=10, frac=1.0):
    key = (gap, n, frac)
    isgap = (O / prevC - 1 >= gap) & O.notna()
    gp = O.where(isgap).ffill(limit=n)
    GAPOPEN[key] = gp.values.copy(); NEWS_FRAC[key] = frac
    return key


def make_news_mask(mask, n=10, frac=1.0, tag='disc'):
    key = (tag, n, frac)
    gp = O.where(mask & O.notna()).ffill(limit=n)
    GAPOPEN[key] = gp.values.copy(); NEWS_FRAC[key] = frac
    return key
