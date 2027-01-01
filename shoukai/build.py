# -*- coding: utf-8 -*-
"""個別銘柄紹介の一覧(docs/data_shoukai/index.json)と、全タブの●からのリンク(docs/data_memo/pages.json)を作り直す。

  python shoukai/build.py            … 全社の時価総額・売買代金を取り直して一覧を作る
  python shoukai/build.py --no-quote … 数字は取り直さない

会社ごとのデータは docs/data_shoukai/<コード>.json(手で書く。書き方は shoukai/README.md)。
時価総額 = 最新の終値 × 発行済株式数(株探・自己株式を含む)。売買代金 = 終値×出来高 の直近20営業日の平均(Yahoo)。PER = 株探の表示値(会社予想の今期EPSベース)。
一覧の new_at は「会社が増えた日」だけ進む(株ログのタブのNEW。本人の指示を別のClaudeが具体化・2026-12-28)。"""
import json
import re
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
D = BASE / "docs" / "data_shoukai"
PAGES = BASE / "docs" / "data_memo" / "pages.json"
JST = timezone(timedelta(hours=9))


PER_RE = re.compile(r'data-help="PER".*?<tbody>\s*<tr>\s*<td>([^<]*)<', re.S)


def kabutan_info(code):
    """株探の銘柄ページから 発行済株式数 と 予想PER(会社予想ベース・株探の表示値) を取る。
    PERが「－」(赤字予想・予想なし)なら "loss"。"""
    import urllib.request
    import fetch_period as fp
    req = urllib.request.Request(fp.KABUTAN_URL.format(code=code), headers={"User-Agent": fp.UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        html = r.read().decode("utf-8", "replace")
    m = fp.SHARES_RE.search(html)
    n = int(m.group(1).replace(",", "")) if m else None
    per = None
    m = PER_RE.search(html)
    if m:
        t = m.group(1).strip().replace(",", "")
        try:
            per = float(t)
        except ValueError:
            per = "loss" if t in ("－", "-", "―") else None
    return n, per


def quote(code):
    import fetch_period as fp
    q = {"asof": None, "cap_oku": None, "tv_oku": None, "tv_days": 20, "per": None}
    try:
        bars = fp.fetch_bars(code + ".T")
        now = datetime.now(JST)
        if bars and bars[-1][0] == now.strftime("%Y-%m-%d") and now.strftime("%H:%M") < "15:45":
            bars = bars[:-1]          # 場中の途中の値は使わない(前の営業日までの確定値で数える)
        last = bars[-20:]
        q["asof"] = last[-1][0]
        q["tv_oku"] = round(sum(c * v for _, c, v in last) / len(last) / 1e8, 1)
        n, per = kabutan_info(code)
        q["cap_oku"] = round(bars[-1][1] * n / 1e8) if n else None
        q["per"] = per
        q["per_note"] = "赤字予想" if per == "loss" else None
        if per == "loss":
            q["per"] = None
    except Exception as e:  # noqa: BLE001
        print(f"{code}: 時価総額・売買代金が取れない {e!r}", file=sys.stderr)
    return q


def main():
    no_quote = "--no-quote" in sys.argv
    old = {}
    idx_path = D / "index.json"
    if idx_path.exists():
        old = json.loads(idx_path.read_text(encoding="utf-8"))
    known = {c["code"] for c in old.get("companies", [])}
    rows = []
    for f in sorted(D.glob("[0-9]*.json")):
        j = json.loads(f.read_text(encoding="utf-8"))
        if not no_quote:
            q = quote(j["code"])
            if q["asof"]:
                j["quote"] = q
                f.write_text(json.dumps(j, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
            time.sleep(2)
        rows.append({"code": j["code"], "name": j["name"], "added": j["added"], "image": j["headline"]["image"],
                     "actual": j["headline"]["actual"], "fy": j["fy"], "quote": j.get("quote"), "order": j.get("order")})
    rows.sort(key=lambda r: (r["added"], r.get("order") or 0), reverse=True)
    now = datetime.now(JST).strftime("%Y-%m-%dT%H:%M")
    new = [r for r in rows if r["code"] not in known]
    out = {"updated": now[:10], "new_at": now if new else old.get("new_at", ""), "companies": rows}
    idx_path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")

    # ●のメモ画面からのリンク(既存のリンクは消さない)
    p = json.loads(PAGES.read_text(encoding="utf-8"))
    for r in rows:
        url = f"shoukai.html?code={r['code']}"
        lst = p["stocks"].setdefault(r["code"], [])
        if not any(x.get("url") == url for x in lst):
            lst.append({"title": "個別銘柄紹介（事業別の売上・利益）", "url": url, "date": r["added"], "kind": "shoukai"})
    # 元の書式(1件1行)のまま書く
    body = ",\n".join(f'    {json.dumps(c, ensure_ascii=False)}: [\n' + ",\n".join("      " + json.dumps(x, ensure_ascii=False) for x in v) + "\n    ]"
                      for c, v in p["stocks"].items())
    rest = {k: v for k, v in p.items() if k not in ("note", "stocks")}
    assert not rest, rest
    PAGES.write_text('{\n  "note": ' + json.dumps(p["note"], ensure_ascii=False) + ',\n  "stocks": {\n' + body + "\n  }\n}\n", encoding="utf-8", newline="\n")
    # 飛ばした会社(新新高値タブなどで「意外性なしのため省略」と出す・本人の指示 2026-12-30)
    q = json.loads((BASE / "shoukai" / "order.json").read_text(encoding="utf-8"))
    sk = {r["code"]: {"reason": r.get("reason", ""), "date": r.get("date", "")}
          for r in q["companies"] + q["extra"] if r.get("state") == "飛ばした"}
    (D / "skipped.json").write_text(json.dumps({"note": "個別銘柄紹介で、意外性がないため飛ばした会社。理由は順番表(shoukai/order.json)と同じ", "stocks": sk},
                                               ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(rows)}社(新しく {len(new)}社)", "new_at", out["new_at"])


if __name__ == "__main__":
    main()
