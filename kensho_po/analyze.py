# -*- coding: utf-8 -*-
"""パーフェクトオーダーに載っていた銘柄の「次の半年」の騰落率を、時点(年初・7/1)ごとにまとめ、TOPIX・日経平均と比べる。

入力: docs/data_po/history.json(build_po_history.py の半年ごとの再現。"days"=10/20/50/100/200日線、"days5"=5/25/75日線)
      kensho_yearly/data/bars(銘柄の日足・分割調整済み)、kensho_po/data/1305.json(TOPIX連動ETF・2008年〜)、n225_long.json
出力: docs/data_kensho_po/summary.json

- 買い: その時点(年初の大発会・7/1)の終値。売り: 次の時点(半年後)の終値。等金額の平均
- 売る日に値が無い銘柄(売買停止など)は最後についた値。上場廃止した銘柄は元から入っていない(生き残りバイアス)
- TOPIXは 1305(大和のTOPIX連動ETF)の値動き。2008年1月4日より前は無料で日ごとの値が取れないので比べていない
- 「全銘柄」= 同じ時点で日足がある全銘柄(時価総額300億円超)の等金額平均。同じ生き残りバイアスを持つ物差し
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BARS = ROOT / "kensho_yearly" / "data" / "bars"
OUT = ROOT / "docs" / "data_kensho_po"
H = json.loads((ROOT / "docs" / "data_po" / "history.json").read_text(encoding="utf8"))
SH = json.loads((ROOT / "kensho_yearly" / "data" / "shares_now.json").read_text(encoding="utf8"))
PAT = {"days": "10・20・50・100・200日線（チロ方式）", "days5": "5・25・75日線"}


def series(fn):
    b = json.loads((HERE / "data" / fn).read_text(encoding="utf8"))
    return pd.Series({pd.Timestamp(d): v for d, v in b}).sort_index()


def at(s, d):
    x = s[:pd.Timestamp(d)]
    return float(x.iloc[-1]) if len(x) else np.nan


def main():
    TPX, NK = series("1305.json"), series("n225_long.json")
    close = {}
    for p in BARS.glob("*.json"):
        b = json.loads(p.read_text(encoding="utf8"))
        close[p.stem] = pd.Series({pd.Timestamp(x[0]): x[4] for x in b if x[4] and x[0] >= "2000-06-01"})
    C = pd.DataFrame(close).sort_index()
    C = C[C.notna().sum(axis=1) > C.shape[1] * 0.3]
    Cf = C.ffill()
    last = C.index[-1]
    out = {"patterns": {}, "data_end": last.strftime("%Y-%m-%d"), "tpx_start": TPX.index[0].strftime("%Y-%m-%d")}
    for key, label in PAT.items():
        snaps = sorted(H[key])
        rows = []
        for k, d in enumerate(snaps):
            e = snaps[k + 1] if k + 1 < len(snaps) else last.strftime("%Y-%m-%d")
            partial = k + 1 >= len(snaps)
            a, b = pd.Timestamp(d), pd.Timestamp(e)
            ca, cb = Cf.loc[:a].iloc[-1], Cf.loc[:b].iloc[-1]
            codes = [r["code"] for r in H[key][d] if r["code"] in C.columns]
            r = (cb[codes] / ca[codes] - 1).dropna()
            # 全銘柄(時価総額300億円超・同じ日足がある銘柄)の等金額平均
            mc = ca * pd.Series(SH).reindex(ca.index).astype(float) / 1e8
            u = (cb / ca - 1)[(mc > 300) & ca.notna() & C.loc[:a].iloc[-1].notna()].dropna()
            tpx = at(TPX, b) / at(TPX, a) - 1 if a >= TPX.index[0] else np.nan
            nk = at(NK, b) / at(NK, a) - 1
            best = r.sort_values(ascending=False)
            nm = {x["code"]: x.get("name", x["code"]) for x in H[key][d]}
            rows.append({
                "from": d, "to": e, "partial": partial, "n": int(len(r)),
                "unj": int(sum(1 for x in H[key][d] if x.get("unj"))),
                "avg": round(float(r.mean()) * 100, 2) if len(r) else None,
                "med": round(float(r.median()) * 100, 2) if len(r) else None,
                "win_tpx": None if np.isnan(tpx) or not len(r) else round(float((r > tpx).mean()) * 100, 0),
                "win_nk": None if not len(r) else round(float((r > nk).mean()) * 100, 0),
                "univ": round(float(u.mean()) * 100, 2), "n_univ": int(len(u)),
                "tpx": None if np.isnan(tpx) else round(tpx * 100, 2), "nk": round(nk * 100, 2),
                "top": [[c, nm.get(c, c), round(float(v) * 100, 1)] for c, v in best.head(3).items()],
                "bot": [[c, nm.get(c, c), round(float(v) * 100, 1)] for c, v in best.tail(3)[::-1].items()],
            })
        out["patterns"][key] = {"label": label, "rows": rows}
        done = [x for x in rows if not x["partial"] and x["avg"] is not None]
        for nm_, cond in (("全期間", lambda x: True), ("2008年以降", lambda x: x["tpx"] is not None), ("2023年7月以降(業績条件あり)", lambda x: x["from"] >= "2023-07")):
            s = [x for x in done if cond(x)]
            f = lambda k: [x[k] for x in s if x[k] is not None]
            print(key, nm_, len(s), "平均", round(np.mean(f("avg")), 2), "TOPIX", round(np.mean(f("tpx")), 2) if f("tpx") else None,
                  "日経", round(np.mean(f("nk")), 2), "全銘柄", round(np.mean(f("univ")), 2))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    main()
