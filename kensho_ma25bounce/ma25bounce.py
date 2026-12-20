# -*- coding: utf-8 -*-
"""上昇トレンド銘柄が25日線付近まで下げたとき、反発する割合の検証(2026-12-20 本人と確定したルール・全部推奨案)。

① 抽出: 前日時点で 5日線 > 25日線 > 75日線(パーフェクトオーダー) かつ 25日線が上向き(20営業日前の値より上)
        かつ 判定日より前20営業日の平均売買代金30億円以上 かつ 時価総額500億円以上
② 付近: その日の安値が25日線の±2%以内(98%〜102%)。一時割れも含む。2%より深く割った日は「付近」に入れない
③ 反発: タッチした日の翌日から10営業日以内に、タッチ前20営業日の高値を終値で上回る(成功)。
        それより先に終値が25日線の98%を下回ったら失敗。どちらも起きなければ「どちらでもない」
④ 回数: 毎回数える。タッチ日が続く間は同じ1回。前回のタッチから5営業日以上空いたら別の回。
        上昇トレンド(①の条件)が途切れずに続いている間の何回目かを記録
⑤ 期間: 2005-01-04〜 と 2023-01-04〜(どちらも 2026-11-30 のタッチまで。結果は先の日足がある分だけ)
⑥ 比較: (A) ①を満たし、終値が25日線より5%以上上の日  (C) 同じ日数のTOPIX(1305、2008年より前は日経平均)
⑦ 25日線は終値の単純平均・値のある日だけで計算。1日45%超の動き(分割の未調整など)が前75日〜後20日にある件は除外
注意: 日足パネルは今も上場している銘柄だけ(生き残りバイアス)。時価総額は株式数の履歴が無い期間は最古の値で代用。
出力: docs/data_kensho_ma25bounce/summary.json
"""
import json, os, pickle
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache_period" / "ma25b_panel.pkl"
OUT = ROOT / "docs" / "data_kensho_ma25bounce"
END = pd.Timestamp("2026-11-30")


def build_panel():
    if CACHE.exists():
        return pickle.load(open(CACHE, "rb"))
    B = ROOT / "kensho_yearly" / "data" / "bars"
    H, L, C, V = {}, {}, {}, {}
    for f in os.listdir(B):
        b = [x for x in json.load(open(B / f)) if x[4]]
        if len(b) < 130:
            continue
        idx = pd.to_datetime([x[0] for x in b]); k = f[:-5]
        C[k] = pd.Series([x[4] for x in b], index=idx)
        H[k] = pd.Series([x[2] or x[4] for x in b], index=idx)
        L[k] = pd.Series([x[3] or x[4] for x in b], index=idx)
        V[k] = pd.Series([x[5] or 0 for x in b], index=idx)
    C = pd.DataFrame(C); H = pd.DataFrame(H).reindex(C.index); L = pd.DataFrame(L).reindex(C.index); V = pd.DataFrame(V).reindex(C.index)
    d = C.index
    cnt = C.notna().sum(axis=1); med = cnt.rolling(21, center=True, min_periods=1).median()
    keep = (cnt >= med * 0.8) & ~(((d.month == 12) & (d.day == 31)) | ((d.month == 1) & (d.day <= 3)))
    C, H, L, V = C[keep], H[keep], L[keep], V[keep]
    # 単発の異常値を除く(ss_po_year.py と同じ)
    pm = C.shift(1).rolling(5, min_periods=3).median(); nm = C[::-1].shift(1).rolling(5, min_periods=3).median()[::-1]
    bad = ((C / pm - 1).abs() > 0.5) & ((C / nm - 1).abs() > 0.5) & ((pm / nm - 1).abs() < 0.3)
    C = C.mask(bad); H = H.mask(bad | ((H / C) > 1.5)); L = L.mask(bad | ((L / C) < 0.5))
    out = (C, H, L, V)
    pickle.dump(out, open(CACHE, "wb"))
    return out


def ma_valid(C, n):
    return pd.DataFrame({c: C[c].dropna().rolling(n, min_periods=n).mean() for c in C.columns}).reindex(C.index)


def shares_panel(C):
    now = json.load(open(ROOT / "kensho_yearly" / "data" / "shares_now.json"))
    D = ROOT / "kensho_yearly" / "data" / "shares_hist"
    cols = {}
    for c in C.columns:
        p = D / f"{c}.json"
        h = json.load(open(p)) if p.exists() else []
        if h:
            s = pd.Series({pd.Timestamp(a): v for a, v in h}).sort_index()
            s = s[~s.index.duplicated(keep="last")]
            cols[c] = s.reindex(C.index.union(s.index)).ffill().bfill().reindex(C.index)
        elif now.get(c):
            cols[c] = pd.Series(float(now[c]), index=C.index)
    return pd.DataFrame(cols).reindex(columns=C.columns)


def bench_series():
    rd = lambda f: pd.Series({pd.Timestamp(d): v for d, v in json.load(open(ROOT / "kensho_po" / "data" / f))}).sort_index()
    tpx, nk = rd("1305.json"), rd("n225_long.json")
    med = tpx.rolling(5, center=True, min_periods=1).median()
    tpx = tpx[(tpx / med - 1).abs() < 0.2]
    return tpx, nk


def main():
    C, H, L, V = build_panel()
    idx = C.index
    print("panel", C.shape, idx[0].date(), idx[-1].date(), flush=True)
    ma5, ma25, ma75 = ma_valid(C, 5), ma_valid(C, 25), ma_valid(C, 75)
    # 25日線20本前(値のある日で数える)
    ma25_20 = pd.DataFrame({c: ma25[c].dropna().shift(20) for c in C.columns}).reindex(idx)
    tv20 = (C * V).shift(1).rolling(20, min_periods=15).mean()
    S = shares_panel(C)
    mcap = C * S
    up = (ma5 > ma25) & (ma25 > ma75) & (ma25 > ma25_20)
    cond = up.shift(1, fill_value=False) & (tv20 >= 30e8) & (mcap.shift(1) >= 500e8)
    near = (L >= ma25 * 0.98) & (L <= ma25 * 1.02)
    far = C >= ma25 * 1.05
    ret = C / C.ffill().shift(1) - 1
    jump = (ret.abs() > 0.45).astype(float)
    # 前75日〜後20日に飛びがあるか
    jb = jump.rolling(76, min_periods=1).max()
    jf = jump[::-1].rolling(21, min_periods=1).max()[::-1]
    glitch = (jb > 0) | (jf > 0)
    hi20 = H.shift(1).rolling(20, min_periods=15).max()
    tpx, nk = bench_series()

    Ca, Ma, Ga, Ha = C.values, ma25.values, glitch.values, hi20.values
    CondA, NearA, FarA = cond.fillna(False).values, near.fillna(False).values, far.fillna(False).values
    UpPrev = up.shift(1, fill_value=False).fillna(False).values
    n_days, n_cols = Ca.shape

    def bench_ret(d0, k):
        s = tpx if d0 >= pd.Timestamp("2008-01-04") else nk
        a = s[s.index <= d0]
        b = s[s.index > d0]
        if not len(a) or len(b) < k:
            return None
        return b.iloc[k - 1] / a.iloc[-1] - 1

    bcache = {}
    def bret(i, k):
        key = (i, k)
        if key not in bcache:
            bcache[key] = bench_ret(idx[i], k)
        return bcache[key]

    events, comp = [], []
    for j in range(n_cols):
        code = C.columns[j]
        valid = np.where(~np.isnan(Ca[:, j]))[0]
        if len(valid) < 100:
            continue
        pos = {i: p for p, i in enumerate(valid)}
        last_touch = -999
        run_count = 0
        for p, i in enumerate(valid):
            if idx[i] < pd.Timestamp("2005-01-04") or idx[i] > END:
                if not UpPrev[i, j]:
                    run_count = 0
                continue
            if not UpPrev[i, j]:
                run_count = 0
            is_touch = NearA[i, j]
            if is_touch:
                new_ep = (p - last_touch) >= 5
                last_touch = p
                if not (new_ep and CondA[i, j]) or Ga[i, j]:
                    continue
                run_count += 1
                c0, h20 = Ca[i, j], Ha[i, j]
                res, days = "none", None
                for q in range(1, 11):
                    if p + q >= len(valid):
                        res = "short"; break
                    ii = valid[p + q]
                    cc, mm = Ca[ii, j], Ma[ii, j]
                    if not np.isnan(h20) and cc > h20:
                        res, days = "win", q; break
                    if not np.isnan(mm) and cc < mm * 0.98:
                        res, days = "lose", q; break
                fw = {}
                for k in (5, 10, 20):
                    if p + k < len(valid):
                        fw[k] = Ca[valid[p + k], j] / c0 - 1
                events.append({"code": code, "day": idx[i].strftime("%Y-%m-%d"), "n": run_count, "res": res, "days": days,
                               "r5": fw.get(5), "r10": fw.get(10), "r20": fw.get(20),
                               "b5": bret(i, 5) if 5 in fw else None, "b10": bret(i, 10) if 10 in fw else None, "b20": bret(i, 20) if 20 in fw else None,
                               "gap": round((c0 / Ma[i, j] - 1) * 100, 2)})
            elif CondA[i, j] and FarA[i, j] and not Ga[i, j]:
                c0, h20 = Ca[i, j], Ha[i, j]
                res = "none"
                for q in range(1, 11):
                    if p + q >= len(valid):
                        res = "short"; break
                    ii = valid[p + q]
                    cc, mm = Ca[ii, j], Ma[ii, j]
                    if not np.isnan(h20) and cc > h20:
                        res = "win"; break
                    if not np.isnan(mm) and cc < mm * 0.98:
                        res = "lose"; break
                fw = {}
                for k in (5, 10, 20):
                    if p + k < len(valid):
                        fw[k] = Ca[valid[p + k], j] / c0 - 1
                comp.append((idx[i], res, fw.get(5), fw.get(10), fw.get(20),
                             bret(i, 5) if 5 in fw else None, bret(i, 10) if 10 in fw else None, bret(i, 20) if 20 in fw else None))
        if j % 500 == 0:
            print(j, len(events), len(comp), flush=True)

    ev = pd.DataFrame(events); ev["day"] = pd.to_datetime(ev["day"])
    cp = pd.DataFrame(comp, columns=["day", "res", "r5", "r10", "r20", "b5", "b10", "b20"])
    pickle.dump((ev, cp), open(ROOT / "cache_period" / "ma25b_events.pkl", "wb"))
    summarize(ev, cp)


def stats(df):
    o = {"n": int(len(df))}
    dec = df[df["res"].isin(["win", "lose", "none"])]
    o["n_dec"] = int(len(dec))
    for r in ("win", "lose", "none"):
        o[r] = round(float((dec["res"] == r).mean() * 100), 1) if len(dec) else None
    for k in (5, 10, 20):
        x = df[f"r{k}"].dropna().astype(float); b = df.loc[x.index, f"b{k}"].astype(float)
        m = b.notna()
        o[f"r{k}_mean"] = round(float(x.mean() * 100), 2) if len(x) else None
        o[f"r{k}_med"] = round(float(x.median() * 100), 2) if len(x) else None
        o[f"r{k}_up"] = round(float((x > 0).mean() * 100), 1) if len(x) else None
        o[f"b{k}_mean"] = round(float(b[m].mean() * 100), 2) if m.any() else None
        o[f"x{k}_mean"] = round(float((x[m] - b[m]).mean() * 100), 2) if m.any() else None
        o[f"x{k}_beat"] = round(float(((x[m] - b[m]) > 0).mean() * 100), 1) if m.any() else None
    return o


def summarize(ev, cp):
    OUT.mkdir(parents=True, exist_ok=True)
    res = {"generated": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"), "periods": {}}
    for name, st in (("2005", "2005-01-04"), ("2023", "2023-01-04")):
        e = ev[ev["day"] >= st]; c = cp[cp["day"] >= st]
        p = {"touch": stats(e), "comp": stats(c),
             "by_n": {lab: stats(e[f(e["n"])]) for lab, f in (("1回目", lambda s: s == 1), ("2回目", lambda s: s == 2), ("3回目以降", lambda s: s >= 3))},
             "by_gap": {lab: stats(e[f(e["gap"])]) for lab, f in (("終値が25日線より上", lambda s: s >= 0), ("終値が25日線より下", lambda s: s < 0))},
             "by_year": {str(y): stats(e[e["day"].dt.year == y]) for y in sorted(e["day"].dt.year.unique())}}
        res["periods"][name] = p
        t = p["touch"]; k = p["comp"]
        print(f"[{name}〜] タッチ{t['n']}件 成功{t['win']}% 失敗{t['lose']}% どちらでもない{t['none']}% | 10日後平均{t['r10_mean']}% 対TOPIX{t['x10_mean']}% | 比較(+5%以上上){k['n']}件 成功{k['win']}% 10日後{k['r10_mean']}% 対TOPIX{k['x10_mean']}%")
        for lab, s in p["by_n"].items():
            print(f"   {lab}: {s['n']}件 成功{s['win']}% 失敗{s['lose']}% 10日後対TOPIX{s['x10_mean']}% 20日後対TOPIX{s['x20_mean']}%")
    ev2 = ev.copy(); ev2["day"] = ev2["day"].dt.strftime("%Y-%m-%d")
    res["recent"] = ev2.sort_values("day").tail(300).replace({np.nan: None}).to_dict("records")
    json.dump(res, open(OUT / "summary.json", "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "summary":
        ev, cp = pickle.load(open(ROOT / "cache_period" / "ma25b_events.pkl", "rb"))
        summarize(ev, cp)
    else:
        main()
