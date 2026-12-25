# -*- coding: utf-8 -*-
"""直近1年高値から半値になった株が、その後戻ったかの集計(2026-12-25)。
本人が決めた: 終値が過去250営業日の最高終値の半分以下に初めてなった日 / 全銘柄を規模別 / 3段階の戻り。売買の話は不要。
AIが決めた: 20日平均売買代金1億円以上 / 元の高値を回復するか250営業日経つまで同じ銘柄は数えない / 起点は半値になった日の終値 /
  前250日に1日-45%超か+100%超、後ろに+100%超か-60%超の動き(分割の未調整など)がある件は除外。
今も上場している銘柄だけ(生き残りバイアス)。"""
import sys, pickle, json
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "kensho_ma25bounce"))
import ma25bounce as M
C, H, L, V = M.build_panel()
EXT = "ext" in sys.argv   # 一覧用: 2026-12以降の日足を cache_period/bars.json から継ぎ足す(集計は11/30まで)
if EXT:
    B = json.load(open(ROOT / "cache_period/bars.json", encoding="utf8")); l = C.index[-1]; ls = str(l.date()); add, addv, nb = {}, {}, 0
    for c in C.columns:
        b = {x[0]: x for x in B.get(c, []) if len(x) >= 3 and x[1]}
        if ls not in b or not (C[c].iloc[-1] > 0): nb += 1; continue
        f = C[c].iloc[-1] / b[ls][1]     # 11/30の終値を揃える(その後の分割の調整差を吸収)
        add[c] = {pd.Timestamp(d): x[1] * f for d, x in b.items() if d > ls}; addv[c] = {pd.Timestamp(d): (x[2] or 0) / f for d, x in b.items() if d > ls}
    C = pd.concat([C, pd.DataFrame(add).sort_index().reindex(columns=C.columns)]); V = pd.concat([V, pd.DataFrame(addv).sort_index().reindex(columns=V.columns)])
    print("継ぎ足し後", C.shape, C.index[-1].date(), "継ぎ足せない", nb)
S = M.shares_panel(C)
idx = C.index
Cf = C.ffill()
Ca = Cf.values
tv = (C * V).rolling(20, min_periods=15).mean().values
cap = (Cf * S).values
hi = Cf.rolling(250, min_periods=250).max().values
ret = Ca[1:] / Ca[:-1] - 1
ret = np.vstack([np.full(Ca.shape[1], np.nan), ret])
tpx, nk = M.bench_series()
a, b = tpx.reindex(idx).ffill(), nk.reindex(idx).ffill()
def bench(i, j):
    x = a if idx[i] >= pd.Timestamp("2008-01-04") and not np.isnan(a.iloc[i]) else b
    return x.iloc[j] / x.iloc[i] - 1
bdd = (b / b.rolling(250, min_periods=100).max() - 1).values
HOR = [125, 250, 500, 750, 1250]
N = len(idx); ev = []; nglitch = 0
for k in range(Ca.shape[1]):
    c = Ca[:, k]; h = hi[:, k]; i = 250; blocked = -1; tgt = None
    below = c <= 0.5 * h
    while i < N:
        if not (below[i] and not below[i - 1]) or not (tv[i, k] >= 1e8):
            i += 1; continue
        w = c[i - 249:i + 1]; j0 = i - 249 + (249 - int(np.argmax(w[::-1])))
        r = ret[:, k]
        if np.nanmin(r[i - 249:i + 1]) < -.45 or np.nanmax(r[i - 249:i + 1]) > 1.0:
            nglitch += 1; i += 1; continue
        fut = c[i:]; rf = r[i + 1:]
        bad = np.where((rf > 1.0) | (rf < -.6))[0]
        end = i + (bad[0] if len(bad) else N)      # 異常な飛びの手前まで使う
        hv = c[j0]; e = dict(c=C.columns[k], d=str(idx[i].date()), i=i, hd=str(idx[j0].date()), days=i - j0, hv=hv, p=c[i],
            cap=cap[i, k] / 1e8, tv=tv[i, k] / 1e8, run=hv / np.nanmin(c[max(0, j0 - 250):j0 + 1]) , bdd=bdd[i], bad=bool(len(bad)))
        rec = np.where(fut >= hv)[0]; hr = np.where(fut >= (hv + c[i]) / 2)[0]; dn = np.where(fut <= c[i] / 2)[0]
        e["t_full"] = int(rec[0]) if len(rec) else None
        e["t_half"] = int(hr[0]) if len(hr) else None
        e["t_down"] = int(dn[0]) if len(dn) else None
        for q in HOR:
            if i + q < N and i + q <= end:
                e[f"r{q}"] = c[i + q] / c[i] - 1; e[f"x{q}"] = e[f"r{q}"] - bench(i, i + q)
                e[f"min{q}"] = fut[:q + 1].min() / c[i] - 1
        ev.append(e)
        i += min(250, max(1, len(fut) if not len(rec) else int(rec[0])))
E_ = pd.DataFrame(ev)
# 対照: 同じ日に、1年高値から-30%以内で売買代金1億円以上の株の騰落率の中央値
dd = Ca / hi
for q in HOR:
    m = {}
    for i in E_.i.unique():
        if i + q < N:
            ok = (dd[i] > .7) & (tv[i] >= 1e8)
            m[i] = np.nanmedian(Ca[i + q, ok] / Ca[i, ok] - 1) if ok.sum() >= 20 else np.nan
    E_[f"c{q}"] = E_.i.map(m)
E_["n_after"] = N - 1 - E_.i
E_.to_pickle(ROOT / "cache_period" / ("half_events_ext.pkl" if EXT else "half_events.pkl"))
print("events", len(E_), "glitch", nglitch, "future-bad", E_.bad.sum(), "stocks", E_.c.nunique(), E_.d.min(), E_.d.max())
