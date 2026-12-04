# -*- coding: utf-8 -*-
"""上場来高値の更新を記録する。「期間騰落率」タブと「注目銘柄」タブで、更新した銘柄を目立たせるため。

対象銘柄 = docs/data_period/prices.json の全銘柄 + docs/data_personal/bottom-up.json の銘柄。
GitHub Actions で平日16:40ごろ・18:10ごろに動く(ath.yml)。標準ライブラリだけで動く。

判定(AIが決めた。本人の指定は「上場来高値を更新」「半年以上ぶりに更新」の2段階・2026-12-04):
  - 上場来高値を更新 = その日の高値(ザラ場の高値) > その日より前の全期間の最高値。並んだだけ(=)は更新としない。
  - 半年以上ぶり   = 更新前の最高値を付けた日が、その日の182日以上前。
  - 株価は Yahoo Finance の日足(分割・併合は遡って調整済み)。Yahooの日足は古い銘柄でも
    2000年前後からしか無いので、それより前の高値は判定に入らない(近年上場した銘柄は実際の上場来と一致)。
  - 上場した日は「それより前」が無いので更新としない。

出力:
  docs/data_ath/state.json  … 銘柄ごとの現在の上場来高値 {code: [高値, その日付, 最後に見た日足の日付, 遡れる最古の日付]}
                               (毎日の追記用。注目銘柄の昼の判定 fetch_attention_live.py もこれを読む)
  docs/data_ath/events.json … 直近の更新 {updated, ev: {code: [[日付, 前回高値の日付, 半年以上ぶりなら1], ...]}}

初回(state に無い銘柄)は全期間の日足を取るので時間がかかる。時間切れ(--budget 秒)になったら
そこまでを書き出して終わり、次の実行で続きをやる。
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).parent
PERIOD = BASE / "docs" / "data_period" / "prices.json"
LIST = BASE / "docs" / "data_personal" / "bottom-up.json"
OUTDIR = BASE / "docs" / "data_ath"
STATE = OUTDIR / "state.json"
EVENTS = OUTDIR / "events.json"
JST = timezone(timedelta(hours=9))
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
HOSTS = ("query1", "query2")
LONG_DAYS = 182      # 「半年以上ぶり」
KEEP_DAYS = 45       # events.json に残す期間(注目銘柄の表は20営業日ぶん)


def chart(code, p1, p2):
    last = None
    for attempt in range(4):
        host = HOSTS[attempt % 2]
        url = (f"https://{host}.finance.yahoo.com/v8/finance/chart/{code}.T"
               f"?period1={p1}&period2={p2}&interval=1d&events=split")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)["chart"]["result"][0]
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 404:
                break
            time.sleep(3 + attempt * 5)
        except Exception as e:                              # noqa: BLE001
            last = e
            time.sleep(3 + attempt * 5)
    raise RuntimeError(f"{code}: {last}")


def bars_of(res, today):
    """[(日付, 高値), ...] 古い順。今日の足は大引け後(15:30以降)だけ使う。"""
    ts = res.get("timestamp") or []
    highs = (res.get("indicators", {}).get("quote") or [{}])[0].get("high") or []
    now = datetime.now(JST)
    out = []
    for t, h in zip(ts, highs):
        if h is None or h <= 0:
            continue
        d = datetime.fromtimestamp(t, JST).strftime("%Y-%m-%d")
        if d == today and now.hour * 60 + now.minute < 15 * 60 + 30:
            continue
        if out and out[-1][0] == d:
            out[-1] = (d, h)
        else:
            out.append((d, h))
    return out


def is_long(d, prev):
    return (date.fromisoformat(d) - date.fromisoformat(prev)).days >= LONG_DAYS


def walk(bars, h, hd, keep_from):
    """bars を順に見て上場来高値を進める。keep_from 以降の更新を events として返す。"""
    ev = []
    for d, x in bars:
        if h is not None and x > h * (1 + 1e-9):
            if d >= keep_from:
                ev.append([d, hd, 1 if is_long(d, hd) else 0])
        if h is None or x > h * (1 + 1e-9):
            h, hd = x, d
    return h, hd, ev


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=1500, help="この秒数を過ぎたら書き出して終える")
    ap.add_argument("--codes", help="カンマ区切り。指定した銘柄だけ処理する(確認用)")
    ap.add_argument("--sleep", type=float, default=0.35)
    a = ap.parse_args()
    t0 = time.time()
    now = datetime.now(JST)
    today = now.strftime("%Y-%m-%d")
    keep_from = (now.date() - timedelta(days=KEEP_DAYS)).isoformat()

    codes = []
    try:
        codes += list(json.loads(PERIOD.read_text(encoding="utf-8"))["stocks"].keys())
    except Exception as e:                                  # noqa: BLE001
        print(f"期間騰落率の銘柄を読めない: {e}", flush=True)
    try:
        codes += [str(x.get("code") or "").upper()
                  for x in json.loads(LIST.read_text(encoding="utf-8")).get("items") or []]
    except Exception as e:                                  # noqa: BLE001
        print(f"注目銘柄を読めない: {e}", flush=True)
    codes = [c for c in dict.fromkeys(codes) if re.fullmatch(r"\d[0-9A-Z]{3}", c)]
    if a.codes:
        codes = [c.strip().upper() for c in a.codes.split(",") if c.strip()]

    OUTDIR.mkdir(parents=True, exist_ok=True)
    state = json.loads(STATE.read_text(encoding="utf-8")).get("s", {}) if STATE.exists() else {}
    events = json.loads(EVENTS.read_text(encoding="utf-8")).get("ev", {}) if EVENTS.exists() else {}
    # 未処理(初回)の銘柄は後回しにして、毎日の追記を先に済ませる
    codes.sort(key=lambda c: c not in state)

    p2 = int(time.time()) + 86400
    done = fail = new = rebuilt = 0
    latest = None
    for code in codes:
        if time.time() - t0 > a.budget:
            print(f"時間切れ。残り {len(codes) - done - fail} 銘柄は次回", flush=True)
            break
        st = state.get(code)
        try:
            if st:
                p1 = int(datetime.fromisoformat(st[2]).replace(tzinfo=JST).timestamp()) - 7 * 86400
                res = chart(code, p1, p2)
                splits = (res.get("events") or {}).get("splits") or {}
                split_new = any(datetime.fromtimestamp(int(v.get("date", k)), JST).strftime("%Y-%m-%d") > st[2]
                                for k, v in splits.items())
                if split_new:
                    # 分割・併合があると過去の株価が調整し直されるので、全期間から作り直す
                    st = None
                    rebuilt += 1
                else:
                    bars = [b for b in bars_of(res, today) if b[0] > st[2]]
                    h, hd, ev = walk(bars, st[0], st[1], keep_from)
                    last = bars[-1][0] if bars else st[2]
                    state[code] = [h, hd, last, st[3]]
                    if ev:
                        old = [e for e in events.get(code, []) if e[0] not in {x[0] for x in ev}]
                        events[code] = old + ev
            if not st:
                res = chart(code, 0, p2)
                bars = bars_of(res, today)
                if not bars:
                    raise RuntimeError(f"{code}: 日足が無い")
                h, hd, ev = walk(bars, None, None, keep_from)
                state[code] = [h, hd, bars[-1][0], bars[0][0]]
                events[code] = ev
                new += 1
            latest = max(latest or "", state[code][2])
            done += 1
        except Exception as e:                              # noqa: BLE001
            print(f"取得失敗 {e}", flush=True)
            fail += 1
        time.sleep(a.sleep)

    # 古い記録を落とす
    events = {c: [e for e in v if e[0] >= keep_from] for c, v in events.items()}
    events = {c: v for c, v in sorted(events.items()) if v}
    upd = max([v[2] for v in state.values()] or [today])
    STATE.write_text(json.dumps({"updated": upd, "note": "code: [上場来高値, その日付, 最後に見た日足, 遡れる最古の日付]",
                                 "s": dict(sorted(state.items()))},
                                ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    EVENTS.write_text(json.dumps({"updated": upd, "long_days": LONG_DAYS,
                                  "note": "code: [[上場来高値を更新した日, 更新前の高値の日付, 半年以上ぶりなら1], ...]",
                                  "ev": events},
                                 ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    last_day = [c for c, v in events.items() if any(e[0] == upd for e in v)]
    print(f"処理 {done} / 失敗 {fail} / 初回 {new} / 分割で作り直し {rebuilt} / 最新日 {upd} の更新 {len(last_day)} 銘柄"
          f" (うち半年以上ぶり {sum(1 for c in last_day if any(e[0] == upd and e[2] for e in events[c]))})"
          f" / {time.time() - t0:.0f}秒", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
