# -*- coding: utf-8 -*-
"""本人が挙げた「大型でめっちゃ伸びた銘柄」を、各版のルールで取れていたか・売った後に指をくわえて見ていないかを調べる。
対象(本人指定 2026-12-07): エムスリー(2020年)、日本郵船など海運(2021年。商船三井・川崎汽船も参考に)、三菱重工(2022年)、フジクラ(2023〜24年)、キオクシア(2025年)
期間(Claudeが決めた): 挙げられた年の最初の営業日 → その後2026-11-30までで終値が最も高かった日
計算: その銘柄だけを1,000万円で運用(シグナルは期間の1年前から拾う=期間の前から持っていた分も数える)。現金の範囲(パターンB)。
出力: docs/data_kensho_pyramid/bigcheck.json
"""
import json
import numpy as np
import pandas as pd
import portfolio as P

ROOT = P.ROOT
TARGETS = [("2413", "2020"), ("9101", "2021"), ("9104", "2021"), ("9107", "2021"), ("7011", "2022"), ("5803", "2023"), ("285A", "2025")]
VERS = {"ma25": ("ma25", "v2", False), "pct10": ("pct10", "v3", True), "ma50": ("ma50", "v3", True),
        "v4pct10": ("pct10", "v4", False), "v4ma50": ("ma50", "v4", False),
        "v4pct10g3": ("pct10", "v4", False)}


def main():
    C, ma25, tpx, nk = P.load()
    P.simulate.Cf = C.ffill()
    P.simulate.streak = P.below_streak(C, ma25)
    P.simulate.ath = json.loads((ROOT / "cache_period" / "pyr_ath_v2.json").read_text())
    s2 = json.loads((ROOT / "cache_period" / "pyr_signals_v2.json").read_text())
    s4 = json.loads((ROOT / "cache_period" / "pyr_signals_v4.json").read_text())
    res = []
    for code, y in TARGETS:
        x = C[code].dropna()
        w = x[f"{y}-01-01":]
        a, b = w.index[0], w.idxmax()
        hold_ret = float(x[b] / x[a] - 1)
        item = {"code": code, "year": y, "from": a.strftime("%Y-%m-%d"), "to": b.strftime("%Y-%m-%d"), "stock": round(hold_ret * 100, 1),
                "p_from": round(float(x[a]), 2), "p_to": round(float(x[b]), 2), "vers": {}}
        lo = (a - pd.Timedelta(days=365)).strftime("%Y-%m-%d")
        for vk, (ex, kind, re_) in VERS.items():
            P.simulate.grace = 3 if vk.endswith("g3") else 0
            if kind == "v4":
                tr = [{"code": code, "day": d} for d, cs in sorted(s4.items()) if code in cs and lo <= d <= b.strftime("%Y-%m-%d")]
            else:
                tr = [{"code": code, "day": s["day"]} for s in s2 if s["code"] == code and lo <= s["day"] <= b.strftime("%Y-%m-%d")]
            if not tr:
                item["vers"][vk] = {"none": True, "signals": 0}
                continue
            out = {}
            for mg in (True, False):
                rec, closed, _ = P.simulate(C, ma25, tr, "B", mg, exit_rule=ex, reentry=re_, log=True)
                eq = {r[0]: r[1] for r in rec}
                days = [r[0] for r in rec if a.strftime("%Y-%m-%d") <= r[0] <= b.strftime("%Y-%m-%d")]
                e0 = eq.get(days[0]) if days else None
                e1 = eq.get(days[-1]) if days else None
                if days and days[0] > a.strftime("%Y-%m-%d"):
                    e0 = P.INIT          # 期間の途中で初めて入った: 1,000万円から
                held = sum(1 for r in rec if a.strftime("%Y-%m-%d") <= r[0] <= b.strftime("%Y-%m-%d") and r[2] > 0)
                ndays = len(x[a:b])
                trades = []
                for c in closed:
                    if c["exit"] and c["exit"] < a.strftime("%Y-%m-%d"):
                        continue
                    if c["entry"] > b.strftime("%Y-%m-%d"):
                        continue
                    t = {"entry": c["entry"], "exit": c["exit"], "buys": c["buys"], "pnl": round(c["pnl"], 1), "re": c.get("re", False)}
                    if c["exit"] and c["exit"] <= b.strftime("%Y-%m-%d"):
                        pe = float(x[:c["exit"]].iloc[-1])
                        later = [cc["entry"] for cc in closed if cc["entry"] > c["exit"]]
                        until = min(later[0], b.strftime("%Y-%m-%d")) if later else b.strftime("%Y-%m-%d")
                        seg = x[c["exit"]:until]
                        t["miss"] = round(float(seg.max() / pe - 1) * 100, 1)   # 売った後、次に入るまで(または期間の終わりまで)の最大の上昇
                        t["next"] = later[0] if later else None
                    trades.append(t)
                out["m" if mg else "c"] = {"ret": None if e0 is None or e1 is None else round((e1 / e0 - 1) * 100, 1),
                                          "held": round(held / ndays * 100, 1), "trades": trades}
            item["vers"][vk] = {"signals": len(tr), **out}
        res.append(item)
        print(code, y, item["from"], item["to"], "株価", item["stock"], {k: (v.get("m", {}).get("ret"), v.get("m", {}).get("held"), v.get("signals")) for k, v in item["vers"].items()}, flush=True)
    (P.OUT / "bigcheck.json").write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    main()
