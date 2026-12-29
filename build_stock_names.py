"""注目銘柄タブの「銘柄を追加」で、銘柄名から候補を出すための一覧を作る(本人の指示 2026-12-29)。

出力: docs/data_names/stocks.json  {"updated": ..., "stocks": [[コード, 正式名, 別名], ...]}
  正式名 = JPXの上場銘柄一覧(cache_jpx/data_j.xlsx・月1回更新)の銘柄名を半角そろえにしたもの
  別名   = 株探の略称(期間騰落率の prices.json と、最新の売買代金ランキング)。正式名と同じなら空
JPXの一覧に無い新規上場は、株探の略称だけで載せる。PRO Market と出資証券は除く。
data_j.xlsx は rebuild_newhigh_history.py と同じものを使う(取り直すときは JPX の data_j.xlsx)。
"""
import glob
import json
import unicodedata
from datetime import datetime
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent
OUT = BASE / "docs" / "data_names" / "stocks.json"


def norm(s):
    return unicodedata.normalize("NFKC", str(s or "")).replace("　", " ").strip()


def main():
    names, alias = {}, {}
    xl = BASE / "cache_jpx" / "data_j.xlsx"
    if xl.exists():
        d = pd.read_excel(xl, dtype=str)
        for _, r in d.iterrows():
            if r["市場・商品区分"] in ("PRO Market", "出資証券"):
                continue
            names[str(r["コード"]).strip().upper()] = norm(r["銘柄名"])
    pr = BASE / "docs" / "data_period" / "prices.json"
    if pr.exists():
        for code, s in json.loads(pr.read_text(encoding="utf-8")).get("stocks", {}).items():
            if s.get("n"):
                alias[code.upper()] = norm(s["n"])
    rk = sorted(glob.glob(str(BASE / "docs" / "data" / "2*.json")))
    if rk:
        for s in json.loads(Path(rk[-1]).read_text(encoding="utf-8")).get("stocks", []):
            if s.get("code") and s.get("name"):
                alias[str(s["code"]).upper()] = norm(s["name"])
    rows = []
    for code in sorted(set(names) | set(alias)):
        n, a = names.get(code), alias.get(code, "")
        if not n:
            n, a = a, ""
        rows.append([code, n, a if a and a != n else ""])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    body = ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows)
    OUT.write_text('{"updated": "%s", "stocks": [\n%s\n]}\n' % (datetime.now().strftime("%Y-%m-%dT%H:%M"), body),
                   encoding="utf-8", newline="\n")
    print(len(rows), "銘柄")


if __name__ == "__main__":
    main()
