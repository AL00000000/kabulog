# -*- coding: utf-8 -*-
"""CoreWeave の CDS(5年)に新しい日の値が出たら、muse に通知させるための文面を書く(本人の依頼 2026-12-22)。

本人の言葉(原文ママ・音声入力)：「CoreWeave の CDS の動きを見て、新しい数字が出たら、毎回通知するように、ミューズに、命令するスクリプト作って。」
build_cds.py の最後に呼ばれる(Windowsタスク miru-index・毎朝9:30)。単独でも `py cds_notice.py` で作り直せる。

出力: docs/data_miru/cds_crwv_latest.json / .txt
  first_seen … その日の値を株ログが初めて見つけた日(日本時間)。muse は「first_seen が今日なら通知」するだけでよい
  new        … 前回の書き出しより後に増えた日(週明けなどで2日以上まとめて増えることがある)
1,300bp 超え(本人の依頼 2026-12-30「Core Weave の債券が1300bps超えたらニュータブに通知してほしい」。タブにあるのは債券ではなくCDSなのでCDSで判定):
  新しく増えた日の値が 1,300bp 以上で、その直前の(疑いのない)値が 1,300bp 未満だったら、alert.new_at を今日にする。
  株ログの「その他指数」タブ(miru)は alert.new_at が進んだときだけ NEW になる。上に抜けた日だけで、上にいる間は毎日は出さない(AIの判断)。
外れ値の疑い(疑いのない直前10回の中央値から40%以上離れた値。例 2026-12-10 の 85.5bp)は文面に「※」を付けて知らせる。
基準の40%はAIが決めた(本人の指定ではない)。
"""
import datetime as dt
import json
import statistics
from pathlib import Path

BASE = Path(__file__).parent
SRC = BASE / "docs" / "data_miru" / "cds.json"
OUT = BASE / "docs" / "data_miru" / "cds_crwv_latest.json"
TXT = OUT.with_suffix(".txt")
KEY, NAME = "crwv", "CoreWeave"
TH = 1300.0                                        # この値を下から上に抜けたら株ログのタブに NEW(本人の依頼 2026-12-30)
PAGE = "https://al00000000.github.io/kabulog/#miru"
JST = dt.timezone(dt.timedelta(hours=9))


def md(d):
    return f"{int(d[5:7])}/{int(d[8:])}"


def main():
    now = dt.datetime.now(JST)
    today = now.date().isoformat()
    x = next(n for n in json.loads(SRC.read_text(encoding="utf-8"))["names"] if n["key"] == KEY)
    pts = [(d, v, n) for d, v, n in zip(x["d"], x["v"], x["n"]) if v is not None]
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    last = old.get("date")
    new = [p for p in pts if last and p[0] > last]
    first_seen = today if new else (old.get("first_seen") or today)
    if not last:
        new = []                                   # 初回は過去分を通知しない
    # 外れ値の疑いを先に全部決める。前回比は、疑いのない直前の値と比べる
    sus, ok = [], []
    for i, (_, v, _) in enumerate(pts):
        base = [pts[j][1] for j in ok[-10:]]
        med = statistics.median(base) if base else None
        sus.append(bool(med and abs(v / med - 1) >= 0.4))
        if not sus[-1]:
            ok.append(i)
    rows = []
    for i, (d, v, n) in enumerate(pts):
        if not new or d < new[0][0]:
            continue
        pi = max((j for j in range(i) if not sus[j]), default=None)
        prev = pts[pi] if pi is not None else None
        rows.append({"date": d, "bp": v, "trades": n,
                     "prev_date": prev[0] if prev else None, "prev_bp": prev[1] if prev else None,
                     "chg_bp": round(v - prev[1], 1) if prev else None,
                     "chg_pct": round((v / prev[1] - 1) * 100, 1) if prev else None,
                     "suspect": sus[i]})
    if not rows and old.get("first_seen") == today and old.get("new"):
        rows = old["new"]                          # 同じ日に作り直しても、その日の通知文は消さない
    d, v, n = pts[-1]
    lines = []
    for r in rows:
        s = f"・{md(r['date'])}の約定：{r['bp']:,.1f}bp（{r['trades']}件の中央値）"
        if r["prev_bp"] is not None:
            s += f"　前回 {md(r['prev_date'])} {r['prev_bp']:,.1f}bp から {r['chg_bp']:+,.1f}bp（{r['chg_pct']:+.1f}%）"
        if r["suspect"]:
            s += "\n　※直前10回の中央値から40%以上離れていて、値の取り違えの疑いあり"
        lines.append(s)
    text = "\n".join([f"【CoreWeave CDS（5年）】新しい値：{len(rows)}日分", *lines,
                      "取得元：DTCCの公開約定データ（米国の当事者が絡む約定だけ。約定の無い日は値なし）",
                      PAGE]) if rows else f"【CoreWeave CDS（5年）】新しい値なし（最新は{md(d)}の{v:,.1f}bp）"
    alert = dict(old.get("alert") or {"th": TH, "new_at": ""})
    for r in rows:
        if not r["suspect"] and r["bp"] >= TH and r["prev_bp"] is not None and r["prev_bp"] < TH and first_seen == today:
            alert.update(th=TH, new_at=today, date=r["date"], bp=r["bp"], prev_date=r["prev_date"], prev_bp=r["prev_bp"])
    out = {"date": d, "bp": v, "trades": n, "first_seen": first_seen, "generated": now.isoformat(timespec="minutes"),
           "new": rows, "text": text, "page": PAGE, "alert": alert}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    TXT.write_text(f"{first_seen}\n{text}\n", encoding="utf-8")
    print(f"cds_crwv_latest: 最新 {d} {v}bp / 新しい日 {len(rows)} / first_seen {first_seen}", flush=True)


if __name__ == "__main__":
    main()
