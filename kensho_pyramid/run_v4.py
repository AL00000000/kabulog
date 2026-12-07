# -*- coding: utf-8 -*-
"""第4版(上場来高値+PO 5/25/75 で入る)を計算して portfolio.json に足す。売り・買い増し・信用・資金は第3版と同じ。
損切り・売りの後は、次に条件(上場来高値+PO+売買代金+時価総額)を満たした日に入る(=損切りした日の高値も超えている)。
単独運用: 銘柄ごとに、入った日→売った日を1件とし、売った後の次の条件の日をまた1件として、それぞれ1,000万円で計算。
"""
import json
import numpy as np
import pandas as pd
import sys
import portfolio as P

ROOT = P.ROOT


def main():
    C, ma25, tpx, nk = P.load()
    P.simulate.Cf = C.ffill()
    P.simulate.ath = {}
    chg = C.pct_change(fill_method=None).abs() >= 0.45
    idx = C.index
    raw = json.loads((ROOT / "cache_period" / "pyr_signals_v4.json").read_text())
    tr, drop = [], set()
    for d, cs in sorted(raw.items()):
        i0 = idx.get_loc(pd.Timestamp(d))
        for c in cs:
            if chg[c].iloc[i0 + 1:i0 + 501].any():
                drop.add(c)
                continue
            tr.append({"code": c, "day": d})
    print("候補の日", len(tr), "値の飛びで除いた銘柄", sorted(drop), flush=True)
    out = json.loads((P.OUT / "portfolio.json").read_text(encoding="utf8"))
    EX4 = {"v4pct10": ("pct10", "第4版：上場来高値＋PO（5・25・75日線）で入る・1/3は買値−10%", 0),
           "v4ma50": ("ma50", "第4版：上場来高値＋PO（5・25・75日線）で入る・1/3は50日線", 0),
           "v4pct10g3": ("pct10", "第4版＋3日猶予：買い切った後は、25日線を割っても3日以内に終値で戻せば売らない", 3)}
    only = sys.argv[1:]
    if only:
        EX4 = {k: v for k, v in EX4.items() if k in only}
    P.simulate.streak = P.below_streak(C, ma25)
    import csv
    with (ROOT / "sector33.csv").open(encoding="utf-8-sig") as fh:
        nm = {r["コード"]: r.get("銘柄名", "") for r in csv.DictReader(fh)}
    for vk, (ex, label, g) in EX4.items():
        P.simulate.grace = g
        out["exits"][vk] = label
        for mode in ("A", "B"):
            for mg in (True, False):
                key = f"{vk}_{mode}{'m' if mg else 'c'}"
                rec, closed, _ = P.simulate(C, ma25, tr, mode, mg, exit_rule=ex)
                eq = pd.Series({pd.Timestamp(r[0]): r[1] for r in rec})
                npos = [r[2] for r in rec]
                imax = int(np.argmax(npos))
                dd = float((eq / eq.cummax() - 1).min())
                expo = [r[3] for r in rec if r[3] is not None]
                st = [c["buys"] for c in closed]
                out["runs"][key] = {"rec": rec, "max_pos": npos[imax], "max_pos_day": rec[imax][0], "final": rec[-1][1],
                                    "mdd": round(dd * 100, 1), "expo": round(float(np.mean(expo)), 3), "n_trades": len(closed),
                                    "stage": {i: st.count(i) for i in (1, 2, 3)}, "n_re": None}
                print(key, "最終", rec[-1][1], "最大銘柄数", npos[imax], rec[imax][0], "最大下落", round(dd * 100, 1),
                      "建玉", round(float(np.mean(expo)), 2), "段階", out["runs"][key]["stage"], "取引", len(closed), flush=True)
        # 単独: 銘柄ごとのエピソード
        bycode = {}
        for t in tr:
            bycode.setdefault(t["code"], []).append(t)
        rows = {"m": [], "c": []}
        for code, ts in bycode.items():
            nxt = "0000"
            for t in ts:
                if t["day"] <= nxt:
                    continue
                for mg in (True, False):
                    rec, closed, series = P.simulate(C, ma25, [t], "B", mg, single=True, log=mg, exit_rule=ex)
                    c = closed[0]
                    e = c["exit"] or C.index[-1].strftime("%Y-%m-%d")
                    b = P.bench_ret(tpx, t["day"], e)
                    r = {"code": code, "entry": t["day"], "exit": e, "open": c["exit"] is None, "days": len(rec), "n_re": 0,
                         "ret": round(rec[-1][1] / P.INIT * 100 - 100, 2), "buys": c["buys"], "max_m": c["max_m"],
                         "tpx": None if b is None else round(b * 100, 2), "nk": round(P.bench_ret(nk, t["day"], e) * 100, 2)}
                    if mg:
                        r["events"], r["series"] = c["events"], series
                        nxt = e
                    rows["m" if mg else "c"].append(r)
        for k, rs in rows.items():
            v = np.array([r["ret"] for r in rs])
            print("単独", vk, k, len(v), "平均", round(v.mean(), 2), "中央値", round(float(np.median(v)), 2), "勝率", round(float((v > 0).mean()) * 100, 1), flush=True)
        best, yrs = [], set()
        for r in sorted(rows["m"], key=lambda r: -r["ret"]):
            if r["entry"][:4] in yrs or r["open"]:
                continue
            best.append(r); yrs.add(r["entry"][:4])
            if len(best) == 5:
                break
        exs = []
        for r in best:
            i0 = C.index.get_loc(pd.Timestamp(r["entry"])); i1 = C.index.get_loc(pd.Timestamp(r["exit"]))
            w = C.index[max(0, i0 - 30): min(len(C.index), i1 + 15)]
            e = {k: v for k, v in r.items() if k != "series"}
            e["chart"] = [[d.strftime("%Y-%m-%d"), None if np.isnan(C.at[d, r["code"]]) else round(float(C.at[d, r["code"]]), 2),
                           None if np.isnan(ma25.at[d, r["code"]]) else round(float(ma25.at[d, r["code"]]), 2),
                           None if np.isnan(P.load.ma50.at[d, r["code"]]) else round(float(P.load.ma50.at[d, r["code"]]), 2)] for d in w]
            e["series"] = [[x[0], round(float(x[3]), 2) if x[3] else None, round(x[4], 1), round(x[5], 1)] for x in r["series"]]
            exs.append(e)
        out["examples"][vk] = exs
        for k in rows:
            for r in rows[k]:
                r.pop("series", None); r.pop("events", None)
        out["single"][vk] = rows
        for t in tr:
            out["names"].setdefault(t["code"], nm.get(t["code"], ""))
    out["n_v4"] = len(tr)
    (P.OUT / "portfolio.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":"), default=str), encoding="utf8")


if __name__ == "__main__":
    main()
