# -*- coding: utf-8 -*-
"""本人ルール版(±1点)とデータで重みを付けた版の点数を作り、答え合わせして株ログのページ用JSONを書く。

入力: data/result.pkl(score.py)、data/topix1306.json、../docs/data_memo/memos.json
出力: ../docs/data_kensho_score/summary.json(ページ本体) と lookup.json(銘柄検索用・重い)

- 主な対象は「時価総額500億円超」(本人が500億円以下は避けると決めているため)。全銘柄版は参考
- データ版の重み: 月ごとに平均を引いた3か月後の騰落率(全銘柄の中央値との差、-50%〜+100%で頭打ち)を
  ルールの当てはまり(0/1)で回帰。前半(2016-2022)で学習→後半(2023/4〜)で採点、の外れ値検査付き
- 先読みなし。ただし上場廃止銘柄が入っていない(生き残りバイアス)ので、全体の騰落率は実際より甘い
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "docs" / "data_kensho_score"
X = pd.read_pickle(HERE / "data" / "result.pkl")
R, RULES, EXTRAS = X["R"], X["rules"], X.get("extras", [])
NAMES = pd.read_pickle(HERE / "data" / "panel.pkl")["names"]
KEYS = [k for k, *_ in RULES]
SIGN = {k: s for k, _, s, _ in RULES}
HS = ["1m", "3m", "6m", "1y"]
TRAIN = ("2016-01-01", "2022-12-31")
TEST = ("2023-04-01", "2099-12-31")
LATE = "2023-04-01"


def between(S, a, b):
    return S[(S.date >= a) & (S.date <= b)]


def fit(S, keys):
    """日付ごとに平均を引いてから最小二乗。戻り値は1点あたりの3か月超過リターン(%)。"""
    S = S[S["x3m"].notna()]
    y = S["x3m"].clip(-0.5, 1.0)
    Xm = S[keys].astype(float)
    y = y - y.groupby(S["date"]).transform("mean")
    Xm = Xm - Xm.groupby(S["date"]).transform("mean")
    w, *_ = np.linalg.lstsq(Xm.values, y.values, rcond=None)
    return pd.Series(w * 100, index=keys)


def to_points(w):
    """重み(%)を見やすい点数(最大3点・0.5刻み)に直す。"""
    m = w.abs().max()
    return (w / m * 3 * 2).round() / 2


def ic_by_date(S, col, h):
    S = S[S["x" + h].notna()]
    return S.groupby("date").apply(lambda g: g[col].corr(g["x" + h], method="spearman"), include_groups=False)


def bucket_table(S, col, h, edges):
    S = S[S["x" + h].notna()].copy()
    S["b"] = pd.cut(S[col], edges, labels=False)
    m = S.groupby(["date", "b"])["x" + h].median().unstack().mean() * 100
    n = S.groupby(["date", "b"]).size().unstack().mean()
    return [{"b": int(b), "med": round(float(m[b]), 2), "n": round(float(n[b]), 1)} for b in m.index if not np.isnan(m[b])]


def portfolio(S, col, n=30):
    rows = []
    for d, g in S[S["f1m"].notna()].groupby("date"):
        g = g.sort_values([col, "tv20"], ascending=[False, False])
        top = g.head(n)["f1m"].clip(-0.9, 5).mean()
        bot = g.sort_values([col, "tv20"], ascending=[True, False]).head(n)["f1m"].clip(-0.9, 5).mean()
        rows.append({"date": d.strftime("%Y-%m-%d"), "top": top, "bot": bot, "all": g["f1m"].clip(-0.9, 5).mean()})
    return pd.DataFrame(rows)


def topix_monthly(dates):
    b = json.loads((HERE / "data" / "topix1306.json").read_text(encoding="utf8"))
    s = pd.Series({pd.Timestamp(d): v for d, v in b})
    s[s.index < "2015-01-05"] /= 10                       # 2015年1月の1:10分割がYahooで未調整
    s = s[(s.pct_change().abs() < 0.5) | (s.index == s.index[0])]  # 2026年3月末の桁ずれ2日分を落とす
    s = s.reindex(pd.DatetimeIndex(sorted(set(s.index) | set(dates)))).ffill()
    v = s.reindex(dates)
    return (v.shift(-1) / v - 1)


def rule_rows(S, label, rules=None):
    out = []
    for k, name, sign, desc in (rules or RULES):
        row = {"key": k, "name": name, "sign": sign, "desc": desc,
               "hit": round(float(S.groupby("date")[k].mean().mean() * 100), 1)}
        for pn, a, b in (("all", "2016-01-01", "2099"), ("early", "2016-01-01", "2023-03-31"), ("late", LATE, "2099")):
            P = between(S, a, b)
            for h in HS:
                P2 = P[P["x" + h].notna()]
                per = P2.groupby(["date", k])["x" + h].median().unstack()
                if True not in per or False not in per:
                    continue
                d = (per[True] - per[False]).dropna()
                if len(d) == 0:
                    continue
                row[f"{pn}_{h}"] = round(float(d.mean() * 100), 2)
                row[f"{pn}_{h}_win"] = round(float((d > 0).mean() * 100), 0)
        # 本人の向きと実測が合っているか(全期間の3か月と1年で判定)
        a3, a1 = row.get("all_3m", 0) * sign, row.get("all_1y", 0) * sign
        row["verdict"] = "合っている" if a3 > 0 and a1 > 0 else "逆" if a3 < 0 and a1 < 0 else "まちまち"
        if sign == 0:
            e3, e1, l3, l1 = (row.get(x, 0) for x in ("early_3m", "early_1y", "late_3m", "late_1y"))
            row["verdict"] = "加点向き(前後半とも)" if min(e3, l3) > 0 and min(e1, l1) > 0 else "減点向き(前後半とも)" if max(e3, l3) < 0 and max(e1, l1) < 0 else "時期で変わる"
        out.append(row)
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    R["score_me"] = R["score"]
    U = R[R["mcap"] > 500].copy()                          # 本人の対象
    keys_u = [k for k in KEYS if k != "small"]               # 500億超では「500億以下」は常に0

    # ---- データ版の重み ----
    w_train = fit(between(U, *TRAIN), keys_u)
    w_late = fit(between(U, LATE, "2099"), keys_u)
    w_full = fit(U, keys_u)
    pts_train, pts_full = to_points(w_train), to_points(w_full)
    U["score_tr"] = (U[keys_u].astype(float) * pts_train).sum(axis=1)   # 前半で決めた点数(後半の採点用)
    U["score_data"] = (U[keys_u].astype(float) * pts_full).sum(axis=1)  # 全期間で決めた点数(表示用)
    keys_x = keys_u + [e[0] for e in EXTRAS]
    w_xtrain = fit(between(U, *TRAIN), keys_x)
    w_xlate = fit(between(U, LATE, "2099"), keys_x)
    U["score_xtr"] = (U[keys_x].astype(float) * to_points(w_xtrain)).sum(axis=1)
    # 全期間版の学習には後半も入るので、後半の成績を語るのは score_tr を使う

    # ---- 点数の答え合わせ ----
    ev = {}
    for col, lab in (("score_me", "本人ルール(順張り軸)"), ("score_tr", "データ版(前半で学習)"), ("score_xtr", "データ版+追加候補(前半で学習)")):
        e = {}
        for pn, a, b in (("all", "2016-01-01", "2099"), ("early", "2016-01-01", "2023-03-31"), ("late", LATE, "2099")):
            P = between(U, a, b)
            e[pn] = {h: {"ic": round(float(ic_by_date(P, col, h).mean()), 4)} for h in HS}
        e["ic_year"] = {}
        ic3 = ic_by_date(U, col, "3m")
        for y, v in ic3.groupby(ic3.index.year):
            e["ic_year"][int(y)] = round(float(v.mean()), 3)
        ev[col] = {"label": lab, **e}
    buckets = {
        "score_me": {h: bucket_table(U, "score_me", h, [-99, -3.5, -2.5, -1.5, -0.5, 0.5, 1.5, 2.5, 3.5, 99]) for h in HS},
    }
    BL = ["-4以下", "-3", "-2", "-1", "0", "+1", "+2", "+3", "+4以上"]

    # ---- 上位30を毎月買い替え ----
    tpx = topix_monthly(sorted(U["date"].unique()))
    pf = {}
    for col in ("score_me", "score_tr", "score_xtr"):
        p = portfolio(U, col)
        p["topix"] = [tpx.get(pd.Timestamp(d), np.nan) for d in p["date"]]
        pf[col] = p
    pf_out = []
    for i in range(len(pf["score_me"])):
        a, b, x = pf["score_me"].iloc[i], pf["score_tr"].iloc[i], pf["score_xtr"].iloc[i]
        pf_out.append({"date": a["date"], "me_top": round(a["top"] * 100, 2), "me_bot": round(a["bot"] * 100, 2),
                       "data_top": round(b["top"] * 100, 2), "data_bot": round(b["bot"] * 100, 2), "x_top": round(x["top"] * 100, 2),
                       "all": round(a["all"] * 100, 2), "topix": None if np.isnan(a["topix"]) else round(a["topix"] * 100, 2)})

    # ---- 月ごとのランキング(上位30) ----
    memos = json.loads((ROOT / "docs" / "data_memo" / "memos.json").read_text(encoding="utf8"))
    avoid = {c for c, m in memos.items() if isinstance(m, dict) and m.get("list") == "avoid"}
    rank = {}
    for d, g in U.groupby("date"):
        g = g.copy()
        for h in ("3m", "6m", "1y"):
            g["p" + h] = g["f" + h].rank(pct=True)
        out = {}
        for col in ("score_me", "score_data"):
            t = g.sort_values([col, "tv20"], ascending=[False, False]).head(30)
            out[col] = [{
                "c": r.code, "n": NAMES.get(r.code, ""), "s": float(getattr(r, col)),
                "f": [k for k in keys_u if getattr(r, k)], "mc": int(r.mcap), "tv": round(float(r.tv20), 1),
                **{h: None if np.isnan(getattr(r, "f" + h)) else round(float(getattr(r, "f" + h)) * 100, 1) for h in ("3m", "6m", "1y")},
                **{"p" + h: None if np.isnan(getattr(r, "p" + h)) else int(round(float(getattr(r, "p" + h)) * 100)) for h in ("3m", "6m", "1y")},
                "av": r.code in avoid,
            } for r in t.itertuples()]
        # その月の上位30の答え(中央値)と全体
        for col in ("score_me", "score_data"):
            t = g.sort_values([col, "tv20"], ascending=[False, False]).head(30)
            out[col + "_sum"] = {h: None if t["f" + h].isna().all() else round(float((t["f" + h].median() - g["f" + h].median()) * 100), 2) for h in ("3m", "6m", "1y")}
        rank[d.strftime("%Y-%m-%d")] = out

    summary = {
        "generated": pd.Timestamp.now(tz="Asia/Tokyo").strftime("%Y-%m-%d %H:%M"),
        "data_end": R["date"].max().strftime("%Y-%m-%d"),
        "n_dates": int(U["date"].nunique()), "n_u": round(float(U.groupby("date").size().mean())),
        "rules_u": rule_rows(U, "500億超"), "rules_all": rule_rows(R, "全銘柄"),
        "extras_u": rule_rows(U, "500億超", [(k, n, 0, d) for k, n, d in EXTRAS]),
        "xweights": [{"key": k, "train": round(float(w_xtrain[k]), 2), "late": round(float(w_xlate[k]), 2)} for k in keys_x],
        "weights": [{"key": k, "train": round(float(w_train[k]), 2), "late": round(float(w_late[k]), 2), "full": round(float(w_full[k]), 2),
                     "pts_train": float(pts_train[k]), "pts": float(pts_full[k]), "me": SIGN[k]} for k in keys_u],
        "eval": ev, "buckets": buckets, "bucket_labels": BL, "portfolio": pf_out, "rank": rank,
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, separators=(",", ":")), encoding="utf8")

    # ---- 銘柄検索用: 全銘柄×全月の本人点数・データ点数・3か月後と1年後の騰落率 ----
    dates = sorted(R["date"].unique())
    di = {d: i for i, d in enumerate(dates)}
    R2 = R.merge(U[["code", "date", "score_data"]], on=["code", "date"], how="left")
    lk = {}
    for code, g in R2.groupby("code"):
        a = [None] * len(dates)
        for r in g.itertuples():
            a[di[r.date]] = [int(r.score_me), None if np.isnan(r.score_data) else round(float(r.score_data), 1),
                             None if np.isnan(r.f3m) else round(float(r.f3m) * 100), None if np.isnan(r.f1y) else round(float(r.f1y) * 100),
                             int(r.mcap)]
        lk[code] = {"n": NAMES.get(code, ""), "v": a}
    (OUT / "lookup.json").write_text(json.dumps({"dates": [d.strftime("%Y-%m-%d") for d in dates], "s": lk}, ensure_ascii=False, separators=(",", ":")), encoding="utf8")

    print("weights(train)", w_train.round(2).to_dict())
    print("weights(late)", w_late.round(2).to_dict())
    print("pts", pts_full.to_dict())
    for col in ev:
        print(col, {pn: {h: ev[col][pn][h]["ic"] for h in HS} for pn in ("all", "early", "late")})
    print("xweights(train)", w_xtrain.round(2).to_dict())
    print("xweights(late)", w_xlate.round(2).to_dict())
    for col in ("score_me", "score_tr", "score_xtr"):
        p = pf[col]
        for c in ("top", "bot", "all", "topix"):
            s = p[c].dropna()
            print(col, c, "累計", round(((1 + s).prod() - 1) * 100, 1), "%  後半", round(((1 + p[p.date >= LATE][c].dropna()).prod() - 1) * 100, 1))


if __name__ == "__main__":
    main()
