# -*- coding: utf-8 -*-
"""年間騰落率ランキング(500億円以上)の上位に、パーフェクトオーダー(PO)の銘柄がどれだけ入っていたかを数える。
先に analyze.py(data/result.json)。出力: data/po_overlap.json → build_page.py がページに載せる。

POの数え方は2つ(2026-12-06 本人の指示):
  long : 終値 > 10日線 > 20日線 > 50日線 > 100日線 > 200日線(チロ方式・POランキングタブと同じ並び)
  short: 終値 > 5日線 > 25日線 > 75日線
- 判定は移動平均の並びだけ。POランキングタブの時価総額・出来高・EPS・ROEの条件は掛けていない
  (ランキング側がすでに時価総額500億円以上に絞っているため。業績は2023年より前が取れない)
- 「起点でPO」= 騰落率を測り始めた日(年初組は前年最終営業日、途中到達組は500億円に届いた日)の終値でPOだったか。
  その後の値動きを使わないので、年初に分かっていたこととして読める
- 「年内にPO」= 起点の翌日から年末までのどこかで1日でもPOになったか(結果としての被り。先読みあり)
- 株価は analyze.py と同じ補正済みの日足(分割調整済み)
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze  # noqa: E402  (B: 補正済みの (日付, 終値) 列)

R = json.loads((HERE / "data" / "result.json").read_text(encoding="utf8"))
PAT = {"long": [10, 20, 50, 100, 200], "short": [5, 25, 75]}
TOPS = [10, 30, 50]

C = pd.DataFrame({c: pd.Series([x[1] for x in b], index=pd.to_datetime([x[0] for x in b])) for c, b in analyze.B.items()}).sort_index()
MA = {n: C.rolling(n, min_periods=n).mean() for n in (5, 10, 20, 25, 50, 75, 100, 200)}
FLAG, JUDGE = {}, {}
for k, ch in PAT.items():
    f = (C > MA[ch[0]])
    for a, b in zip(ch, ch[1:]):
        f &= MA[a] > MA[b]
    FLAG[k] = f                                   # その日にPOだったか
    JUDGE[k] = MA[ch[-1]].notna() & C.notna()     # 判定できたか(一番長い線がそろっているか)
POS = {d: i for i, d in enumerate(C.index)}


def at(k, code, day):
    d = pd.Timestamp(day)
    if code not in C.columns or d not in POS:
        return None
    if not JUDGE[k].at[d, code]:
        return None                               # 上場から日が浅く判定できない
    return bool(FLAG[k].at[d, code])


def ever(k, code, sd, ed):
    if code not in C.columns:
        return None
    s = FLAG[k][code].loc[pd.Timestamp(sd):pd.Timestamp(ed)].iloc[1:]
    return bool(s.any())


out, flags = [], {}
for y in R["years"]:
    rows = y["rows"]
    fy = {}
    for r in rows:
        fy[r["c"]] = {f"{k}_{w}": (at(k, r["c"], r["sd"]) if w == "s" else ever(k, r["c"], r["sd"], r["ed"]))
                      for k in PAT for w in ("s", "e")}
    rec = {"year": y["year"], "d0": y["d0"], "d1": y["d1"]}
    for mode, rs in (("all", rows), ("start", [r for r in rows if r["mode"] == "start"])):
        m = {"n": len(rs)}
        for key in [f"{k}_{w}" for k in PAT for w in ("s", "e")]:
            v = [fy[r["c"]][key] for r in rs]
            ok = [x for x in v if x is not None]
            m[key] = {"base": round(sum(ok) / len(ok) * 100, 1) if ok else None, "nj": len(v) - len(ok), "npo": sum(ok)}
            for t in TOPS:
                vt = v[:t]
                m[key][f"top{t}"] = sum(1 for x in vt if x)
                m[key][f"top{t}_nj"] = sum(1 for x in vt if x is None)
            # 起点でPOだった銘柄とそうでない銘柄の、その年の騰落率の中央値
            if key.endswith("_s"):
                a = [r["ret"] for r, x in zip(rs, v) if x is True]
                b = [r["ret"] for r, x in zip(rs, v) if x is False]
                m[key]["med_po"] = round(float(np.median(a)), 1) if a else None
                m[key]["med_not"] = round(float(np.median(b)), 1) if b else None
        rec[mode] = m
    out.append(rec)
    keep = {r["c"] for r in rows[:50]} | {r["c"] for r in [r for r in rows if r["mode"] == "start"][:50]}
    flags[str(y["year"])] = {c: [fy[c][f"{k}_{w}"] for k in PAT for w in ("s", "e")] for c in keep}
    s = rec["start"]
    print(y["year"], "年初組", s["n"], "| 起点PO(10-200) 上位30中", s["long_s"]["top30"], "全体", s["long_s"]["base"], "%",
          "| 起点PO(5-25-75) 上位30中", s["short_s"]["top30"], "全体", s["short_s"]["base"], "%",
          "| 年内PO(10-200) 上位30中", s["long_e"]["top30"], "全体", s["long_e"]["base"], "%")

# 全年合計(年ごとの上位を足し合わせる)
tot = {}
for mode in ("all", "start"):
    t = {}
    for key in [f"{k}_{w}" for k in PAT for w in ("s", "e")]:
        n_all = sum(r[mode]["n"] - r[mode][key]["nj"] for r in out)
        po_all = sum(r[mode][key]["npo"] for r in out)
        t[key] = {"base": round(po_all / n_all * 100, 1)}
        for tp in TOPS:
            n = sum(min(tp, r[mode]["n"]) - r[mode][key][f"top{tp}_nj"] for r in out)
            p = sum(r[mode][key][f"top{tp}"] for r in out)
            t[key][f"top{tp}"] = round(p / n * 100, 1)
            t[key][f"top{tp}_n"] = [p, n]
    tot[mode] = t
print(json.dumps(tot, ensure_ascii=False))
(HERE / "data" / "po_overlap.json").write_text(json.dumps({"years": out, "total": tot, "flags": flags}, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
