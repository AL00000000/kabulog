# -*- coding: utf-8 -*-
"""「テーマ指数」の場中の暫定値。本人の依頼(2026-12-23「朝時点で9:30の暫定も更新してほしい」)。

  py build_theme_live.py              取れる最新の値(Yahooは約15分遅れ)
  py build_theme_live.py --at 09:30   その時刻までの値(9:47に走らせる)

出力 docs/data_theme/live.json {date, as_of, topix, p:{コード: 株価}, waiting:[まだ寄っていない銘柄]}。
画面(theme.html)は date が data.json の updated より新しいときだけ、暫定の1日として足す。17:10の確定後は使われない。
株価は「前日終値からの変化率 × data.json の最終日の終値」で作る(当日が分割の権利落ち日でも段差が出ない)。
TOPIXは指数の場中値が同じ時刻でそろわないので、連動ETF(1306)の前日比を使う。米国株と欧州株は前日夜の終値で確定値。台湾株は日本の10時に開くので、9:30の回では前日のまま。
"""
import csv
import json
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from build_theme_index import BASE, DOCS, OVERNIGHT, load, yahoo
from fetch_theme_profile import UA

JST = timezone(timedelta(hours=9))


def spark(syms):
    out = {}
    for i in range(0, len(syms), 20):
        u = f"https://query1.finance.yahoo.com/v8/finance/spark?symbols={','.join(syms[i:i + 20])}&range=1d&interval=1m"
        for k in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30) as r:
                    out.update(json.load(r))
                break
            except Exception as e:                          # noqa: BLE001
                if k == 2:
                    print("  ! 取得できず", syms[i:i + 20], repr(e))
                time.sleep(5)
        time.sleep(1)
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    now = datetime.now(JST)
    today = now.date().isoformat()
    D = load(DOCS / "data_theme/data.json")
    if D["updated"] >= today:
        print("今日の確定値がもうある"); return
    cut = now
    if "--at" in sys.argv:
        h, m = sys.argv[sys.argv.index("--at") + 1].split(":")
        cut = now.replace(hour=int(h), minute=int(m), second=0, microsecond=0)
    past = [d for d in yahoo("7203.T")[0] if d < today]     # 1306 はYahooの日足が欠ける日がある(2026-12-21・22)
    if max(past) != D["updated"]:                           # 前日の確定更新が抜けていると前日比をつなげない
        raise SystemExit(f"data.json が前営業日のものではない: {D['updated']} / {max(past)}")

    fo = {r["コード"]: r for r in csv.DictReader((BASE / "theme_foreign.csv").open(encoding="utf-8-sig"))}
    sym = {c: (fo[c]["Yahoo"] if c in fo else c + ".T") for c in D["stocks"] if not (c in fo and fo[c]["通貨"] in OVERNIGHT)}
    q = spark(["1306.T"] + list(sym.values()))

    def rate(s):
        """(前日終値からの倍率, その値の時刻)。今日の約定がまだ無ければ None"""
        r = q.get(s) or {}
        pv = r.get("previousClose") or r.get("chartPreviousClose")
        b = [(t, c) for t, c in zip(r.get("timestamp") or [], r.get("close") or [])
             if c and t < cut.timestamp() and datetime.fromtimestamp(t, JST).date().isoformat() == today]
        return (b[-1][1] / pv, b[-1][0]) if b and pv else None

    tp = rate("1306.T")
    if not tp:
        print("今日の値がまだ無い(休場か寄り付き前)"); return
    last = lambda a: next((v for v in reversed(a) if v), None)
    p, waiting, ts = {}, [], [tp[1]]
    for c, s in sym.items():
        base, r = last(D["stocks"][c]["c"]), rate(s)
        if not base:
            continue
        if r:
            p[c] = float(f"{base * r[0]:.6g}")
            if c not in fo:
                ts.append(r[1])
        elif c not in fo:
            waiting.append(c)
    for c, r in fo.items():
        if r["通貨"] in OVERNIGHT and c in D["stocks"]:
            px = yahoo(r["Yahoo"])[0]
            p[c] = float(f"{px[max(d for d in px if d < today)]:.6g}")
    if len(p) < len(D["stocks"]) * 0.7:                     # 大きく欠けた値は出さない
        raise SystemExit(f"取れた銘柄が少なすぎる: {len(p)}/{len(D['stocks'])}")
    as_of = datetime.fromtimestamp(min(max(ts) + 60, cut.timestamp()), JST).strftime("%H:%M")
    (DOCS / "data_theme/live.json").write_text(json.dumps(
        {"date": today, "as_of": as_of, "topix": round(last(D["topix"]) * tp[0], 2), "p": p, "waiting": waiting},
        ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print(f"暫定 {today} {as_of}時点 / {len(p)}銘柄 / まだ寄っていない {len(waiting)} / TOPIX {(tp[0] - 1) * 100:+.2f}%")


if __name__ == "__main__":
    main()
