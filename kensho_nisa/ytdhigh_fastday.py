# -*- coding: utf-8 -*-
"""最速日のグロース株を、前日終値の年初来高値(終値ベース)からの下落率で10%刻みに分け、最速日の騰落率(前日終値→終値)を平均する。
本人の指定(2026-12-28): 最速日だけ / 年初来高値 / 今グロースの株で2013〜2025年 / 10%刻み / 12月に配当が落ちる株を除く / 単純平均+中央値+上がった割合。
補足として、前日終値→始値・始値→終値、前日(損出し最終日)の騰落率、普段の日の同じ区分も出す。
"""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, r"C:\Users\yt\kabulog\kabutan-ranking\kensho_nisa")
import analyze as A
sys.stdout.reconfigure(encoding="utf8"); pd.set_option("display.width", 250)
C, O, days, G, div = A.C, A.O, A.days, A.G, A.div
gc = [c for c in C.columns if G[c]]
C, O = C[gc], O[gc]
# 年初来高値: その年の1月から前日までの終値の最大
yh = C.groupby(days.year).cummax().shift(1)
yh[pd.Series(days.year, index=days) != pd.Series(days.year, index=days).shift(1)] = np.nan  # 年初日は前日までの年初来が無い
dd = (1 - C.shift(1) / yh) * 100       # 前日終値の、年初来高値からの下落率(%)
ret = (C / C.shift(1) - 1) * 100       # 前日終値→終値
gap = (O / C.shift(1) - 1) * 100       # 前日終値→始値
oc = (C / O - 1) * 100                 # 始値→終値
BINS = list(range(0, 100, 10)) + [101]
LAB = [f"{a}〜{a+10}%" for a in range(0, 90, 10)] + ["90%以上"]


def rows_at(i, excl_div=True):
    d = days[i]
    s = pd.DataFrame({"dd": dd.iloc[i], "ret": ret.iloc[i], "gap": gap.iloc[i], "oc": oc.iloc[i]})
    s = s[s.dd.notna() & s.ret.notna()]
    if excl_div:
        ex = [any(abs((pd.Timestamp(x) - d).days) <= 5 for x in div.get(c, ()) if x[:4] == str(d.year)) for c in s.index]
        s = s[~np.array(ex, dtype=bool)]
    s["bin"] = pd.cut(s.dd.clip(lower=0), BINS, right=False, labels=LAB)
    return s


def table(D, col="ret"):
    g = D.groupby("bin", observed=False)[col]
    t = pd.DataFrame({"件数": g.size(), "平均": g.mean(), "中央値": g.median(), "上がった割合": g.apply(lambda x: (x > 0).mean() * 100)})
    return t.round(2)


ev = []
for y in range(2013, 2026):
    e = A.E(y)
    s = rows_at(e); s["year"] = y; s["code"] = s.index; ev.append(s)
    p = rows_at(e - 1); p["year"] = y; p["code"] = p.index; p["when"] = "前日"
D = pd.concat(ev, ignore_index=True)
D.to_csv(A.HERE / "data" / "ytdhigh_fastday.csv", index=False, encoding="utf-8-sig")
print("■ 最速日 前日終値→終値（今グロースの株・2013〜2025・12月配当落ちを除く）  n", len(D))
print(table(D).to_string())
print("\n■ 同じ区分で、前日終値→始値")
print(table(D, "gap")[["平均", "中央値", "上がった割合"]].to_string())
print("\n■ 同じ区分で、始値→終値")
print(table(D.dropna(subset=["oc"]), "oc")[["平均", "中央値", "上がった割合"]].to_string())

# 前日(損出し最終日)を、前日時点の下落率で
P_ = pd.concat([rows_at(A.E(y) - 1).assign(year=y) for y in range(2013, 2026)], ignore_index=True)
print("\n■ 参考: 損出し最終日(最速日の前日) 前日終値→終値")
print(table(P_).to_string())

# 年代ごと
D["期"] = pd.cut(D.year, [2012, 2016, 2019, 2022, 2025], labels=["2013-16", "2017-19", "2020-22", "2023-25"])
print("\n■ 期ごとの平均(最速日)")
print(D.pivot_table(index="bin", columns="期", values="ret", aggfunc="mean", observed=False).round(2).to_string())
print(D.pivot_table(index="bin", columns="期", values="ret", aggfunc="size", observed=False).to_string())
# 3区分にまとめて年ごと
D["大"] = pd.cut(D.dd.clip(lower=0), [0, 20, 50, 101], right=False, labels=["0〜20%", "20〜50%", "50%以上"])
print("\n■ 年ごとの平均(3区分にまとめたもの)")
print(D.pivot_table(index="year", columns="大", values="ret", aggfunc="mean", observed=False).round(2).to_string())

# 普段の日: 2013〜2025の全営業日(最速日と前日を除く)、配当の除外はしない
idx = np.flatnonzero((days.year >= 2013) & (days.year <= 2025))
skip = {A.E(y) for y in range(2013, 2026)} | {A.E(y) - 1 for y in range(2013, 2026)}
B = []
for i in idx:
    if i in skip: continue
    s = pd.DataFrame({"dd": dd.iloc[i], "ret": ret.iloc[i]}).dropna()
    B.append(s)
B = pd.concat(B)
B["bin"] = pd.cut(B.dd.clip(lower=0), BINS, right=False, labels=LAB)
print("\n■ 比較: 普段の日(2013〜2025の全営業日) 前日終値→終値")
print(table(B).to_string())
