# -*- coding: utf-8 -*-
"""25日線に近づいた株は、上に抜けるか・下に抜けるか・跳ね返るか(2026-12-20 本人と確定・全部推奨案)。

① 1件: その日の高値〜安値が25日線の98〜102%の帯にかかった日。帯にかかる日が続く間は同じ1回、5営業日以上空いたら別の回。
       どちら側から来たかは前日の終値で決める(前日終値が帯より上=上から、帯より下=下から)
② 判定(翌日から10営業日以内に、終値で先に起きたもの):
       上から来た: 25日線の+3%超=反発 / -3%未満=下抜け
       下から来た: 25日線の-3%未満=反発 / +3%超=上抜け
       どれも起きない=どちらでもない
③ 銘柄: 判定日より前20営業日の平均売買代金30億円以上・前日の時価総額500億円以上の全銘柄。
       前日の25日線が20営業日前より上=上向き、それ以外=下向き で分ける
④ 期間: 2005-01-04〜 と 2023-01-04〜(近づいた日が2026-11-30まで)。10日後・20日後の騰落率とTOPIX(1305、2008年前は日経平均)との差。
   比較: 同じ銘柄条件で、終値が25日線から±5%以上離れていた日(上側・下側、上向き・下向き別)
   25日線は値のある日だけで計算、1日45%超の動きが前75日〜後20日にある件は除外。
出力: docs/data_kensho_ma25bounce/cross.json
"""
import json, pickle, sys
from pathlib import Path
import numpy as np, pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ma25bounce import build_panel, ma_valid, shares_panel, bench_series, ROOT, OUT, END


def main():
    C, H, L, V = build_panel()
    idx = C.index
    ma25 = ma_valid(C, 25)
    ma25_20 = pd.DataFrame({c: ma25[c].dropna().shift(20) for c in C.columns}).reindex(idx)
    upward = (ma25 > ma25_20).shift(1, fill_value=False).fillna(False)
    tv20 = (C * V).shift(1).rolling(20, min_periods=15).mean()
    mcap = C * shares_panel(C)
    univ = ((tv20 >= 30e8) & (mcap.shift(1) >= 500e8)).fillna(False)
    band = ((L <= ma25 * 1.02) & (H >= ma25 * 0.98)).fillna(False)
    ret = C / C.ffill().shift(1) - 1
    jump = (ret.abs() > 0.45).astype(float)
    glitch = (jump.rolling(76, min_periods=1).max() > 0) | (jump[::-1].rolling(21, min_periods=1).max()[::-1] > 0)
    tpx, nk = bench_series()
    bcache = {}

    def bret(d0, k):
        key = (d0, k)
        if key not in bcache:
            s = tpx if d0 >= pd.Timestamp("2008-01-04") else nk
            a = s[s.index <= d0]; b = s[s.index > d0]
            bcache[key] = None if (not len(a) or len(b) < k) else b.iloc[k - 1] / a.iloc[-1] - 1
        return bcache[key]

    Ca, Ma, Ba, Ua, Wa, Ga = C.values, ma25.values, band.values, univ.values, upward.values, glitch.values
    start = idx.searchsorted(pd.Timestamp("2005-01-04"))
    events, comp = [], []
    for j in range(C.shape[1]):
        valid = np.where(~np.isnan(Ca[:, j]))[0]
        if len(valid) < 100:
            continue
        cv = Ca[valid, j]; mv = Ma[valid, j]
        last = -999
        for p in range(1, len(valid)):
            i = valid[p]
            if i < start or idx[i] > END:
                if Ba[i, j]:
                    last = p
                continue
            fw = {k: (cv[p + k] / cv[p] - 1) if p + k < len(valid) else None for k in (10, 20)}
            if Ba[i, j]:
                new = (p - last) >= 5
                last = p
                if not new or not Ua[i, j] or Ga[i, j]:
                    continue
                pc, pm = cv[p - 1], mv[p - 1]
                if np.isnan(pm):
                    continue
                side = "above" if pc > pm * 1.02 else ("below" if pc < pm * 0.98 else None)
                if side is None:
                    continue
                res, days = "none", None
                for q in range(1, 11):
                    if p + q >= len(valid):
                        res = "short"; break
                    cc, mm = cv[p + q], mv[p + q]
                    if cc > mm * 1.03:
                        res = "bounce" if side == "above" else "breakup"; days = q; break
                    if cc < mm * 0.97:
                        res = "breakdown" if side == "above" else "bounce"; days = q; break
                d0 = idx[i]
                events.append({"code": C.columns[j], "day": d0.strftime("%Y-%m-%d"), "side": side, "up": bool(Wa[i, j]),
                               "res": res, "days": days, "r10": fw[10], "r20": fw[20],
                               "b10": bret(d0, 10) if fw[10] is not None else None, "b20": bret(d0, 20) if fw[20] is not None else None})
            elif Ua[i, j] and not Ga[i, j] and not np.isnan(mv[p]):
                g = cv[p] / mv[p] - 1
                if abs(g) >= 0.05 and fw[10] is not None:
                    d0 = idx[i]
                    comp.append((d0, "above" if g > 0 else "below", bool(Wa[i, j]), fw[10], fw[20], bret(d0, 10), bret(d0, 20) if fw[20] is not None else None))
        if j % 500 == 0:
            print(j, len(events), len(comp), flush=True)
    ev = pd.DataFrame(events); ev["day"] = pd.to_datetime(ev["day"])
    cp = pd.DataFrame(comp, columns=["day", "side", "up", "r10", "r20", "b10", "b20"])
    pickle.dump((ev, cp), open(ROOT / "cache_period" / "ma25c_events.pkl", "wb"))
    summarize(ev, cp)


RES = ("breakup", "breakdown", "bounce", "none")


def stats(df, comp=False):
    o = {"n": int(len(df))}
    if not comp:
        dec = df[df["res"] != "short"]
        for r in RES:
            o[r] = round(float((dec["res"] == r).mean() * 100), 1) if len(dec) else None
    for k in (10, 20):
        x = df[f"r{k}"].dropna().astype(float); b = df.loc[x.index, f"b{k}"].astype(float); m = b.notna()
        o[f"r{k}_mean"] = round(float(x.mean() * 100), 2) if len(x) else None
        o[f"r{k}_med"] = round(float(x.median() * 100), 2) if len(x) else None
        o[f"x{k}_mean"] = round(float((x[m] - b[m]).mean() * 100), 2) if m.any() else None
        o[f"x{k}_beat"] = round(float(((x[m] - b[m]) > 0).mean() * 100), 1) if m.any() else None
    return o


def summarize(ev, cp):
    out = {"generated": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"), "periods": {}}
    for name, st in (("2005", "2005-01-04"), ("2023", "2023-01-04")):
        e = ev[ev["day"] >= st]; c = cp[cp["day"] >= st]
        p = {}
        for side in ("above", "below"):
            for up in (True, False):
                key = f"{side}_{'up' if up else 'down'}"
                es = e[(e["side"] == side) & (e["up"] == up)]
                cs = c[(c["side"] == side) & (c["up"] == up)]
                p[key] = {"ev": stats(es), "comp": stats(cs, comp=True),
                          "by_res": {r: stats(es[es["res"] == r]) for r in RES}}
                s = p[key]["ev"]
                print(f"[{name}] {key}: {s['n']}件 上抜け{s['breakup']} 下抜け{s['breakdown']} 反発{s['bounce']} なし{s['none']} | 10日後{s['r10_mean']} 対TOPIX{s['x10_mean']} | 比較{p[key]['comp']['n']}件 対TOPIX{p[key]['comp']['x10_mean']}")
        out["periods"][name] = p
    out["by_year"] = {}
    for side in ("above", "below"):
        for y in sorted(ev["day"].dt.year.unique()):
            out["by_year"].setdefault(side, {})[str(y)] = stats(ev[(ev["side"] == side) & (ev["day"].dt.year == y)])
    json.dump(out, open(OUT / "cross.json", "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "summary":
        summarize(*pickle.load(open(ROOT / "cache_period" / "ma25c_events.pkl", "rb")))
    else:
        main()
