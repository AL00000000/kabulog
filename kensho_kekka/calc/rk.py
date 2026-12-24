"""汎用：毎回の目標の持ち方（銘柄→総資産に対する割合、'TPX'はTOPIX）から、資産の推移を作る。
- 持ち方は決めた日の終値で入れ替える（lag=1なら翌日の終値）。入れ替えの間は値動きなりに持つ（毎日はそろえ直さない）。
- 合計が100%を超えた分は信用（金利 年2.8%）。手数料0。
- 16起点は、通しの資産をその起点で切って測る（持ち方が過去に依存しないので、新しく始めたのとほぼ同じ）。"""
import numpy as np, pandas as pd, bt
from common import ST
cal = bt.cal; Cf = bt.Cf; TPX = bt.TPX
R = Cf.pct_change().fillna(0.0).values.copy()          # 銘柄の日次騰落（データのない日は0）
R[R > 4] = 0.0                                     # 1日で5倍超はデータの誤り（3676・2997の2026年12月など）として0にする
RT = TPX.pct_change().fillna(0.0).values
SIDX = {c: i for i, c in enumerate(bt.stocks)}

def run(targets, rate=0.028, lag=0):
    """targets: {日付(Timestamp): {銘柄コード or 'TPX': 割合}} 。日付は営業日。"""
    days = sorted(targets); pos = cal.get_indexer(days)
    nav = np.full(len(cal), np.nan); gross = np.full(len(cal), np.nan)
    first = pos[0] + lag
    nav[first] = 1.0; gross[first] = 0.0
    cur = {}; v = 1.0; cash = 1.0
    ti = {p + lag: targets[d] for p, d in zip(pos, days)}
    for t in range(first, len(cal)):
        if t > first:
            mv = 0.0
            for k in list(cur):
                cur[k] *= 1 + (RT[t] if k == 'TPX' else R[t, SIDX[k]])
                mv += cur[k]
            if cash < 0: cash -= -cash * rate / 245
            v = cash + mv
            nav[t] = v
        if t in ti:
            tg = ti[t]
            cur = {k: w * v for k, w in tg.items() if w > 0}
            cash = v - sum(cur.values())
        g = sum(cur.values()) / v if v > 0 else np.nan
        gross[t] = g
        if bt.POSW is not None and v > 0:
            bt.POSW.append((cal[t], {k: w / v for k, w in cur.items() if k != 'TPX'}))
        if v <= 0: break
    s = pd.Series(nav, cal).dropna(); return s, pd.Series(gross, cal).reindex(s.index)

def evaluate(label, nav, gross=None, quiet=False):
    tp = TPX.reindex(nav.index).ffill(); nk = bt.N225.reindex(nav.index).ffill()
    d = []; dn = []; mdd = []; rets = []
    for y, s, e in ST:
        w = nav[s:e]
        if len(w) < 200: d.append(np.nan); dn.append(np.nan); mdd.append(np.nan); rets.append(np.nan); continue
        r = w.iloc[-1] / w.iloc[0] - 1; t = tp[s:e]; n = nk[s:e]
        d.append(r - (t.iloc[-1] / t.iloc[0] - 1)); dn.append(r - (n.iloc[-1] / n.iloc[0] - 1)); mdd.append((w / w.cummax() - 1).min()); rets.append(r)
    d = np.array(d); dn = np.array(dn)
    w = nav['2010-01-01':]; full = w.iloc[-1] / w.iloc[0] - 1; tfull = tp[w.index[0]:].iloc[-1] / tp[w.index[0]:].iloc[0] - 1
    ok = ~np.isnan(d)
    res = dict(label=label, avg=float(np.nanmean(d)), win=int((d[ok] > 0).sum()), n=int(ok.sum()), worst=float(np.nanmin(d)), a10=float(np.nanmean(d[:10])), a20=float(np.nanmean(d[10:])),
               vsn=float(np.nanmean(dn)), mdd=float(np.nanmin(mdd)), full=float(full), tfull=float(tfull), expo=float(gross.mean()) if gross is not None else None, d=[None if np.isnan(x) else float(x) for x in d])
    if not quiet:
        print(f"{label:46s} 全体{res['avg']*100:+6.1f}({res['win']}/{res['n']}) 10s{res['a10']*100:+6.1f} 20s{res['a20']*100:+6.1f} 最悪{res['worst']*100:+6.1f} MDD{res['mdd']*100:4.0f} 通し{full*100:+6.0f}%(TOPIX{tfull*100:+.0f})"
              + (f" 平均建て{res['expo']*100:.0f}%" if gross is not None else ''), flush=True)
    return res

def rebal_dates(freq='M'):
    """各月（'M'）・各週（'W'）・毎日（'D'）の最後の営業日。"""
    s = pd.Series(cal, cal)
    if freq == 'D': return list(cal)
    k = {'M': [cal.year, cal.month], 'W': [cal.isocalendar().year.values, cal.isocalendar().week.values]}[freq]
    return list(s.groupby(k).last().sort_values())
