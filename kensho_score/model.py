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
_P = pd.read_pickle(HERE / "data" / "panel.pkl")
NAMES, TD = _P["names"], _P["close"].index
TPOS = {d: i for i, d in enumerate(TD)}
HDAYS = {"1m": 21, "3m": 63, "6m": 126, "1y": 252}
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


def portfolio(S, col, ret="fh", n=30):
    """毎月末に col の上位n(同点は売買代金順)を等金額で買い、翌月末に売る。点数が無い銘柄(学習前)は除く。"""
    rows = []
    for d, g in S[S[ret].notna() & S[col].notna()].groupby("date"):
        g = g.sort_values([col, "tv20"], ascending=[False, False])
        top = g.head(n)[ret].mean()
        bot = g.sort_values([col, "tv20"], ascending=[True, False]).head(n)[ret].mean()
        rows.append({"date": d.strftime("%Y-%m-%d"), "top": top, "bot": bot, "all": g[ret].mean()})
    return pd.DataFrame(rows).set_index("date") if rows else pd.DataFrame(columns=["top", "bot", "all"])


def walk_forward(U, keys, min_months=24, gap=4):
    """毎月末、その時点で答え(3か月後)が出そろっている月だけで重みを決めて点数をつける。
    gap=4: 4か月以上前の月末だけ使う(63営業日後の騰落率が確定済み)。学習が min_months か月そろうまでは点数なし。"""
    dates = sorted(U["date"].unique())
    out = pd.Series(np.nan, index=U.index)
    last = {}
    for k, d in enumerate(dates):
        if k - gap + 1 < min_months:
            continue
        tr = U[U["date"] <= dates[k - gap]]
        w = to_points(fit(tr, keys))
        m = U["date"] == d
        out[m] = (U.loc[m, keys].astype(float) * w).sum(axis=1)
        last = w
    return out, dates[min_months + gap - 1], last


def load_index(name):
    b = json.loads((HERE / "data" / name).read_text(encoding="utf8"))
    s = pd.Series({pd.Timestamp(d): v for d, v in b}).sort_index()
    if name == "topix1306.json":
        s[s.index < "2015-01-05"] /= 10                       # 2015年1月の1:10分割がYahooで未調整
        med = s.rolling(11, center=True, min_periods=3).median()
        s = s[(s / med).between(0.67, 1.5)]                   # 2026-03-30/31 の桁ずれ(1/10)を落とす。前後の中央値と比べる
    return s


def idx_ret(s, a, b):
    """a の終値 → b の終値の騰落率(その日に値が無ければ直前の値)。"""
    if a is None or b is None or pd.isna(a) or pd.isna(b):
        return np.nan
    x, y = s[:pd.Timestamp(a)], s[:pd.Timestamp(b)]
    return float(y.iloc[-1] / x.iloc[-1] - 1) if len(x) and len(y) else np.nan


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
    keys_x = keys_u + [e[0] for e in EXTRAS]

    # ---- データ版の重み ----
    # 説明用(結果論): 期間をまとめて逆算した重み。ルール表の「データ版の点」にだけ使う
    w_train = fit(between(U, *TRAIN), keys_u)
    w_late = fit(between(U, LATE, "2099"), keys_u)
    w_full = fit(U, keys_u)
    pts_full = to_points(w_full)
    w_xtrain = fit(between(U, *TRAIN), keys_x)
    w_xlate = fit(between(U, LATE, "2099"), keys_x)
    # 答え合わせ・ランキング用: 毎月その時点で答えが出ている過去だけで重みを決める(先読みなし)
    U["score_wf"], wf_start, pts_now = walk_forward(U, keys_u)
    U["score_xwf"], _, _ = walk_forward(U, keys_x)
    U["score_data"] = U["score_wf"]

    # ---- 点数の答え合わせ ----
    ev = {}
    for col, lab in (("score_me", "本人ルール(順張り軸)"), ("score_wf", "データ版(毎月その時点までで学習)"), ("score_xwf", "データ版+追加候補(同)")):
        e = {}
        V = U[U[col].notna()]
        for pn, a, b in (("all", "2016-01-01", "2099"), ("early", "2016-01-01", "2023-03-31"), ("late", LATE, "2099")):
            P = between(V, a, b)
            e[pn] = {h: {"ic": None if len(P) == 0 else round(float(ic_by_date(P, col, h).mean()), 4)} for h in HS}
        e["ic_year"] = {}
        ic3 = ic_by_date(V, col, "3m")
        for y, v in ic3.groupby(ic3.index.year):
            e["ic_year"][int(y)] = round(float(v.mean()), 3)
        e["start"] = V["date"].min().strftime("%Y-%m-%d")
        ev[col] = {"label": lab, **e}
    buckets = {
        "score_me": {h: bucket_table(U, "score_me", h, [-99, -3.5, -2.5, -1.5, -0.5, 0.5, 1.5, 2.5, 3.5, 99]) for h in HS},
    }
    BL = ["-4以下", "-3", "-2", "-1", "0", "+1", "+2", "+3", "+4以上"]

    # ---- 上位30を毎月入れ替え(月末の終値で買い→翌月末の終値で売る) ----
    TPX, NK = load_index("topix1306.json"), load_index("n225.json")
    nd_of = U.groupby("date")["nd"].first()
    pf_out = []
    P = {(c, r): portfolio(U, c, r) for c in ("score_me", "score_wf", "score_xwf") for r in ("fh", "fl")}
    for d in P[("score_me", "fh")].index:
        dt, nd = pd.Timestamp(d), nd_of[pd.Timestamp(d)]
        i, j = TPOS[dt], TPOS[nd]
        a_l, b_l = TD[i + 1], (TD[j + 1] if j + 1 < len(TD) else None)
        row = {"date": d, "nd": nd.strftime("%Y-%m-%d"), "nd_l": None if b_l is None else b_l.strftime("%Y-%m-%d")}
        for c, nm in (("score_me", "me"), ("score_wf", "data"), ("score_xwf", "x")):
            for r, suf in (("fh", ""), ("fl", "_l")):
                t = P[(c, r)]
                ok = d in t.index and not np.isnan(t.loc[d, "top"])
                row[nm + "_top" + suf] = round(float(t.loc[d, "top"]) * 100, 3) if ok else None
                row[nm + "_bot" + suf] = round(float(t.loc[d, "bot"]) * 100, 3) if ok else None
        for r, suf in (("fh", ""), ("fl", "_l")):
            t = P[("score_me", r)]
            row["all" + suf] = None if d not in t.index or np.isnan(t.loc[d, "all"]) else round(float(t.loc[d, "all"]) * 100, 3)
        row["topix"], row["n225"] = (round(idx_ret(s_, dt, nd) * 100, 3) for s_ in (TPX, NK))
        row["topix_l"], row["n225_l"] = (None if b_l is None else round(idx_ret(s_, a_l, b_l) * 100, 3) for s_ in (TPX, NK))
        pf_out.append(row)

    # 指数の「その後」(3か月・6か月・1年=63/126/252営業日後の終値)。ランキング・検索の比較用
    idx_fwd = {}
    for d in sorted(R["date"].unique()):
        i = TPOS[pd.Timestamp(d)]
        o = {}
        for h in ("3m", "6m", "1y"):
            k = i + HDAYS[h]
            if k < len(TD) and k <= TPOS[R["date"].max()] + 252 and R.loc[R["date"] == d, "f" + h].notna().any():
                o[h] = {"to": TD[k].strftime("%Y-%m-%d"), "topix": round(idx_ret(TPX, TD[i], TD[k]) * 100, 1), "n225": round(idx_ret(NK, TD[i], TD[k]) * 100, 1)}
        idx_fwd[pd.Timestamp(d).strftime("%Y-%m-%d")] = o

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
            if g[col].isna().all():
                out[col], out[col + "_sum"] = [], None
                continue
            t = g[g[col].notna()].sort_values([col, "tv20"], ascending=[False, False]).head(30)
            out[col] = [{
                "c": r.code, "n": NAMES.get(r.code, ""), "s": float(getattr(r, col)),
                "f": [k for k in keys_u if getattr(r, k)], "mc": int(r.mcap), "tv": round(float(r.tv20), 1),
                **{h: None if np.isnan(getattr(r, "f" + h)) else round(float(getattr(r, "f" + h)) * 100, 1) for h in ("3m", "6m", "1y")},
                **{"p" + h: None if np.isnan(getattr(r, "p" + h)) else int(round(float(getattr(r, "p" + h)) * 100)) for h in ("3m", "6m", "1y")},
                "av": r.code in avoid,
            } for r in t.itertuples()]
            out[col + "_sum"] = {h: None if t["f" + h].isna().all() else {
                "top": round(float(t["f" + h].mean() * 100), 1), "top_med": round(float(t["f" + h].median() * 100), 1),
                "all_med": round(float(g["f" + h].median() * 100), 1)} for h in ("3m", "6m", "1y")}
        rank[d.strftime("%Y-%m-%d")] = out

    summary = {
        "generated": pd.Timestamp.now(tz="Asia/Tokyo").strftime("%Y-%m-%d %H:%M"),
        "data_end": TD[-1].strftime("%Y-%m-%d"),
        "n_dates": int(U["date"].nunique()), "n_u": round(float(U.groupby("date").size().mean())),
        "wf_start": pd.Timestamp(wf_start).strftime("%Y-%m-%d"),
        "rules_u": rule_rows(U, "500億超"), "rules_all": rule_rows(R, "全銘柄"),
        "extras_u": rule_rows(U, "500億超", [(k, n, 0, d) for k, n, d in EXTRAS]),
        "xweights": [{"key": k, "train": round(float(w_xtrain[k]), 2), "late": round(float(w_xlate[k]), 2)} for k in keys_x],
        "weights": [{"key": k, "train": round(float(w_train[k]), 2), "late": round(float(w_late[k]), 2), "full": round(float(w_full[k]), 2),
                     "pts": float(pts_full[k]), "pts_now": float(pts_now[k]), "me": SIGN[k]} for k in keys_u],
        "eval": ev, "buckets": buckets, "bucket_labels": BL, "portfolio": pf_out, "rank": rank, "idx_fwd": idx_fwd,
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

    print("wf_start", wf_start, "pts_now", pts_now.to_dict())
    for col in ev:
        print(col, ev[col]["start"], {pn: {h: ev[col][pn][h]["ic"] for h in HS} for pn in ("all", "early", "late")})
    pf = pd.DataFrame(pf_out)
    for start in ("2016-01", "2018-01", wf_start.strftime("%Y-%m"), "2023-04"):
        q = pf[pf.date >= start]
        print(start, q.date.iloc[0], "->", q.nd.iloc[-1], {c: round(((1 + q[c].astype(float) / 100).prod() - 1) * 100, 1) if q[c].notna().all() else None
              for c in ("me_top", "me_top_l", "data_top", "data_top_l", "data_bot", "x_top", "all", "all_l", "topix", "topix_l", "n225", "n225_l")})


if __name__ == "__main__":
    main()
