# -*- coding: utf-8 -*-
"""「注目銘柄」タブの当日行(前引け時点の前日比%)を作る。GitHub Actions で平日11:35ごろに動く。
`--open` を付けると始値の前日比を書く(stage="open")。寄り付き後〜前引けまでの仮の値(本人の依頼 2026-12-15
「仮データとして、終値更新までの間に始値を表示する」)。前引けの分(stage="midday")が書けたら置き換わる。
まだ寄っていない銘柄は "unopened" に入る。その日の始値の分がすでにあれば、unopened の銘柄だけ取り直して足す
(本人の依頼 2026-12-16「10:00とかにも、前回まだ寄ってなかった分を更新して」)。

出力: docs/data_groups/attention_live.json
  {"date": "YYYY-MM-DD", "as_of": "YYYY-MM-DD HH:MM", "p": {code: 前日比%}, "missing": [code...],
   "ath": {code: [更新前の上場来高値の日付, 半年以上ぶりなら1]}}  … その時点までの高値で上場来高値を更新した銘柄

株価は Yahoo Finance の日足(当日分はその時点の値)。前日比 = 現在値 ÷ 前営業日終値 − 1。
当日の足が無い銘柄(休場・売買停止など)は missing に入れ、別の日の値で埋めない。
標準ライブラリだけで動く(Actions で pip を使わないため)。
"""
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).parent
LIST = BASE / "docs" / "data_personal" / "bottom-up.json"
OUT = BASE / "docs" / "data_groups" / "attention_live.json"
ATH = BASE / "docs" / "data_ath" / "state.json"   # fetch_ath.py が大引け後に書く上場来高値
JST = timezone(timedelta(hours=9))
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
HOSTS = ("query1", "query2")


def chart(code):
    last = None
    for attempt in range(4):
        host = HOSTS[attempt % 2]
        url = f"https://{host}.finance.yahoo.com/v8/finance/chart/{code}.T?range=1mo&interval=1d"  # 5d だと新規上場株で当日分しか返らないことがある(2026-12-16 657A・673A)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)["chart"]["result"][0]
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 404:
                break                                       # 名証・福証・札証だけの銘柄(例 7485)。米国版 Yahoo には無い
            time.sleep(2 + attempt * 3)
        except Exception as e:                              # noqa: BLE001
            last = e
            time.sleep(2 + attempt * 3)
    raise RuntimeError(f"{code}: {last}")


def jp_quote(code, today, stage):
    """米国版 Yahoo で取れないときの予備。日本版 Yahoo の銘柄ページ(fetch_attention_now.py の quote)から
    (値段, 前日終値, 当日の高値) を返す。始値の段階は始値、それ以外は現在値。今日まだ寄っていなければ None"""
    from fetch_attention_now import quote, num
    q = quote(code)
    if not q or not q["price"] or not str(q["open"].get("updateDateMeta", "")).startswith(today):
        return None
    prev = num(q["prev"].get("value"))
    if not prev or str(q["prev"].get("updateDateMeta", "")) >= today:
        return None
    price = num(q["open"].get("value")) if stage == "open" else q["price"]
    return (price, prev, num(q["high"].get("value"))) if price else None


def prev_closes(today):
    """前営業日の終値の控え。docs/data_groups/prices.json(毎晩PCが書く分割補正済みの終値)の、今日より前の最後の日。
    寄り付き後〜昼の Yahoo の日足は、直近IPOの銘柄で当日の足しか返さないことがあり(2026-12-29・30 の 652A・657A・673A・710A。
    毎日「取れず」になっていた)、前日の終値が日足から引けないときにここから補う"""
    try:
        pr = json.loads((BASE / "docs" / "data_groups" / "prices.json").read_text(encoding="utf-8"))
        dates = pr.get("dates") or []
        i = max((k for k, d in enumerate(dates) if d < today), default=None)
        if i is None:
            return {}
        out = {}
        for code, s in (pr.get("stocks") or {}).items():
            c = s.get("c") or []
            if len(c) == len(dates) and c[i]:
                out[code] = (dates[i], c[i])
        return out
    except Exception:                                       # noqa: BLE001
        return {}


def main(stage="midday"):
    now = datetime.now(JST)
    today = now.strftime("%Y-%m-%d")
    items = json.loads(LIST.read_text(encoding="utf-8")).get("items") or []
    codes = list(dict.fromkeys(str(x.get("code") or "").upper() for x in items))
    codes = [c for c in codes if re.fullmatch(r"\d[0-9A-Z]{3}", c)]
    out, missing, ath, unopened = {}, [], {}, []
    if stage == "open":
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:                                   # noqa: BLE001
            old = {}
        if old.get("date") == today and old.get("stage") == "open" and old.get("p"):
            # 寄っていなかった銘柄に加えて、取れなかった銘柄も取り直す(2026-12-30。前は unopened だけで、直近IPOの取りこぼしが一日中残った)
            redo = [c for c in dict.fromkeys((old.get("unopened") or []) + (old.get("missing") or [])) if c in codes]
            out, ath = dict(old["p"]), dict(old.get("ath") or {})
            missing = []
            codes = redo
            print(f"まだ寄っていなかった {len(codes)} 銘柄だけ取り直す: {' '.join(codes)}", flush=True)
    try:
        ath_state = json.loads(ATH.read_text(encoding="utf-8")).get("s", {})
    except Exception:                                       # noqa: BLE001
        ath_state = {}
    backup = prev_closes(today)
    for code in codes:
        try:
            try:
                res = chart(code)
            except Exception as e:                          # noqa: BLE001
                j = jp_quote(code, today, stage)
                print(f"{code}: 米国版Yahooで取れず({e})。日本版Yahoo → {j}", flush=True)
                if not j:
                    missing.append(code)
                    if stage == "open":
                        unopened.append(code)
                    continue
                out[code] = round((j[0] / j[1] - 1) * 100, 2)
                st = ath_state.get(code)
                if st and j[2] and st[2] < today and j[2] > st[0] * (1 + 1e-9):
                    ath[code] = [st[1], 1 if (datetime.fromisoformat(today) - datetime.fromisoformat(st[1])).days >= 182 else 0]
                continue
            ts = res.get("timestamp") or []
            quote = (res.get("indicators", {}).get("quote") or [{}])[0]
            closes = quote.get("close") or []
            opens = quote.get("open") or []
            days = [datetime.fromtimestamp(t, JST).strftime("%Y-%m-%d") for t in ts]
            meta = res.get("meta", {})
            price = meta.get("regularMarketPrice")
            mt = meta.get("regularMarketTime")
            # 当日に約定があるかは regularMarketTime で見る(日足の当日分が遅れて出ない銘柄があるため)
            if price is None or not mt or datetime.fromtimestamp(mt, JST).strftime("%Y-%m-%d") != today:
                missing.append(code)
                if stage == "open":
                    unopened.append(code)               # 今日まだ約定が無い(寄っていない)
                continue
            if stage == "open":
                # 当日の日足の始値。まだ寄っていない(特別気配など)銘柄は missing
                price = next((o for d, o in zip(days, opens) if d == today and o), None)
                if price is None:
                    missing.append(code)
                    unopened.append(code)
                    continue
            prev = next((c for d, c in zip(reversed(days), reversed(closes)) if c and d < today), None)
            if not prev:
                b = backup.get(code)
                print(f"{code}: 日足に前日の終値が無い(足 {len(days)} 本: {days[:1]}〜{days[-1:]})。控え {b}", flush=True)
                prev = b[1] if b else None
            if not prev:
                missing.append(code)
                continue
            out[code] = round((price / prev - 1) * 100, 2)
            # 当日の高値が前日までの上場来高値を超えていれば記録する(判定は fetch_ath.py と同じ)
            st = ath_state.get(code)
            hi = meta.get("regularMarketDayHigh")
            if st and hi and st[2] < today and hi > st[0] * (1 + 1e-9):
                long_ = (datetime.fromisoformat(today) - datetime.fromisoformat(st[1])).days >= 182
                ath[code] = [st[1], 1 if long_ else 0]
        except Exception as e:                              # noqa: BLE001
            print(f"取得失敗 {e}", flush=True)
            missing.append(code)
        time.sleep(0.4)
    if not out:
        print(f"{today}: 当日の値が1銘柄も無い(休場日か取得失敗)。書き出さない", flush=True)
        return 0
    OUT.write_text(json.dumps({"date": today, "as_of": now.strftime("%Y-%m-%d %H:%M"), "stage": stage, **({"unopened": unopened} if stage == "open" else {}),
                               "p": out, "missing": missing, "ath": ath},
                              ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"attention_live.json({stage}): {len(out)} 銘柄 / 取れず {len(missing)} ({now:%H:%M})", flush=True)
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main("open" if "--open" in sys.argv[1:] else "midday"))
