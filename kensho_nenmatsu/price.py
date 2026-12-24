# -*- coding: utf-8 -*-
"""年末に大型株の値動きは重くなるか。2003〜2025年末(23回)。
規模は各年11月末の時価総額順位(現在の株数で概算)。大型=1〜100位, 中型=101〜500, 小型=1001位以下で60日中央売買代金3000万円以上。
普段=同じ年の10〜11月の日々の中央値の平均。区間は営業日で固定: 大納会をT0。
出力: data/price_daily.csv, data/price_yearend.csv"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf8"); pd.set_option("display.width", 220); pd.set_option("display.max_columns", 40)
H = Path(__file__).resolve().parent
P = pd.read_pickle(H.parent / "kensho_nisa/data/panel.pkl")
h, l, c, v = P["h"], P["l"], P["c"], P["v"].fillna(0); days = c.index
ok = (v > 0) & (h >= l) & (l > 0)
RG = (np.log(h / l) * 100).where(ok); RT = (np.log(c / c.shift(1)) * 100).where(ok & ok.shift(1, fill_value=False))
RT = RT.where(RT.abs() < 40); TV = (c * v / 1e8).where(ok)
CAP = c.ffill(limit=5).mul(P["shares"], axis=1); TV60 = TV.rolling(60, min_periods=40).median()
rec = []
for y in range(2003, 2026):
    i0 = np.flatnonzero(days.year == y)[-1]                  # 大納会
    k = np.flatnonzero((days.year == y) & (days.month == 11))[-1]
    rk = CAP.iloc[k].rank(ascending=False); t6 = TV60.iloc[k]
    b0_ = TV.iloc[(days >= f"{y}-10-01") & (days <= f"{y}-11-30")].median(); TR = TV.iloc[max(0, i0 - 70):i0 + 31].div(b0_.where(b0_ > 0)) * 100   # 銘柄ごとの倍率(異常な出来高に引っ張られない)
    grp = {"大型": rk <= 100, "中型": (rk > 100) & (rk <= 500), "小型": (rk > 1000) & (t6 >= .3)}
    a = np.flatnonzero((days >= f"{y}-10-01"))[0]
    for i in range(a, min(i0 + 31, len(days))):
        for g, m in grp.items():
            cs = m[m].index; r = RT.iloc[i][cs].dropna(); mk = r.mean()
            rec.append({"yr": y, "d": days[i], "T": i - i0, "nov": days[i] <= pd.Timestamp(f"{y}-11-30"), "g": g, "n": len(r),
                        "値幅": RG.iloc[i][cs].median(), "前日比": r.abs().median(), "個別": (r - mk).abs().median(),
                        "騰落": mk, "代金": TR.loc[days[i]][cs].median(),
                        "値幅2%未満%": (RG.iloc[i][cs].dropna() < 2).mean() * 100})
D = pd.DataFrame(rec); D.to_csv(H / "data/price_daily.csv", index=False, encoding="utf-8-sig")
def seg(t):
    if -19 <= t <= -10: return "a T-19〜-10"
    if -9 <= t <= -6: return "b T-9〜-6"
    if -5 <= t <= -2: return "c T-5〜-2"
    if -1 <= t <= 0: return "d 最終2日"
    if 1 <= t <= 5: return "e 年明け1-5"
    if 6 <= t <= 15: return "f 年明け6-15"
D["s"] = D["T"].map(seg); mets = ["値幅", "前日比", "個別", "代金"]
B = D[D.nov].groupby(["yr", "g"])[mets + ["値幅2%未満%"]].mean()
S = D[D.s.notna()].groupby(["yr", "g", "s"])[mets].mean()
R = S.div(B[mets].reindex(S.index.droplevel("s")).set_axis(S.index)) * 100
R["騰落計"] = D[D.s.notna()].groupby(["yr", "g", "s"])["騰落"].sum(); R["騰落1日"] = D[D.s.notna()].groupby(["yr", "g", "s"])["騰落"].mean()
R.to_csv(H / "data/price_yearend.csv", encoding="utf-8-sig"); R = R.reset_index()
print("普段(10〜11月)の実額 平均"); print(B.groupby("g").mean().round(2))
for nm, ys in (("2003-2025", range(2003, 2026)), ("2003-2014", range(2003, 2015)), ("2015-2025", range(2015, 2026)), ("2020-2025", range(2020, 2026))):
    z = R[R.yr.isin(ys)]
    print("\n==", nm, "10〜11月=100 の中央値");
    for m in mets: print(m); print(z.pivot_table(index="g", columns="s", values=m, aggfunc="median").loc[["大型", "中型", "小型"]].round(0))
    print("騰落計(平均)"); print(z.pivot_table(index="g", columns="s", values="騰落計", aggfunc="mean").loc[["大型", "中型", "小型"]].round(2))
print("\n大型: 100未満の年数 / 大型の比率<小型の比率 の年数 / 大型-小型 騰落計の平均・勝ち数・t")
for s in sorted(R.s.unique()):
    q = R[R.s == s].pivot(index="yr", columns="g"); o = [s]
    for m in ("値幅", "前日比", "個別", "代金"): o.append(f"{m} {(q[m]['大型']<100).sum()}/{(q[m]['大型']<q[m]['小型']).sum()}")
    x = q["騰落計"]["大型"] - q["騰落計"]["小型"]; o.append(f"差{x.mean():+.2f} 勝{(x>0).sum()}/{len(x)} t={x.mean()/x.std()*len(x)**.5:.1f}")
    a = q["騰落計"]["大型"]; o.append(f"大型{a.mean():+.2f} 勝{(a>0).sum()} t={a.mean()/a.std()*len(a)**.5:.1f}"); print(*o, sep=" | ")
print("\n年別 大型"); print(R[(R.g == "大型") & R.s.str.startswith(("c", "d", "e"))].pivot(index="yr", columns="s", values=["値幅", "前日比", "代金", "騰落計"]).round(1).to_string())
# 薄いと1円あたり動きやすくなるか: 値幅÷代金
R["値幅/代金"] = R["値幅"] / R["代金"] * 100
print("\n値幅÷代金"); print(R.pivot_table(index="g", columns="s", values="値幅/代金", aggfunc="median").round(0))
# 普段でも商いが同じくらい薄い日の大型株の値幅: 日々の代金比と値幅比の関係(10-11月)
L = D[(D.g == "大型")].merge(B.reset_index()[["yr", "g", "値幅", "代金"]], on=["yr", "g"], suffixes=("", "_b"))
L["x"] = np.log(L["代金"] / L["代金_b"]); L["yv"] = np.log(L["値幅"] / L["値幅_b"]); n = L[L.nov]
b1, b0 = np.polyfit(n.x, n.yv, 1); L["res"] = L.yv - b0 - b1 * L.x
print(f"10〜11月の傾き {b1:.2f}; 年末の残差(普段の同じ薄さの日と比べた値幅%)"); q = L[L.s.notna()].groupby(["s", "yr"]).res.mean().unstack("s"); print(((np.exp(q.mean()) - 1) * 100).round(1).to_dict(), (q < 0).sum().to_dict())
