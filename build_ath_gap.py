# -*- coding: utf-8 -*-
"""全銘柄の「上場来高値まであと何%か」を作る。株ログの全タブで銘柄名を金色・銀色に光らせるため(本人の依頼 2026-12-16)。

金 = 上場来高値を更新した日から5営業日以内(更新した日を1日目と数える)。注目銘柄タブの光り方と同じ決まり。
     更新 = その日の高値(ザラ場)が、その日より前の全期間の高値を上回ったこと。並んだだけは数えない。
銀 = 金でなく、直近の終値が上場来高値(ザラ場)の -10% 以内(終値 ÷ 上場来高値 >= 0.90)。
「上場来」は Yahoo の日足がある全期間(古い銘柄は2000年前後から)。株価は分割・併合だけ調整、配当は調整しない。

日々の株価は fetch_period.py が取ったもの(cache_period/highs.json)をそのまま使うので、毎日の追加の通信はほぼ無い。
全期間の日足を取りに行くのは、初めての銘柄と、分割・併合で過去の株価が変わった銘柄だけ。
上場から1年ほどの銘柄は株探の日足で高値を取る(Yahooは上場初日の値が崩れることがあるため)。

  py build_ath_gap.py             日次(period-returns の中で fetch_period.py の次に動く)
  py build_ath_gap.py --budget 0  全期間の取得をせず、手元の分だけで書き出す
"""
import argparse
import json
import math
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

from fetch_period import JST, JUMP, SPIKE_DAYS, UA, _factor, load_json, save_json

BASE = Path(__file__).parent
HIGHS = BASE / "cache_period" / "highs.json"        # {code: [[日付, 高値, 終値, 出来高], ...]} 直近6か月
STATE = BASE / "cache_period" / "ath_base.json"     # {code: {h, hd, first, last, ref:[日付,終値], ev:[更新日...]}}
OUT = BASE / "docs" / "data_athgap" / "gap.json"
GOLD_DAYS = 5
NEAR = 0.90
YOUNG_DAYS = 400         # 上場からこの日数以内は株探の日足で確かめる
KABUTAN = "https://kabutan.jp/stock/read?c={c}&m=1&k=1"


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def repair(rows):
    """終値が1日で3倍以上・1/3以下に飛ぶ所を直す(fetch_period.fix_jumps の長期版)。

    fix_jumps は6か月の日足向けで、整数比に当たらない段差があると「段差より後」を捨てる。20年分に使うと、
    2000年代の段差ひとつで最近までの履歴が全部消えた(2127・3769)。こちらは今の株価につながる側を残す。"""
    i = 1
    while i < len(rows):
        prev, cur = rows[i - 1][2], rows[i][2]
        if 1 / JUMP < cur / prev < JUMP:
            i += 1
            continue
        f = _factor(cur / prev)
        whole = abs(math.log(cur / prev / f)) <= 0.15
        span = SPIKE_DAYS if whole else 40
        back = next((j for j in range(i + 1, min(i + 1 + span, len(rows)))
                     if 1 / JUMP < rows[j][2] / prev < JUMP), None)
        if back is not None:                                # 数日だけ壊れている
            if whole:
                for b in rows[i:back]:
                    b[1], b[2] = b[1] / f, b[2] / f
            else:
                del rows[i:back]
        elif whole:                                         # 未調整の分割・併合: 前の全日を合わせる
            for b in rows[:i]:
                b[1], b[2] = b[1] * f, b[2] * f
        elif len(rows) - i <= SPIKE_DAYS:                   # 最新側の数日だけ壊れている
            del rows[i:]
        else:                                               # 何の段差か分からない: 古い側を捨てる
            del rows[:i]
            i = 1
    return rows


def clean(rows):
    """桁ずれ・未調整の分割を直し、その日の終値とかけ離れた高値(データ不良)は終値に置き換える。"""
    rows = repair([[d, h or c, c, v or 0] for d, h, c, v in rows if c and c > 0])
    out, prev = [], None
    for d, h, c, v in rows:
        if h > 2.2 * c and (prev is None or h > 2.2 * prev):
            h = c
        out.append([d, max(h, c), c, v])
        prev = c
    return out


def yahoo_full(code):
    for k in range(4):
        try:
            url = (f"https://query{k % 2 + 1}.finance.yahoo.com/v8/finance/chart/{code}.T"
                   f"?period1=0&period2={int(time.time()) + 86400}&interval=1d")
            res = json.loads(get(url))["chart"]["result"][0]
            q = res["indicators"]["quote"][0]
            return [[datetime.fromtimestamp(t, JST).strftime("%Y-%m-%d"), q["high"][i], q["close"][i], q["volume"][i]]
                    for i, t in enumerate(res.get("timestamp") or [])]
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise
            time.sleep(4 + 6 * k)
        except Exception:                                   # noqa: BLE001
            time.sleep(4 + 6 * k)
    raise RuntimeError("Yahooから取れない")


def walk(st, rows):
    for d, h, c, _ in rows:
        if st["last"] and d <= st["last"]:
            continue
        if st["h"] is None or h > st["h"] * (1 + 1e-9):
            if st["h"] is not None:
                st["ev"].append(d)
            st["h"], st["hd"] = h, d
        st["last"], st["ref"] = d, [d, c]
    st["ev"] = st["ev"][-10:]
    return st


def fresh(rows):
    return walk({"h": None, "hd": None, "first": rows[0][0], "last": None, "ref": None, "ev": []}, rows)


def needs_full(st, rows):
    if not st or not rows:
        return not st
    if rows[0][0] > st["last"]:
        return True                                         # 間が空いていてつながらない
    ref = next((c for d, _, c, _ in rows if d == st["ref"][0]), None)
    return ref is not None and abs(ref / st["ref"][1] - 1) > 0.02   # 分割・併合で過去の値が変わった


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=2400, help="全期間の取得に使う秒数の上限。残りは次回")
    a = ap.parse_args()
    t0 = time.time()
    raw = load_json(HIGHS, {}) or {}
    state = load_json(STATE, {}) or {}
    recent = {c: clean(r) for c, r in raw.items()}
    recent = {c: r for c, r in recent.items() if r}

    todo = [c for c in sorted(recent) if needs_full(state.get(c), recent[c])]
    for c in recent:
        if c not in todo:
            walk(state[c], recent[c])

    def job(code):
        if time.time() - t0 > a.budget:
            return code, None, "次回"
        try:
            rows = clean(yahoo_full(code))
            time.sleep(0.4)
            return code, rows, None
        except Exception as e:                              # noqa: BLE001
            return code, None, str(e)

    young, ng, later = [], [], 0
    limit = (datetime.now(JST).date() - timedelta(days=YOUNG_DAYS)).isoformat()
    with ThreadPoolExecutor(3) as ex:
        for i, (code, rows, err) in enumerate(ex.map(job, todo), 1):
            if rows:
                state[code] = walk(fresh(rows), recent[code])
                if state[code]["first"] >= limit:
                    young.append(code)
            elif err == "次回":
                later += 1
            else:
                ng.append(code)
            if i % 200 == 0:
                save_json(STATE, state, compact=True)
                print(f"全期間 {i}/{len(todo)} {time.time() - t0:.0f}秒", flush=True)

    # 上場から日が浅い銘柄と、Yahooに無い銘柄(名証単独など)は株探の日足(約300営業日)
    for code in young + ng:
        try:
            rows = []
            for ln in get(KABUTAN.format(c=code)).splitlines():
                f = ln.split(",")
                d = f[0].split("#")[0]                      # 当日行は "20260902#15:22" の形
                if len(f) >= 6 and len(d) == 8 and d.isdigit() and f[2] and f[4]:
                    # 個別銘柄の値は10倍で入っている
                    rows.append([f"{d[:4]}-{d[4:6]}-{d[6:]}", float(f[2]) / 10, float(f[4]) / 10, float(f[5] or 0)])
            rows = clean(sorted(rows))
            # Yahooにも無い銘柄は300営業日ぶんしか無く、上場来とは言えないので数えない
            # 300営業日ぎりぎりまである銘柄は新規上場ではない(Yahooの履歴が欠けている)ので、高い方を使う
            if rows and code in young:
                st = walk(fresh(rows), recent[code])
                if len(rows) < 290 or st["h"] >= state[code]["h"]:
                    state[code] = st
        except Exception as e:                              # noqa: BLE001
            print(f"株探から取れない {code}: {e}", flush=True)
        time.sleep(3)
    save_json(STATE, state, compact=True)

    latest = max(r[-1][0] for r in recent.values())
    days = sorted({d for c in list(recent)[:400] for d, *_ in recent[c]})[-GOLD_DAYS:]
    out = {}
    gold = silver = total = 0
    for code, rows in sorted(recent.items()):
        st = state.get(code)
        if not st or st["last"] < days[0]:
            continue                                        # 売買が止まっている銘柄・未取得
        total += 1
        gap = st["ref"][1] / st["h"] - 1
        hit = st["ev"][-1] if st["ev"] and st["ev"][-1] >= days[0] else None
        if hit:
            gold += 1
        elif gap >= NEAR - 1 - 1e-9:
            silver += 1
        else:
            continue
        # [金なら1・銀なら2, 終値と上場来高値の差%, 上場来高値, その日付, 終値の日付, 遡れる最古の日付, 金なら何営業日前か]
        out[code] = [1 if hit else 2, round(gap * 100, 1), round(st["h"], 1), st["hd"], st["ref"][0], st["first"]] + (
            [len(days) - 1 - days.index(hit)] if hit in days else [])
    save_json(OUT, {"updated": latest, "total": total, "gold": gold, "silver": silver,
                    "near_pct": -10, "gold_days": GOLD_DAYS, "s": out}, compact=True)
    print(f"{latest}: 判定 {total} 銘柄 / 金 {gold} / 銀 {silver} / 全期間を取得 {len(todo) - later - len(ng)}"
          f" / 取れず {len(ng)} {ng[:20]} / 次回に回した {later} / {time.time() - t0:.0f}秒", flush=True)
    return 0


if __name__ == "__main__":
    try:
        main()
    except Exception as e:                                  # noqa: BLE001
        # ここで失敗しても、同じタスクの期間騰落率の公開は止めない(金銀は前日の判定のまま残る)
        print(f"金銀の判定に失敗: {type(e).__name__}: {e}", flush=True)
    sys.exit(0)
