# -*- coding: utf-8 -*-
"""result.pkl を答え合わせする: ルールごとの効き、点数帯ごとの成績、上位銘柄を毎月買い替えた場合。"""
from pathlib import Path
import json
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
X = pd.read_pickle(HERE / "data" / "result.pkl")
R, RULES, HZ = X["R"], X["rules"], X["horizons"]
PERIODS = [("全期間", "2016-01-01", "2099"), ("2016-2022", "2016-01-01", "2023-03-31"), ("2023/4〜(PBR要請後)", "2023-04-01", "2099")]

def rule_stats(R):
    out = []
    for k, name, sign, desc in RULES:
        row = {"key": k, "name": name, "sign": sign, "desc": desc}
        g = R.groupby("date")
        row["hit_avg"] = float(g[k].mean().mean() * 100)
        row["n_avg"] = float(g[k].sum().mean())
        for pn, a, b in PERIODS:
            S = R[(R.date >= a) & (R.date <= b)]
            for h in ("1m", "3m", "6m", "1y"):
                col = "x" + h
                S2 = S[S[col].notna()]
                per = S2.groupby(["date", k])[col].median().unstack()
                if True not in per or False not in per:
                    continue
                diff = (per[True] - per[False]).dropna()
                row[f"{pn}|{h}|diff"] = float(diff.mean() * 100)          # 当てはまる株−当てはまらない株(中央値の差,pt)の月平均
                row[f"{pn}|{h}|win"] = float((diff > 0).mean() * 100)     # 当てはまる方が勝った月の割合
                row[f"{pn}|{h}|n"] = int(len(diff))
        out.append(row)
    return out

def score_stats(R):
    out = {}
    R = R.copy()
    R["sc"] = R["score"].clip(-3, 5)
    for pn, a, b in PERIODS:
        S = R[(R.date >= a) & (R.date <= b)]
        t = {}
        for h in ("1m", "3m", "6m", "1y"):
            col = "x" + h
            S2 = S[S[col].notna()]
            m = S2.groupby(["date", "sc"])[col].median().unstack().mean() * 100
            cnt = S2.groupby(["date", "sc"]).size().unstack().mean()
            ic = S2.groupby("date").apply(lambda g: g["score"].corr(g[col], method="spearman"), include_groups=False)
            t[h] = {"by_score": {int(s): round(float(v), 2) for s, v in m.items()},
                    "count": {int(s): round(float(v), 1) for s, v in cnt.items()},
                    "ic": round(float(ic.mean()), 4), "ic_pos": round(float((ic > 0).mean() * 100), 1)}
        out[pn] = t
    return out

def top_portfolio(R, n=30):
    """毎月末に点数上位n銘柄(同点は売買代金の多い順)を等金額で買い、1か月後に入れ替える。比較は全銘柄の等金額と点数下位n。"""
    res = []
    for d, g in R[R["f1m"].notna()].groupby("date"):
        g = g.sort_values(["score", "tv20"], ascending=[False, False])
        top = g.head(n)["f1m"].clip(-0.9, 5).mean()
        bot = g.sort_values(["score", "tv20"], ascending=[True, False]).head(n)["f1m"].clip(-0.9, 5).mean()
        big = g[g.mcap > 500]
        top_big = big.sort_values(["score", "tv20"], ascending=[False, False]).head(n)["f1m"].clip(-0.9, 5).mean()
        res.append({"date": d.strftime("%Y-%m-%d"), "top": top, "bot": bot, "all": g["f1m"].clip(-0.9, 5).mean(), "big_all": big["f1m"].clip(-0.9, 5).mean(), "top_big": top_big})
    return res

if __name__ == "__main__":
    rs = rule_stats(R)
    for r in rs:
        print(f'{r["name"]:<14} {r["sign"]:+d} 該当{r["hit_avg"]:5.1f}%  ' + "  ".join(
            f'{pn[:4]} 3m {r.get(f"{pn}|3m|diff", np.nan):+5.2f}({r.get(f"{pn}|3m|win", np.nan):3.0f}%) 1y {r.get(f"{pn}|1y|diff", np.nan):+6.2f}' for pn, _, _ in PERIODS))
    ss = score_stats(R)
    for pn in ss:
        print(pn, {h: (ss[pn][h]["ic"], ss[pn][h]["by_score"]) for h in ("3m", "1y")})
    tp = pd.DataFrame(top_portfolio(R))
    for c in ("top", "bot", "all", "big_all", "top_big"):
        print(c, round((1 + tp[c]).prod() - 1, 3), "月平均", round(tp[c].mean() * 100, 2))
    json.dump({"rules": rs, "score": ss, "portfolio": tp.to_dict("records")}, open(HERE / "data" / "eval_base.json", "w", encoding="utf8"), ensure_ascii=False)
