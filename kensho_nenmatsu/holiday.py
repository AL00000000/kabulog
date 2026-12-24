# -*- coding: utf-8 -*-
"""原因の切り分け: 年末以外で「海外だけ休み・東京は開いている」日に、大型株だけ値動きと商いが細るか。
比較は前後各10営業日(他の対象日を除く)の中央値=100。規模は前月末の時価総額順位。2003〜2026。"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar, GoodFriday, EasterMonday
sys.stdout.reconfigure(encoding="utf8"); pd.set_option("display.width", 200)
H = Path(__file__).resolve().parent
P = pd.read_pickle(H.parent / "kensho_nisa/data/panel.pkl"); h, l, c, v = P["h"], P["l"], P["c"], P["v"].fillna(0); days = c.index
ok = (v > 0) & (h >= l) & (l > 0); RG = (np.log(h / l) * 100).where(ok); TV = (c * v / 1e8).where(ok)
RT = (np.log(c / c.shift(1)).abs() * 100).where(ok & ok.shift(1, fill_value=False))
CAP = c.ffill(limit=5).mul(P["shares"], axis=1); T6 = TV.rolling(60, min_periods=40).median()
s, e = days[0], days[-1]
us = USFederalHolidayCalendar().holidays(s, e)
E = {"聖金曜日(米英独港休)": GoodFriday.dates(s, e), "イースター月曜(英独港休)": EasterMonday.dates(s, e),
     "米国祝日(1・2・5・7・9月)": [d for d in us if d.month in (1, 2, 5, 7, 9) and not (d.month == 1 and d.day <= 3)],
     "感謝祭と翌日": [d + pd.Timedelta(days=k) for d in us if d.month == 11 and d.weekday() == 3 and d.day >= 22 for k in (0, 1)]}
allx = {d for x in E.values() for d in x}
def one(d):
    i = days.get_loc(d); k = max(i - 11, 0)
    if i < 80 or i + 10 >= len(days): return None
    nb = [j for j in range(i - 10, i + 11) if j != i and days[j] not in allx and not (days[j].month == 12 and days[j].day >= 20) and not (days[j].month == 1 and days[j].day <= 7)]
    rk = CAP.iloc[k].rank(ascending=False); r = {}
    for g, m in (("大型", rk <= 100), ("小型", (rk > 1000) & (T6.iloc[k] >= .3))):
        q = m[m].index
        for n, X in (("値幅", RG), ("前日比", RT), ("代金", TV)):
            if n == "代金": r[g + n] = (X.iloc[i][q] / X.iloc[nb][q].median()).median() * 100
            else: r[g + n] = X.iloc[i][q].median() / X.iloc[nb][q].median(axis=1).mean() * 100
    return r
for n, ds in E.items():
    z = pd.DataFrame([r for d in ds if d in days for r in [one(d)] if r])
    t = lambda a: a.mean() / a.std() * len(a) ** .5
    print(f"\n{n} n={len(z)}"); print(z.median().round(0).to_dict())
    for m in ("値幅", "前日比", "代金"):
        x = np.log(z["大型" + m] / z["小型" + m].replace(0, np.nan)).replace([np.inf, -np.inf], np.nan).dropna()
        print(f"  {m}: 大型<100 {(z['大型'+m]<100).sum()}/{len(z)}, 大型<小型 {(x<0).sum()}/{len(x)}, 差のt={t(x):.1f}")
# 年ごと: 海外の減り方と大型の値幅の減り方
F = pd.read_csv(H / "data/foreign.csv", parse_dates=["start", "end"]); D = pd.read_csv(H / "data/price_daily.csv", parse_dates=["d"])
o = []
for r in F.itertuples():
    b = F[(F.end < r.start) & (F.end >= r.start - pd.Timedelta(days=60))]
    if len(b) < 6: continue
    i = (days >= r.start) & (days <= r.end); jb = (days >= b.start.min()) & (days <= b.end.max()); k = np.flatnonzero(i)[0] - 1
    rk = CAP.iloc[k].rank(ascending=False); L = rk[rk <= 100].index; S = rk[(rk > 1000) & (T6.iloc[k] >= .3)].index
    f = lambda X, q: np.log(X.loc[i, q].median(axis=1).mean() / X.loc[jb, q].median(axis=1).mean())
    o.append({"end": r.end, "f": np.log(r.海外 / r.n / (b.海外.sum() / b.n.sum())), "d": np.log((r.総計 - r.海外) / r.n / ((b.総計 - b.海外).sum() / b.n.sum())), "L": f(RG, L), "S": f(RG, S)})
o = pd.DataFrame(o).replace([np.inf, -np.inf], np.nan); print('除いた週', o[o.isna().any(axis=1)].end.dt.date.tolist()); o = o.dropna(); ye = ((o.end.dt.month == 12) & (o.end.dt.day >= 22)) | ((o.end.dt.month == 1) & (o.end.dt.day <= 4)); n = o[~ye]
print(f"\n週次 年末以外{len(n)}週 相関 海外×大型値幅 {n.f.corr(n.L):.2f} 国内×大型値幅 {n.d.corr(n.L):.2f} 海外×(大型-小型) {n.f.corr(n.L-n.S):.2f} 国内×(大型-小型) {n.d.corr(n.L-n.S):.2f}")
X = np.c_[np.ones(len(n)), n.f, n.d]
for nm, yv in (("大型値幅", n.L), ("大型-小型", n.L - n.S)):
    b, *_ = np.linalg.lstsq(X, yv, rcond=None); u = yv - X @ b; se = np.sqrt(np.diag(np.linalg.inv(X.T @ X)) * u.var())
    print(nm, "係数 海外/国内", b[1:].round(2), "t", (b / se)[1:].round(1))
q = n[n.f < -.15]; print("年末以外で海外が15%以上減った週", len(q), "値幅 大型/小型(%)", ((np.exp(q[["L", "S"]].median()) - 1) * 100).round(0).to_dict(), "| 年末", ye.sum(), ((np.exp(o[ye][["L", "S"]].median()) - 1) * 100).round(0).to_dict())
