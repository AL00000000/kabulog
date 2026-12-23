# -*- coding: utf-8 -*-
"""NISA成長投資枠「翌年枠の最速日」検証・本集計。
最速日E = 受渡日が翌年になる最初の約定日。T+3だった2018年以前は最終営業日から3営業日目、T+2の2019年以降は2営業日目。
条件に使う数字は全て E の11営業日前まで(信用残は E の17日以上前の週末分)。結果を見る前に決めた条件で、分位は毎年その年の母集団内で切る。
超過 = 群の平均(上下1%を丸め) - 対象全銘柄の平均(同)。
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf8")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
HERE = Path(__file__).resolve().parent
P = pd.read_pickle(HERE / "data" / "panel.pkl")
O, H, L, C, V = P["o"], P["h"], P["l"], P["c"], P["v"].fillna(0)
Cf = C.ffill(limit=5)
days = C.index
div = json.loads((HERE / "data" / "div.json").read_text())
TV60 = (C * V).rolling(60, min_periods=40).median() / 1e8
VM60 = V.rolling(60, min_periods=40).median()
TO = VM60.div(P["shares"], axis=1) * 245
CAP = Cf.mul(P["shares"], axis=1) / 1e8
G = pd.Series({c: P["mkt"][c] == "グロース" for c in C.columns})
eta = (np.log(H) + np.log(L)) / 2
c_ = np.log(C)
SPR = np.sqrt((4 * (c_ - eta) * (c_ - eta.shift(-1))).shift(1).rolling(60, min_periods=40).mean().clip(lower=0))  # Abdi-Ranaldo の売買スプレッド推定
SM = {p.stem: json.loads(p.read_text()) for p in (HERE / "data" / "margin").glob("*.json")}


def E(y):
    return np.flatnonzero(days.year == y)[-2 if y >= 2019 else -3]


def w(s):
    s = s.dropna()
    return s.clip(s.quantile(.01), s.quantile(.99)).mean() * 100 if len(s) >= 10 else np.nan


def margin(day):
    """dayの17日以上前で最も新しい週の買い残(株)。30日より古ければ欠測"""
    out = {}
    for c, rows in SM.items():
        b = [(r[0], r[4]) for r in rows if r[4] is not None and 17 <= (day - pd.Timestamp(r[0])).days <= 45]
        if b:
            out[c] = max(b)[1]
    return pd.Series(out, dtype="float64")


def feats(i):
    k = i - 11
    f = pd.DataFrame({"cap": CAP.iloc[k], "tv": TV60.iloc[k], "to": TO.iloc[k], "g": G, "spr": SPR.iloc[k] * 100,
                      "ytd": Cf.iloc[k] / Cf.iloc[max(0, k - 230)] - 1,
                      "sd": Cf.pct_change(fill_method=None).iloc[k - 60:k].std() * 100})
    d = days[i]
    f["ex"] = [any(abs((pd.Timestamp(x) - d).days) <= 5 for x in div.get(c, ()) if x[:4] == str(d.year)) for c in f.index]
    f["ok"] = C.iloc[k].notna() & C.iloc[i].notna() & O.iloc[i].notna() & (V.iloc[i] > 0) & ~f.ex
    if d.year >= 2023:
        m = margin(d)
        f["mr"] = m / P["shares"] * 100          # 買い残 ÷ 発行済株式数(%)
        f["md"] = m / VM60.iloc[k]               # 買い残 ÷ 1日の出来高(日分)
    return f


def rets(i):
    r = pd.DataFrame({
        "前10〜6": Cf.iloc[i - 6] / Cf.iloc[i - 11] - 1, "前5〜2": Cf.iloc[i - 2] / Cf.iloc[i - 6] - 1,
        "前日": Cf.iloc[i - 1] / Cf.iloc[i - 2] - 1,
        "寄り": O.iloc[i] / Cf.iloc[i - 1] - 1, "日中": C.iloc[i] / O.iloc[i] - 1, "当日計": Cf.iloc[i] / Cf.iloc[i - 1] - 1,
        "翌日": Cf.iloc[i + 1] / Cf.iloc[i] - 1, "2日後": Cf.iloc[i + 2] / Cf.iloc[i + 1] - 1,
        "3〜7": Cf.iloc[i + 7] / Cf.iloc[i + 2] - 1, "8〜20": Cf.iloc[i + 20] / Cf.iloc[i + 7] - 1})
    return r.replace([np.inf, -np.inf], np.nan)


def screens(f):
    s = f.ok & (f.cap < 300) & f.tv.between(0.05, 2)
    q = lambda col, p, m=s: f[col] >= f.loc[m, col].quantile(p)
    out = {"大型(1000億〜)": f.ok & (f.cap >= 1000), "小型低流動(土台)": s,
           "＋回転率上位2割": s & q("to", .8), "＋グロース": s & f.g,
           "＋年初来下落 下位2割": s & (f.ytd <= f.ytd[s].quantile(.2)), "＋年初来 上位4割": s & (f.ytd >= f.ytd[s].quantile(.6))}
    if "mr" in f and f.mr[s].notna().sum() > 100:
        out["＋買い残/株数 上位2割"] = s & q("mr", .8)
        out["＋買い残/出来高 上位2割"] = s & q("md", .8)
        sc = pd.concat([f.loc[s, c].rank(pct=True) for c in ("mr", "to", "sd")], axis=1).mean(axis=1)
        top = pd.Series(False, index=f.index); top[sc.index[sc >= sc.quantile(.8)]] = True
        out["個人人気スコア上位2割"] = top
        out["　うち年初来 上位4割"] = top & out["＋年初来 上位4割"]
        out["　うち年初来 下位4割"] = top & (f.ytd <= f.ytd[s].quantile(.4))
    return out


def table(ys, shift=0):
    R = {}
    for y in ys:
        i = E(y) + shift
        f, r = feats(i), rets(i)
        base = r[f.ok].apply(w)
        for k, m in screens(f).items():
            R[(k, y)] = pd.concat([r[m].apply(w) - base, pd.Series({"n": m.sum(), "spr": f.spr[m].median()})])
    return pd.DataFrame(R).T


if __name__ == "__main__":
    A = table(range(2004, 2026))
    print("■ 新NISA 3回：条件別の超過リターン(%, 対象全銘柄平均との差)")
    N = A[A.index.get_level_values(1) >= 2023]
    print(N.round(2).to_string())
    print("\n■ 時代別：最速日当日の超過(平均) と プラスだった年数")
    for nm, ys in {"NISAなし 2004-12": range(2004, 2013), "旧NISA T+3 2013-18": range(2013, 2019), "旧NISA T+2 2019-22": range(2019, 2023), "新NISA 2023-25": range(2023, 2026)}.items():
        X = A[A.index.get_level_values(1).isin(list(ys))]
        g = X.groupby(level=0, sort=False)
        t = g[["前10〜6", "前5〜2", "前日", "寄り", "日中", "当日計", "翌日", "2日後", "3〜7", "8〜20"]].mean().round(2)
        t["当日+の年"] = g["当日計"].apply(lambda s: f"{(s > 0).sum()}/{s.notna().sum()}")
        print("\n[" + nm + "]"); print(t.to_string())
    print("\n■ 日付のずれ：小型低流動(土台)と回転率上位の当日超過を、最終営業日から数えた日別に")
    for nm, ys in {"2004-12": range(2004, 2013), "2013-18(T+3)": range(2013, 2019), "2019-22(T+2)": range(2019, 2023), "2023-25": range(2023, 2026)}.items():
        for scr in ("小型低流動(土台)", "＋回転率上位2割", "＋グロース", "＋年初来下落 下位2割"):
            row = {}
            for back in (6, 5, 4, 3, 2, 1):
                v = []
                for y in ys:
                    e = E(y); f = feats(e); i = np.flatnonzero(days.year == y)[-back]
                    m = screens(f)[scr]; x = Cf.iloc[i] / Cf.iloc[i - 1] - 1
                    v.append(w(x[m]) - w(x[f.ok]))
                row[f"最終から{back}日目"] = round(float(np.nanmean(v)), 2)
            print(nm, scr, row)
    A.to_pickle(HERE / "data" / "events.pkl")

    print("\n■ ふだんの日との比較(2019-07〜2026-10 の全営業日。同じ条件の当日超過の分布)")
    dist = {}
    for i in range(days.searchsorted(pd.Timestamp("2019-07-16")), len(days) - 1):
        k = i - 11
        ok = C.iloc[k].notna() & C.iloc[i].notna() & (V.iloc[i] > 0)
        cap, tv, to = CAP.iloc[k], TV60.iloc[k], TO.iloc[k]
        s = ok & (cap < 300) & tv.between(.05, 2)
        x = Cf.iloc[i] / Cf.iloc[i - 1] - 1
        b = w(x[ok])
        dist[days[i]] = {"小型低流動(土台)": w(x[s]) - b, "＋回転率上位2割": w(x[s & (to >= to[s].quantile(.8))]) - b, "＋グロース": w(x[s & G]) - b}
    Dd = pd.DataFrame(dist).T
    ev = {days[E(y)]: y for y in range(2019, 2026)}
    for col in Dd:
        o = Dd[col].drop(list(ev))
        print(col, f"ふだん 平均{o.mean():.2f} 標準偏差{o.std():.2f}", {y: f"{Dd[col][d]:+.2f}(上位{(o >= Dd[col][d]).mean() * 100:.0f}%)" for d, y in ev.items()})

    print("\n■ 回帰：当日リターン(%)を同時に説明(小型低流動の中・係数は1標準偏差あたり, 括弧はt値)")
    for y in range(2019, 2026):
        i = E(y); f = feats(i); s = screens(f)["小型低流動(土台)"]
        yv = (Cf.iloc[i] / Cf.iloc[i - 1] - 1)[s] * 100
        X = pd.DataFrame({"log時価総額": np.log(f.cap), "log売買代金": np.log(f.tv), "グロース": f.g.astype(float), "年初来騰落": f.ytd.clip(-.8, 2), "値動きsd": f.sd})[s]
        if y >= 2023:
            X["買い残/株数"] = f.mr[s]
        z = pd.concat([yv.rename("y"), X], axis=1).dropna()
        z["y"] = z.y.clip(z.y.quantile(.01), z.y.quantile(.99))
        for c in X:
            z[c] = z[c].clip(z[c].quantile(.01), z[c].quantile(.99)); z[c] = (z[c] - z[c].mean()) / z[c].std()
        M = np.column_stack([np.ones(len(z)), z[X.columns]]); XtX = np.linalg.inv(M.T @ M)
        b = XtX @ M.T @ z.y; e = z.y - M @ b
        se = np.sqrt(np.diag(XtX @ (M.T * e.values ** 2) @ M @ XtX))
        print(y, f"n={len(z)}", {c: f"{b[j]:+.2f}({b[j] / se[j]:+.1f})" for j, c in enumerate(X, 1)})
