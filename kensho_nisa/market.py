# -*- coding: utf-8 -*-
"""市場全体の年末の動き: 最速日E前後の全銘柄/大型/小型の平均騰落、売買代金の普段比、値動きの感応度"""
import sys
import numpy as np, pandas as pd
import analyze as A
sys.stdout.reconfigure(encoding="utf8")
C, Cf, V, days = A.C, A.Cf, A.V, A.days
R = Cf.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan)
TV = C * V
eras = {"2004-12": range(2004, 2013), "2013-18": range(2013, 2019), "2019-22": range(2019, 2023), "2023-25": range(2023, 2026)}
rows = []
for y in range(2004, 2026):
    e = A.E(y); f = A.feats(e); big = f.ok & (f.cap >= 1000); sm = f.ok & (f.cap < 300) & f.tv.between(.05, 2)
    base = slice(e - 70, e - 10)
    b = {n: TV.iloc[base].loc[:, m].sum(axis=1).median() for n, m in (("大", big), ("小", sm))}
    ill = {n: (R.iloc[base].loc[:, m].abs().median(axis=1) / (TV.iloc[base].loc[:, m].sum(axis=1) / b[n])).median() for n, m in (("大", big), ("小", sm))}
    for d in range(-5, 4):
        r = R.iloc[e + d]; q = {"y": y, "d": d, "全": A.w(r[f.ok]), "大": A.w(r[big]), "小": A.w(r[sm])}
        for n, m in (("大", big), ("小", sm)):
            t = TV.iloc[e + d][m].sum() / b[n]
            q["代金" + n] = t; q["感応" + n] = r[m].abs().median() / t / ill[n]
        rows.append(q)
T = pd.DataFrame(rows)
for n, ys in eras.items():
    g = T[T.y.isin(list(ys))]
    print("\n", n); print(g.groupby("d")[["全", "大", "小", "代金大", "代金小", "感応大", "感応小"]].mean().round(2).T.to_string())
x = T[T.d == 0].set_index("y")
print("\n最速日 年別"); print(x[["全", "大", "小", "代金大", "代金小", "感応大", "感応小"]].round(2).T.to_string())
allm = pd.Series({days[i]: A.w(R.iloc[i][C.iloc[i].notna()]) for i in range(300, len(days))})
ed = [days[A.E(y)] for y in range(2004, 2026)]
o = allm.drop([d for d in ed if d in allm.index])
print("\n普段の日: 平均%.2f 標準偏差%.2f 上昇日%.0f%%" % (o.mean(), o.std(), (o > 0).mean() * 100))
for n, ys in eras.items():
    v = x.loc[list(ys), "全"]; print(n, "最速日 平均%.2f 上昇%d/%d t(普段との差)=%.1f" % (v.mean(), (v > 0).sum(), len(v), (v.mean() - o.mean()) / (o.std() / np.sqrt(len(v)))))
