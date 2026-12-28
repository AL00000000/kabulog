# -*- coding: utf-8 -*-
"""損出し最終日(最速日の前日)に終値+13%以上(ストップ高を含む)だったグロース株・上場1年以内の株の、翌日(最速日)の終値→終値"""
import sys, numpy as np, pandas as pd
sys.path.insert(0, r"C:\Users\yt\kabulog\kabutan-ranking\kensho_nisa")
import analyze as A
sys.stdout.reconfigure(encoding="utf8"); pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
C, H, Cf, days, P = A.C, A.H, A.Cf, A.days, A.P
print("panel", days[0].date(), "〜", days[-1].date(), C.shape)
first = C.apply(lambda s: s.first_valid_index())
G = pd.Series({c: P["mkt"].get(c) == "グロース" for c in C.columns})
BR = [(100, 30), (200, 50), (500, 80), (700, 100), (1000, 150), (1500, 300), (2000, 400), (3000, 500), (5000, 700), (7000, 1000),
      (10000, 1500), (15000, 3000), (20000, 4000), (30000, 5000), (50000, 7000), (70000, 10000), (100000, 15000), (1e12, 30000)]
lim = lambda p: next(v for b, v in BR if p < b)
R = (C / C.shift() - 1).replace([np.inf, -np.inf], np.nan)


def pick(i):
    """i日の終値+13%以上で、グロースか上場1年以内(初日は除く)"""
    r = R.iloc[i]; ok = r >= 0.13
    young = (first < days[i]) & (first >= days[i] - pd.Timedelta(days=365))
    m = ok & (G | young) & C.iloc[i + 1].notna()
    out = []
    for c in m[m].index:
        pc = C.iloc[i - 1][c]
        sh = abs(C.iloc[i][c] - H.iloc[i][c]) < 1e-9 and r[c] >= lim(pc) / pc - 0.005   # 終値=高値かつ値幅制限の上限付近
        out.append(dict(code=c, mkt=P["mkt"].get(c), young=bool(young[c]), d0=round(r[c] * 100, 1), stop=sh,
                        nxt=round((C.iloc[i + 1][c] / C.iloc[i][c] - 1) * 100, 2)))
    return pd.DataFrame(out)


rows = []
for y in range(2013, 2026):
    e = A.E(y); i = e - 1
    d = pick(i); d["year"] = y; d["date"] = days[i].date()
    allnext = A.w((Cf.iloc[e] / Cf.iloc[i] - 1).replace([np.inf, -np.inf], np.nan))
    d["all"] = round(allnext, 2)
    rows.append(d)
    print(y, days[i].date(), "→", days[e].date(), "n", len(d), "翌日平均", round(d.nxt.mean(), 2) if len(d) else None, "全銘柄平均", round(allnext, 2))
D = pd.concat(rows, ignore_index=True)
D.to_csv(r"C:\Users\yt\kabulog\kabutan-ranking\kensho_nisa\data\jump_lastday.csv", index=False, encoding="utf-8-sig")


def summ(x, label):
    if len(x) == 0: print(label, "n 0"); return
    print(f"{label}: n {len(x)}  平均 {x.mean():+.2f}%  中央値 {x.median():+.2f}%  上がった割合 {(x > 0).mean() * 100:.0f}%  最悪 {x.min():+.1f}%  最高 {x.max():+.1f}%")


print("\n■ 損出し最終日に+13%以上 → 翌日(最速日)の終値→終値")
summ(D.nxt, "全部")
summ(D[D.stop].nxt, "うち終値ストップ高")
summ(D[~D.stop].nxt, "うちストップ高でない+13%以上")
summ(D[D.young].nxt, "うち上場1年以内")
summ(D[(D.mkt == "グロース") & ~D.young].nxt, "うちグロースで上場1年超")
summ(D[D.year >= 2019].nxt, "2019年以降")
summ(D[D.year >= 2023].nxt, "2023年以降")
print("年ごとに1銘柄1票でなく1年1票(年平均の平均):", round(D.groupby("year").nxt.mean().mean(), 2))
print(D.groupby("year").agg(n=("nxt", "size"), 平均=("nxt", "mean"), 中央値=("nxt", "median"), 上昇=("nxt", lambda s: (s > 0).mean() * 100), 全銘柄=("all", "first")).round(2).to_string())

print("\n■ 比較：普段の日(2013〜2025の全営業日)に同じ条件で+13%以上 → 翌日の終値→終値")
base = []
idx = np.flatnonzero((days.year >= 2013) & (days.year <= 2025))
ev = {A.E(y) - 1 for y in range(2013, 2026)}
young_age = None
Rn = R.shift(-1)
for i in idx:
    if i in ev or i + 1 >= len(days): continue
    r = R.iloc[i]; m = (r >= 0.13) & C.iloc[i + 1].notna()
    if not m.any(): continue
    young = (first < days[i]) & (first >= days[i] - pd.Timedelta(days=365))
    m = m & (G | young)
    base.append(Rn.iloc[i][m])
B = pd.concat(base) * 100
summ(B, "普段の日")

