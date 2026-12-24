# C案: 優良株の逆張り(値動きだけで「優良」を近似する)
import numpy as np, pandas as pd, sys
sys.path.insert(0, '/tmp/claude-0/s/055070867326/scratchpad/ath')
import bt
C, H, Cf, cal, TPX = bt.C, bt.H, bt.Cf, bt.cal, bt.TPX
stocks = bt.stocks
turn20 = bt.turn20
hist = bt.hist
ret1 = (C / Cf.shift(1) - 1)
MA = {n: Cf.rolling(n, min_periods=int(n * .8)).mean() for n in (25, 50, 75, 200)}
HI250 = Cf.rolling(250, min_periods=200).max()
R750 = Cf / Cf.shift(750) - 1      # 3年騰落率
VOL60 = ret1.rolling(60, min_periods=40).std()
RSI14 = None


def rsi(n=14):
    d = Cf.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


def quality(min_turn=5e9, min_r750=0.0, above200=True, max_vol=None):
    q = (turn20 >= min_turn) & (hist >= 750) & (R750 > min_r750)
    if above200:
        q &= MA[200].shift(0) > MA[200].shift(20)   # 200日線が上向き
    if max_vol is not None:
        q &= VOL60 <= max_vol
    return q


def entry(kind='ma25', d=0.10):
    if kind == 'ma25':
        return C <= MA[25] * (1 - d)
    if kind == 'hi':
        return C <= HI250 * (1 - d)
    if kind == 'drop5':
        return (C / Cf.shift(5) - 1) <= -d
    if kind == 'rsi':
        return rsi() <= d


def run(start, end, sig, unit=0.05, cap=1.30, exit_kind='ma25', tp=0.10, max_hold=60, stop=None,
        rate=0.028, cost=0.0, regime=None, allow_add=False, base=False, base_cap=1.0, fifo=False, protect=0, x=0.0, sig2=None, unit2=None):
    ti = cal.get_indexer(cal[(cal >= start) & (cal <= end)])
    Cv = Cf.values; Craw = C.values; Sv = sig.values; Tv = turn20.values
    M25 = MA[25].values
    Tp = TPX.values
    Hv = HI250.values
    TDD = (TPX / TPX.rolling(250, min_periods=200).max() - 1).values
    STOCKW.clear(); MAINT.clear()
    cash = 1.0; pos = {}; tq = 0.0  # j -> [shares, entry_px, entry_t, cost]
    navs = []; gr = []; trades = []
    for t in ti:
        px = Cv[t]
        if cash < 0:
            cash -= -cash * rate / 245
        if base:  # TOPIXを一旦現金に戻す(手数料0)
            cash += tq * Tp[t]; tq = 0.0
        # 売り
        for j in list(pos):
            if np.isnan(Craw[t, j]):
                continue
            q, ep, et, cb = pos[j][:4]
            r = px[j] / ep - 1
            out = False
            if len(pos[j]) > 4 and pos[j][4] == 2:   # 決算で買った分（sig2）：次の決算の前日（EXITMASK）か max_hold で売る
                if (EXITMASK is not None and EXITMASK[t, j]) or t - et >= 90:
                    cash += q * px[j] * (1 - cost)
                    trades.append((stocks[j], cal[et], cal[t], q * px[j] * (1 - cost) / cb - 1))
                    del pos[j]
                continue
            if exit_kind == 'ma25' and px[j] >= M25[t, j]:
                out = True
            if exit_kind == 'tp' and r >= tp:
                out = True
            # C-2用（本人の依頼 2026-12-23）
            if exit_kind == 'tpxrec' and TDD[t] >= -x:              # TOPIXが250日高値から-x以内に戻ったら全部売る
                out = True
            if exit_kind == 'hi' and px[j] >= Hv[et, j] * (1 - x):    # 買った日の250日高値の(1-x)まで戻ったら売る
                out = True
            if exit_kind == 'rel' and (px[j] / ep) - (Tp[t] / Tp[et]) <= -x:   # 買ってからTOPIXにxポイント負けたら売る
                out = True
            if exit_kind == 'mask' and EXITMASK is not None and EXITMASK[t, j]:   # 決算用：次の決算の前日など
                out = True
            if t - et >= max_hold:
                out = True
            if stop is not None and r <= -stop:
                out = True
            if out:
                cash += q * px[j] * (1 - cost)
                trades.append((stocks[j], cal[et], cal[t], q * px[j] * (1 - cost) / cb - 1))
                del pos[j]
        mv = sum(v[0] * px[j] for j, v in pos.items()); nav = cash + mv
        cand = np.nonzero(Sv[t])[0]
        if regime is not None and bt.REG[regime][t]:
            cand = []
        cand = sorted([j for j in cand if (j not in pos or allow_add)], key=lambda j: -Tv[t, j])
        if sig2 is not None:
            c2 = [j for j in np.nonzero(sig2.values[t])[0] if j not in pos and not np.isnan(Craw[t, j])]
            for j in sorted(c2, key=lambda j: -Tv[t, j]):
                amt = min((unit2 or unit) * nav, cap * nav - mv)
                if amt <= 0:
                    break
                pos[j] = [amt / px[j], px[j], t, amt * (1 + cost), 2]
                cash -= amt * (1 + cost); mv += amt
        for j in cand:
            if fifo and cap * nav - mv < unit * nav:
                # 枠が足りなければ、古く買ったものから売って空ける（protect営業日以内に買ったものは売らない）
                for k in sorted(pos, key=lambda k: pos[k][2]):
                    if cap * nav - mv >= unit * nav - 1e-12:
                        break
                    if k == j or np.isnan(Craw[t, k]) or t - pos[k][2] < protect:
                        continue
                    q, ep, et, cb = pos.pop(k)[:4]
                    cash += q * px[k] * (1 - cost); mv -= q * px[k]
                    trades.append((stocks[k], cal[et], cal[t], q * px[k] * (1 - cost) / cb - 1))
            amt = min(unit * nav, cap * nav - mv)
            if amt <= 0:
                break
            if j in pos:
                pos[j][0] += amt / px[j]; pos[j][3] += amt * (1 + cost)
            else:
                pos[j] = [amt / px[j], px[j], t, amt * (1 + cost)]
            cash -= amt * (1 + cost); mv += amt
        mv = sum(v[0] * px[j] for j, v in pos.items()); nav = cash + mv
        STOCKW.append(mv / nav if nav > 0 else np.nan)
        if bt.POSW is not None:
            bt.POSW.append((cal[t], {stocks[j]: v[0] * px[j] / nav for j, v in pos.items()}))
        if base:
            b = max(0.0, base_cap * nav - mv)
            tq = b / Tp[t]; cash -= b; mv += b
        # 委託保証金維持率（厳しめ）：全部を信用で建てたとみなし、含み益は入れず含み損だけ引く
        #   (nav - 含み益の合計) / 建てた金額の合計。TOPIXは毎日入れ直すので建て値=時価。
        ent = sum(v[3] for v in pos.values()) + tq * Tp[t]
        gain = sum(max(0.0, v[0] * px[j] - v[3]) for j, v in pos.items())
        MAINT.append(((nav - gain) / ent if ent > 0 else np.nan, mv / nav if nav > 0 else np.nan))
        navs.append(nav); gr.append(mv / nav)
    idx = cal[ti]
    return pd.Series(navs, idx), pd.Series(gr, idx), trades


STOCKW = []
MAINT = []
EXITMASK = None


def measure_from_start(nav, gross):
    w = nav
    tp = TPX[w.index[0]:w.index[-1]]; nk = bt.N225[w.index[0]:w.index[-1]]
    return dict(start=str(w.index[0].date()), ret=w.iloc[-1] / w.iloc[0] - 1, mdd=(w / w.cummax() - 1).min(),
                tpx=tp.iloc[-1] / tp.iloc[0] - 1, n225=nk.iloc[-1] / nk.iloc[0] - 1, expo=gross.mean())
