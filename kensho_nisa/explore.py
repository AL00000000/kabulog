# -*- coding: utf-8 -*-
"""価格データだけの一次集計。各年の「最速日」D を中心に、規模×回転率の群ごとの騰落(等加重平均、全銘柄中央値との差も)。"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf8")
HERE = Path(__file__).resolve().parent
P = pd.read_pickle(HERE / "data" / "panel.pkl")
O, C, V = P["o"], P["c"], P["v"].fillna(0)
Cf = C.ffill(limit=5)
days = C.index
div = json.loads((HERE / "data" / "div.json").read_text()) if (HERE / "data" / "div.json").exists() else {}
TV = C * V
TV60 = TV.rolling(60, min_periods=40).median()
TO = V.rolling(60, min_periods=40).median().div(P["shares"], axis=1) * 245   # 年率回転率
CAP = Cf.mul(P["shares"], axis=1)


def dday(y):
    """その年の最終営業日から数えて2営業日目(大納会の前日)の位置"""
    return np.flatnonzero(days.year == y)[-2]


def feats(i, lag=11):
    k = i - lag
    f = pd.DataFrame({"cap": CAP.iloc[k] / 1e8, "tv": TV60.iloc[k] / 1e8, "to": TO.iloc[k]})
    f["g"] = [P["mkt"][c] == "グロース" for c in f.index]
    f["ytd"] = Cf.iloc[k] / Cf.iloc[max(0, k - 230)] - 1
    d = days[i].date()
    f["exdiv"] = [any(abs((pd.Timestamp(x).date() - d).days) <= 5 for x in div.get(c, []) if x[:4] == str(d.year)) for c in f.index]
    f["ok"] = C.iloc[k].notna() & C.iloc[i].notna() & O.iloc[i].notna() & (V.iloc[i] > 0)
    return f


def rets(i):
    r = pd.DataFrame({
        "pre10_6": Cf.iloc[i - 6] / Cf.iloc[i - 11] - 1,
        "pre5_1": Cf.iloc[i - 1] / Cf.iloc[i - 6] - 1,
        "gap": O.iloc[i] / Cf.iloc[i - 1] - 1,
        "intra": C.iloc[i] / O.iloc[i] - 1,
        "D": Cf.iloc[i] / Cf.iloc[i - 1] - 1,
        "D+1": Cf.iloc[i + 1] / Cf.iloc[i] - 1,
        "D+2": Cf.iloc[i + 2] / Cf.iloc[i + 1] - 1,
        "D+3_7": Cf.iloc[i + 7] / Cf.iloc[i + 2] - 1,
        "D+8_20": Cf.iloc[i + 20] / Cf.iloc[i + 7] - 1})
    r["vol"] = V.iloc[i] / V.iloc[i - 60:i - 10].median()
    return r.replace([np.inf, -np.inf], np.nan)


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    for y in range(2013, 2026):
        i = dday(y)
        f, r = feats(i), rets(i)
        m = f.ok & ~f.exdiv
        base = r[m].median()
        f["s"] = pd.cut(f.cap, [0, 100, 300, 1000, 1e9], labels=["<100", "100-300", "300-1000", ">1000"])
        t = {"ALL中央": base}
        for s in f.s.cat.categories:
            t[s] = r[m & (f.s == s)].median()
        sm = m & (f.cap < 300) & (f.tv.between(0.05, 2))
        t["小×低流動"] = r[sm].median()
        hi = f.to[sm].quantile(.8)
        t["小×低流動×回転上位2割"] = r[sm & (f.to >= hi)].median()
        t["小×低流動×グロース"] = r[sm & f.g].median()
        T = (pd.DataFrame(t).T * 100).round(2)
        T["vol"] = (T["vol"] / 100).round(2)
        T["n"] = [int(m.sum())] + [int((m & (f.s == s)).sum()) for s in f.s.cat.categories] + [int(sm.sum()), int((sm & (f.to >= hi)).sum()), int((sm & f.g).sum())]
        print(f"\n== {y} D={days[i].date()}  除外(配当落ち)={int((f.ok & f.exdiv).sum())}")
        print(T.to_string())
