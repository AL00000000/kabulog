# -*- coding: utf-8 -*-
"""個別銘柄紹介の順番表(shoukai/order.json)を作る・見る・書き換える。

  python shoukai/order.py init [YYYY-MM-DD]   … その日の売買代金ランキング(docs/data/)で順番を固定する(一度だけ)
  python shoukai/order.py next [N]            … 次に調べる会社(未着手の先頭からN社)
  python shoukai/order.py set 9412 掲載|飛ばした|未着手 [理由]
  python shoukai/order.py status              … 件数のまとめと、直近の掲載・飛ばした会社

順番(本人の指示を別のClaudeが具体化・2026-12-28): 100位→500位、終わったら99位→1位。
上場投資信託(ETF・ETN)と不動産投資信託など(REIT・インフラファンド等)は除く。判定は JPX の上場銘柄一覧(cache_jpx/data_j.xlsx)。
一覧に無いコード(一覧の日より後の新規上場)は株式として残す。"""
import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
Q = BASE / "shoukai" / "order.json"
JST = timezone(timedelta(hours=9))
STATES = ("掲載", "飛ばした", "未着手", "別枠で掲載")


def load():
    return json.loads(Q.read_text(encoding="utf-8"))


def save(q):
    Q.write_text(json.dumps(q, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def init(day=None):
    if Q.exists():
        sys.exit("queue.json はもうある。順番は固定なので作り直さない(消してからなら作れる)")
    import pandas as pd
    files = sorted((BASE / "docs" / "data").glob("20*.json"))
    f = BASE / "docs" / "data" / f"{day}.json" if day else files[-1]
    d = json.loads(f.read_text(encoding="utf-8"))
    jpx = pd.read_excel(BASE / "cache_jpx" / "data_j.xlsx", dtype=str)
    kind = dict(zip(jpx["コード"].str.strip(), jpx["市場・商品区分"]))
    rows, dropped = [], []
    for s in d["stocks"]:
        k = kind.get(s["code"], "")
        if k.startswith("ETF") or k.startswith("REIT"):
            dropped.append(f"{s['rank']}位 {s['code']} {s['name']}({k})")
            continue
        rows.append({"rank": s["rank"], "code": s["code"], "name": s["name"],
                     "value_oku": round(float(s["value"].replace(",", "")) / 100, 1)})
    order = [r for r in rows if r["rank"] >= 100] + sorted([r for r in rows if r["rank"] < 100], key=lambda r: -r["rank"])
    for i, r in enumerate(order, 1):
        r.update(order=i, state="未着手", reason="", date="")
    q = {"note": "個別銘柄紹介の順番。開始時に固定し、日が変わっても並べ替えない。state: 掲載/飛ばした/未着手/別枠で掲載。value_oku はその日の売買代金(億円・株探ランキングの15:24時点)。",
         "ranking_date": d["date"], "ranking_as_of": d.get("as_of", ""), "jpx_list": str(jpx["日付"][0]),
         "made": datetime.now(JST).strftime("%Y-%m-%dT%H:%M"), "excluded": dropped, "companies": order, "extra": []}
    save(q)
    print(f"{f.name}: {len(order)}社(除外 {len(dropped)})")


def find(q, code):
    for r in q["companies"] + q["extra"]:
        if r["code"] == code:
            return r
    return None


def main():
    a = sys.argv[1:] or ["status"]
    if a[0] == "init":
        return init(a[1] if len(a) > 1 else None)
    q = load()
    if a[0] == "next":
        n = int(a[1]) if len(a) > 1 else 3
        for r in [r for r in q["companies"] if r["state"] == "未着手"][:n]:
            print(r["order"], f"{r['rank']}位", r["code"], r["name"], f"{r['value_oku']}億円")
    elif a[0] == "set":
        code, st = a[1], a[2]
        assert st in STATES, STATES
        r = find(q, code)
        if r is None:   # 順番の外(本人が個別に頼んだ会社など)
            r = {"code": code, "name": "", "rank": None}
            q["extra"].append(r)
        r.update(state=st, reason=" ".join(a[3:]), date=datetime.now(JST).strftime("%Y-%m-%d"))
        save(q)
        print(code, st, r["reason"])
    elif a[0] == "status":
        from collections import Counter
        c = Counter(r["state"] for r in q["companies"])
        print(f"{q['ranking_date']}の順位で固定・{len(q['companies'])}社:", dict(c), "別枠", len(q["extra"]))
        done = [r for r in q["companies"] + q["extra"] if r["state"] != "未着手"]
        for r in sorted(done, key=lambda r: r["date"])[-12:]:
            print(" ", r["state"], r["code"], r["name"], r["reason"])


if __name__ == "__main__":
    main()
