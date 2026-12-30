# -*- coding: utf-8 -*-
"""新新高値タブに入った銘柄のうち、個別銘柄紹介をまだ書いていない会社を出す。

  python shoukai/shinshin_queue.py [N]   … 古い順に最大N社(既定3)。1行目に残りの件数

本人の指示(2026-12-30・原文ママ)：「新新高値タブに追加された銘柄については自動的にやってほしい。」
本人が選んだこと(同日)：対象は「1か月以上」の全部(画面の既定・tier 1/3/6 すべて)、意外性がなければ飛ばす(順番表と同じ基準)。
以下はClaudeが決めたこと(本人未確認)：
- 2026-12-29 の確定版から数える(それより前は遡らない)。場中の速報(live)だけの日は数えない(16:20の確定版で入れ替わるため)。
- 順番表(order.json)で 掲載・飛ばした・別枠で掲載 のどれかになっている会社と、すでにページがある会社は出さない。
- 上場投資信託・不動産投資信託(JPX の一覧で ETF/REIT)は出さない。
夜間の定時タスク shoukai-shinshin(Claude アプリ)が毎朝これを読んで書く。"""
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
START = "2026-11-30"   # 2026-12-30 本人の指示「過去1ヶ月の新新高値全銘柄やって」で1か月前まで広げた


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    ss = json.loads((BASE / "docs" / "data_shinshin" / "data.json").read_text(encoding="utf-8"))
    q = json.loads((BASE / "shoukai" / "order.json").read_text(encoding="utf-8"))
    done = {r["code"] for r in q["companies"] + q["extra"] if r.get("state") != "未着手"}
    have = {p.stem for p in (BASE / "docs" / "data_shoukai").glob("*.json") if p.stem[:1].isdigit()}
    try:
        import pandas as pd
        jpx = pd.read_excel(BASE / "cache_jpx" / "data_j.xlsx", dtype=str)
        kind = dict(zip(jpx["コード"].str.strip(), jpx["市場・商品区分"].fillna("")))
    except Exception:  # noqa: BLE001
        kind = {}
    out, seen = [], set()
    for day in sorted(ss["days"]):
        if day < START:
            continue
        rec = ss["days"][day] or {}
        if rec.get("live"):
            continue
        for r in rec.get("rows", []):
            c = r["code"]
            if c in seen or c in done or c in have:
                continue
            k = kind.get(c, "")
            if k.startswith("ETF") or k.startswith("REIT"):
                continue
            seen.add(c)
            out.append((day, r))
    print(f"未着手 {len(out)}社")
    for day, r in out[:n]:
        print(day, r["code"], r.get("name", ""), f"{r.get('tier')}か月以上",
              f"前回の上場来高値 {r.get('prev_ath_date')}({r.get('gap_months')}か月ぶり)",
              f"20日平均売買代金 {round((r.get('avg20') or 0) / 100, 1)}億円")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
