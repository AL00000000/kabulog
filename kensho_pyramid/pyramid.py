# -*- coding: utf-8 -*-
"""新新高値×パーフェクトオーダーで入り、終値が25日線を割るまで「買い増し」を続けたらどうなるか。

1シグナルごとに自己資金1(=100万円)を割り当て、独立に計算する(シグナル同士の資金の取り合いは見ない)。
- 買い: 各パターンの予定どおり、その日の終値で買う(シグナル当日も)。
- 売り: シグナル翌日以降、終値 < 25日線 になった日の終値で全部売る。データ末(2026-11-30)まで割れなければ時価評価。
- 信用: 買った額の合計が自己資金1を超えた分は借金とみなし、年2.8%の金利(営業日割り)を引く。上限は自己資金の3倍。
- 比べる物差し: 同じ日に同じ金額でTOPIX(1305。2008年より前は日経平均)を買い、同じ日に売ったときの損益。

入力: cache_period/ss_panel.pkl(終値・高値・出来高、2000年〜の日足パネル)、
      cache_period/ss_bt_signals.json(新新高値×PO×業績、2023-07〜2026-11、131件)
出力: docs/data_kensho_pyramid/summary.json
保有中に1日で45%以上動いた取引は、日足の値の飛び(株式分割の未調整)とみなして除く。
"""
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "data_kensho_pyramid"
RATE = 0.028 / 245
CAP = 3.0

# パターン: (キー, 名前, 説明, 関数(k=買ってから何営業日目, st=状態) -> その日に買う額)
def lump(k, st): return 1.0 if k == 0 else 0
def even(n): return lambda k, st: 1.0 / n if k < n else 0
def every(step, unit, cap): return lambda k, st: unit if k % step == 0 and st["cost"] + 1e-9 < cap else 0
def gain(step, unit, cap):
    return lambda k, st: unit if k == 0 or (k % step == 0 and st["p"] > st["avg"] and st["cost"] + 1e-9 < cap) else 0
def newhi(unit, cap):
    return lambda k, st: unit if k == 0 or (st["p"] > st["mx"] and st["cost"] + 1e-9 < cap) else 0

PATS = [
    ("lump", "一括（当日に全額）", "シグナルの日に自己資金を全部買う。前回のバックテストと同じ", lump, 1),
    ("even5", "5日で買い切り", "毎日1/5ずつ・5営業日で全額", even(5), 1),
    ("even10", "10日で買い切り", "毎日1/10ずつ・10営業日で全額", even(10), 1),
    ("even20", "20日で買い切り", "毎日1/20ずつ・20営業日で全額", even(20), 1),
    ("d1x3", "毎日0.1ずつ・信用で3倍まで", "割れない限り毎日0.1を買う。10日で現物分、30日で信用3倍の上限", every(1, 0.1, 3), 3),
    ("d1x3f", "毎日0.2ずつ・信用で3倍まで", "毎日0.2。5日で現物分、15日で上限", every(1, 0.2, 3), 3),
    ("w5x3", "5日ごとに0.25・信用で3倍まで", "週1回0.25。20日で現物分、60日(約3か月)で上限", every(5, 0.25, 3), 3),
    ("w10x3", "10日ごとに0.5・信用で3倍まで", "2週に1回0.5。20日で現物分、60日で上限", every(10, 0.5, 3), 3),
    ("gain5x3", "含み益のときだけ5日ごとに0.25・3倍まで", "最初0.25。以後5日ごとに、終値が平均取得単価より上なら0.25足す", gain(5, 0.25, 3), 3),
    ("hi025x3", "高値を更新した日に0.25・3倍まで", "最初0.25。買ってからの最高終値を更新した日に0.25足す", newhi(0.25, 3), 3),
]


def load():
    C, H, V = pickle.load(open(ROOT / "cache_period" / "ss_panel.pkl", "rb"))
    # 値が抜けた日(売買なし・取得漏れ)があると素直なrollingは25日間NaNになり、25日線割れを見逃す。
    # 値のある日だけで25本の平均を取る
    ma25 = pd.DataFrame({c: C[c].dropna().rolling(25, min_periods=25).mean() for c in C.columns}).reindex(C.index)
    tpx = pd.Series({pd.Timestamp(d): v for d, v in json.loads((ROOT / "kensho_po" / "data" / "1305.json").read_text())})
    nk = pd.Series({pd.Timestamp(d): v for d, v in json.loads((ROOT / "kensho_po" / "data" / "n225_long.json").read_text())})
    # 1305は2026-03末に値の飛び(1/10)がないか中央値で掃除
    med = tpx.rolling(5, center=True, min_periods=1).median()
    tpx = tpx[(tpx / med - 1).abs() < 0.2]
    return C, ma25, tpx, nk


def run(code, day, C, ma25, bench, fn):
    s = C[code]
    i0 = s.index.get_loc(pd.Timestamp(day))
    st = {"sh": 0.0, "cost": 0.0, "avg": 0.0, "p": 0.0, "mx": 0.0, "int": 0.0, "bsh": 0.0}
    k = 0
    exit_d = None
    glitch = False
    prev = None
    min_mr = 9.9
    for t in range(i0, len(s)):
        p = s.iloc[t]
        if np.isnan(p):
            continue
        d = s.index[t]
        b = bench.asof(d)
        st["p"] = p
        if prev and abs(p / prev - 1) >= 0.45:
            glitch = True       # 分割の未調整など、日足の値の飛び
        prev = p
        if t > i0 and p < ma25[code].iloc[t]:
            exit_d = d
            break
        a = fn(k, st)
        if a:
            a = min(a, CAP - st["cost"]) if st["cost"] < CAP else 0
        if a > 0:
            st["sh"] += a / p
            st["bsh"] += a / b
            st["cost"] += a
            st["avg"] = st["cost"] / st["sh"]
        st["mx"] = max(st["mx"], p)
        st["int"] += max(0.0, st["cost"] - 1) * RATE
        if st["cost"] > 1 + 1e-6:      # 信用の維持率(自己資金+評価損益)/建玉
            min_mr = min(min_mr, (1 + st["sh"] * p - st["cost"] - st["int"]) / st["cost"])
        k += 1
    partial = exit_d is None
    if partial:
        exit_d = s.dropna().index[-1]
    p = s.asof(exit_d)
    b = bench.asof(exit_d)
    pnl = st["sh"] * p - st["cost"] - st["int"]
    bpnl = st["bsh"] * b - st["cost"]
    return {"pnl": pnl, "bpnl": bpnl, "cost": st["cost"], "days": k, "partial": partial,
            "exit": exit_d.strftime("%Y-%m-%d"), "min_mr": None if min_mr > 9 else min_mr, "int": st["int"], "glitch": glitch}


SETS = [
    ("short", "新新高値×PO×業績（2023-07〜2026-11）", "cache_period/ss_bt_signals.json", 5),
    ("long", "新新高値×PO・株価条件だけ（2005〜2026-11）", "cache_period/pyr_signals_long.json", 0.05),
]


def summarize(sigs, res, topn):
    base = sorted(res["lump"], key=lambda r: -r["pnl"])
    k = topn if isinstance(topn, int) else max(1, round(len(base) * topn))
    top = {(r["code"], r["day"]) for r in base[:k]}
    o_all = {"n": len(sigs), "period": [min(s["day"] for s in sigs), max(s["day"] for s in sigs)], "top_k": k,
             "top": [[r["code"], r["day"], r["exit"], round(r["pnl"] * 100, 1)] for r in base[:min(k, 10)]], "pats": []}
    lumpt = np.array([r["pnl"] for r in res["lump"]])
    for key, nm, desc, fn, cap in PATS:
        rows = res[key]
        pnl = np.array([r["pnl"] for r in rows]); bp = np.array([r["bpnl"] for r in rows])
        cost = np.array([r["cost"] for r in rows])
        ist = np.array([(r["code"], r["day"]) in top for r in rows])
        mr = [r["min_mr"] for r in rows if r["min_mr"] is not None]
        # 同時に持っていた件数の最大(1件100万円なら必要な自己資金はこの×100万円)
        ev = sorted([(r["day"], 1) for r in rows] + [(r["exit"], -1) for r in rows], key=lambda x: (x[0], x[1]))
        cur = mx = 0
        for _, e in ev:
            cur += e; mx = max(mx, cur)
        ex = pnl.sum() - bp.sum()
        o = {"key": key, "name": nm, "desc": desc, "cap": cap,
             "sum": round(pnl.sum() * 100, 1), "sum_b": round(bp.sum() * 100, 1), "excess": round(ex * 100, 1),
             "mean": round(pnl.mean() * 100, 2), "med": round(float(np.median(pnl)) * 100, 2),
             "win": round(float((pnl > 0).mean()) * 100, 1),
             "top": round(pnl[ist].sum() * 100, 1), "top_share": round(pnl[ist].sum() / lumpt[ist].sum() * 100, 1),
             "rest": round(pnl[~ist].sum() * 100, 1), "rest_b": round(bp[~ist].sum() * 100, 1),
             "worst": round(pnl.min() * 100, 1),
             "avg_cost": round(cost.mean(), 2), "eff": round(ex * 100 / cost.mean(), 1),
             "interest": round(sum(r["int"] for r in rows) * 100, 1),
             "mr_below30": sum(1 for x in mr if x < 0.3), "min_mr": round(min(mr) * 100, 1) if mr else None,
             "max_open": mx, "years": {}}
        for y in sorted({r["day"][:4] for r in rows}):
            m = np.array([r["day"][:4] == y for r in rows])
            o["years"][y] = {"n": int(m.sum()), "sum": round(pnl[m].sum() * 100, 1), "sum_b": round(bp[m].sum() * 100, 1)}
        o["trades"] = [[r["code"], r["day"], r["exit"], r["days"], round(r["cost"], 2), round(r["pnl"] * 100, 1),
                        round(r["bpnl"] * 100, 1), r["partial"]] for r in rows]
        o_all["pats"].append(o)
        print(f'{nm:24s} 合計{o["sum"]:8.1f} 同額TOPIX{o["sum_b"]:7.1f} 超過{o["excess"]:7.1f} 建玉1あたり{o["eff"]:6.1f} 中央{o["med"]:6.2f}% 勝率{o["win"]:5.1f} 上位{o["top"]:7.1f}({o["top_share"]:5.1f}%) 残り{o["rest"]:7.1f}(TOPIX{o["rest_b"]:6.1f}) 最悪{o["worst"]:6.1f} 建玉{o["avg_cost"]} 維持率<30%:{o["mr_below30"]} 同時{mx}', flush=True)
    return o_all


def main():
    C, ma25, tpx, nk = load()
    out = {"generated": pd.Timestamp.now().strftime("%Y-%m-%d"), "data_end": C.index[-1].strftime("%Y-%m-%d"),
           "pats_def": [[k, n, d, c] for k, n, d, f, c in PATS], "sets": {}}
    for skey, slabel, fn_, topn in SETS:
        sigs = json.loads((ROOT / fn_).read_text())
        print("==", slabel, len(sigs))
        # 保有中に1日で45%以上動いた取引は日足の値の飛び(分割の未調整)とみなして除く。売る日はどのパターンも同じ
        chk = [run(sg["code"], sg["day"], C, ma25, nk, lump)["glitch"] for sg in sigs]
        drop = [sg["code"] + " " + sg["day"] for sg, g in zip(sigs, chk) if g]
        sigs = [sg for sg, g in zip(sigs, chk) if not g]
        print("値の飛びで除外", len(drop), drop[:20])
        res = {}
        for key, nm, desc, fn, cap in PATS:
            rows = []
            for sg in sigs:
                r = run(sg["code"], sg["day"], C, ma25, tpx if sg["day"] >= "2008-01-07" else nk, fn)
                r.update(code=sg["code"], day=sg["day"])
                rows.append(r)
            res[key] = rows
        o = summarize(sigs, res, topn)
        o["label"] = slabel
        o["dropped"] = drop
        out["sets"][skey] = o
    import csv
    with (ROOT / "sector33.csv").open(encoding="utf-8-sig") as fh:
        nm = {r["コード"]: r.get("銘柄名", "") for r in csv.DictReader(fh)}
    codes = {t[0] for o in out["sets"].values() for p in o["pats"] for t in p["trades"]}
    out["names"] = {c: nm.get(c, "") for c in sorted(codes)}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    main()
