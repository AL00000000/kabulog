# -*- coding: utf-8 -*-
"""cohorts.csv を集計する。指数は月末の翌営業日始値→h か月後の月末終値(銘柄側と同じ)。"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 260); pd.set_option("display.max_columns", 50)
H = Path(__file__).resolve().parent
def idx(f):
    r = json.load(open(H.parent / f"kensho_nisa/data/yh_{f}.json"))["chart"]["result"][0]; k = r["indicators"]["quote"][0]
    d = pd.DataFrame({"o": k["open"], "c": k["close"]}, index=(pd.to_datetime(r["timestamp"], unit="s") + pd.Timedelta(hours=9)).normalize()).dropna()
    if f == "1306.T":  # 2015-01の10分割が未調整、2026-03-30/31が1/10の桁ずれ
        d.loc[:"2015-01-04"] /= 10; d.loc["2026-03-30":"2026-03-31"] *= 10
    assert d.c.pct_change().abs().max() < .2, f
    return d
D = pd.read_csv(H / "data/cohorts.csv", header=0)
for n, code in (("topix", "1306.T"), ("nk", "N225")):
    s = idx(code); g = {p: (x.o.iloc[0], x.c.iloc[-1]) for p, x in s.groupby(s.index.to_period("M"))}
    D[n] = [g[pd.Period(ym) + h][1] / g[pd.Period(ym) + 1][0] - 1 if pd.Period(ym) + h in g and pd.Period(ym) + 1 in g else np.nan for ym, h in zip(D.ym, D.h)]
def S(x):
    d = x.top10 - x.univ; yr = d.groupby(x.y).mean()
    return pd.Series({"n": len(x), "平均": x.top10.mean()*100, "中央": x.top10.median()*100, "勝率": (x.top10 > 0).mean()*100, "全銘柄": x.univ.mean()*100, "差": d.mean()*100, "差中央": d.median()*100, "勝%": (d > 0).mean()*100, "年t": yr.mean()/yr.std()*len(yr)**.5,
      "TOPIX": x.topix.mean()*100, "対TPX勝%": (x.top10 > x.topix)[x.topix.notna()].mean()*100, "対日経勝%": (x.top10 > x.nk).mean()*100, "日経": x.nk.mean()*100, "最良1除く": x.top10_exbest.mean()*100, "11-30位": x.r11_30.mean()*100, "31-100位": x.r31_100.mean()*100}).round(1)
D = D.loc[:, ~D.columns.duplicated()]
D.to_csv(H / "data/cohorts_idx.csv", index=False)
for u in ("all", "tv1"):
    X = D[D.U == u]
    for nm, z in (("2004-2026", X), ("2004-2012", X[X.y <= 2012]), ("2013-2019", X[X.y.between(2013, 2019)]), ("2020-2026", X[X.y >= 2020]), ("2013-2026", X[X.y >= 2013])):
        print("##", u, nm); print(z.groupby("h").apply(S, include_groups=False).to_string())
    print("## 月別 平均 / 全銘柄との差 / 差がプラスの割合 2004-"); 
    z = X.assign(d=X.top10 - X.univ)
    print(pd.concat([z.pivot_table(index="m", columns="h", values="top10")*100, z.pivot_table(index="m", columns="h", values="d")*100, z.assign(w=z.d > 0).pivot_table(index="m", columns="h", values="w")*100], axis=1).round(1).to_string())
    print("## 年別の差"); print((z.pivot_table(index="y", columns="h", values="d")*100).round(1).to_string())
    e = z[z.h == 1]; print("## 前後", (e[["ytd_mean", "prev1m", "prev1m_uni", "gap", "gap_uni", "intra", "intra_uni"]].mean()*100).round(2).to_dict())
    print((e.groupby(pd.cut(e.y, [2003, 2012, 2019, 2026]))[["prev1m", "gap", "gap_uni", "intra", "intra_uni"]].mean()*100).round(2).to_string())
K = pd.read_csv(H / "data/picks.csv")
for u in ("all", "tv1"):
    k = K[K.uni == u]; g = k.groupby("h").ret
    print(u, "1銘柄ごと", pd.DataFrame({"平均": g.mean()*100, "中央": g.median()*100, "上昇%": g.apply(lambda s: (s.dropna() > 0).mean()*100), "半値以下%": g.apply(lambda s: (s.dropna() <= -.5).mean()*100), "2倍%": g.apply(lambda s: (s.dropna() >= 1).mean()*100), "欠け%": g.apply(lambda s: s.isna().mean()*100)}).round(1).to_string())
k = K[(K.uni == "all") & (K.h == 1)]; print("売買代金1億未満の割合", (k.tv20 < 1e8).mean().round(3), "中央値(億)", k.tv20.median()/1e8)

G = pd.read_csv(H.parents[2] / "bigmover-study/data/kabutan_yearly_gainers.csv", encoding="utf-8-sig"); G["code"] = G.code.astype(str)
for y in range(2013, 2026):
    a = K[(K.uni == "all") & (K.h == 1) & (K.ym == f"{y}-12")]; b = G[(G.year == y)].set_index("code")
    t10 = set(b[b["rank"] <= 10].index); m = a[a.code.astype(str).isin(b.index)]
    print(y, "株探10位内", len(t10 & set(a.code.astype(str))), "株探にない", [(r["name"], round(r.ytd*100)) for _, r in a.iterrows() if str(r.code) not in b.index], "株探10位だが抜け", [b.name[c] for c in t10 - set(a.code.astype(str))], "率のずれ最大pt", round(max(abs(r.ytd*100 - b.rise_pct[str(r.code)]) for _, r in m.iterrows())))
