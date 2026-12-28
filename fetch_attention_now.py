# -*- coding: utf-8 -*-
"""「注目銘柄」タブの「今の値段に更新」ボタンで動く。日本株の現在値(ザラバ)の前日比を書く。
本人の依頼 2026-12-28「更新ボタンをつけて、最新の、現ザラバの値段に更新する」「一番ディレイがかかっていない」。

取得元は Yahoo!ファイナンス(日本版)の銘柄ページ。ページに埋め込まれた priceBoard に現在値と delayMinutes(0=リアルタイム)、
detailData に前日終値・始値・高値が入っている。株探と Yahoo(米国版)の chart API は約15分遅れ(2026-12-28 実測)なので使わない。

出力: docs/data_groups/attention_now.json  … attention_live.json と同じ形(stage="now")。
  attention_live.json とファイルを分けて、Actions の前引け・始値の取得(attention-live.yml)の判定を乱さない。
  表は2つのうち取得時刻(as_of)が新しい方を使う。
今日まだ寄っていない銘柄は missing に入れる(前日の値で埋めない)。米国株は対象外(us_prices / us_morning のまま)。
標準ライブラリだけで動く。
"""
import json
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).parent
LIST = BASE / "docs" / "data_personal" / "bottom-up.json"
OUT = BASE / "docs" / "data_groups" / "attention_now.json"
ATH = BASE / "docs" / "data_ath" / "state.json"
JST = timezone(timedelta(hours=9))
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def num(v):
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None


def grab(s, key):
    """ページ内の RSC データ(\\" でエスケープされた JSON)から "key":{...} の中身を取る"""
    m = re.search(r'"' + key + r'":(\{[^{}]*\})', s)
    if not m:
        return {}
    try:
        return json.loads(m.group(1))
    except ValueError:
        return {}


def quote(code):
    last, sfx = None, [".T", ".N", ".F", ".S"]             # 名証・福証・札証だけの銘柄は .T が 404(例 7485)
    for attempt in range(6):
        url = f"https://finance.yahoo.co.jp/quote/{code}{sfx[0]}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ja"})
            with urllib.request.urlopen(req, timeout=20) as r:
                s = r.read().decode("utf-8", "replace").replace('\\"', '"')
            i = s.find('"priceBoard":')
            if i < 0:
                raise RuntimeError("priceBoard なし")
            board = s[i:i + 3000]
            price = num((re.search(r'"price":\{"value":"([^"]*)"', board) or [None, None])[1])
            delay = (re.search(r'"delayMinutes":(\d+)', board) or [None, None])[1]
            time.sleep(0.5)
            return {"price": price, "delay": int(delay) if delay else None,
                    "prev": grab(s, "previousPrice"), "open": grab(s, "openPrice"), "high": grab(s, "highPrice")}
        except Exception as e:                              # noqa: BLE001
            last = e
            if getattr(e, "code", None) == 404 and len(sfx) > 1:
                sfx.pop(0)
                continue
            if attempt >= 2:
                break
            time.sleep(2 + attempt * 3)
    raise RuntimeError(f"{code}: {last}")


def main():
    now = datetime.now(JST)
    today = now.strftime("%Y-%m-%d")
    items = json.loads(LIST.read_text(encoding="utf-8")).get("items") or []
    codes = list(dict.fromkeys(str(x.get("code") or "").upper() for x in items))
    codes = [c for c in codes if re.fullmatch(r"\d[0-9A-Z]{3}", c)]
    try:
        ath_state = json.loads(ATH.read_text(encoding="utf-8")).get("s", {})
    except Exception:                                       # noqa: BLE001
        ath_state = {}

    def one(code):
        try:
            return code, quote(code)
        except Exception as e:                              # noqa: BLE001
            print(f"取得失敗 {e}", flush=True)
            return code, None

    with ThreadPoolExecutor(2) as ex:                       # 2本で約50銘柄を30秒ほど。4本で続けて取ると Yahoo に弾かれた(2026-12-28)
        got = list(ex.map(one, codes))
    out, missing, ath, delays, late = {}, [], {}, [], {}
    for code, q in got:
        # 今日寄ったかは始値の日付で見る(寄る前は前日の始値が出ている)
        if not q or not q["price"] or not str(q["open"].get("updateDateMeta", "")).startswith(today):
            missing.append(code)
            continue
        prev = num(q["prev"].get("value"))
        if not prev or str(q["prev"].get("updateDateMeta", "")) >= today:
            missing.append(code)
            continue
        out[code] = round((q["price"] / prev - 1) * 100, 2)
        if q["delay"]:
            delays.append(q["delay"])
            late[code] = q["delay"]                     # 名証だけの銘柄などは15分遅れ(2026-12-28 7485)
        st, hi = ath_state.get(code), num(q["high"].get("value"))
        if st and hi and st[2] < today and hi > st[0] * (1 + 1e-9):
            long_ = (datetime.fromisoformat(today) - datetime.fromisoformat(st[1])).days >= 182
            ath[code] = [st[1], 1 if long_ else 0]
    if not out:
        print(f"{today}: 今日の値が1銘柄も無い(休場日・寄り前・取得失敗)。書き出さない", flush=True)
        return 0
    OUT.write_text(json.dumps({"date": today, "as_of": now.strftime("%Y-%m-%d %H:%M"), "stage": "now",
                               "delay": max(delays) if delays else 0, "late": late, "p": out, "missing": missing, "ath": ath},
                              ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"attention_now.json: {len(out)} 銘柄 / 取れず {len(missing)} {missing} / 遅れ最大 {max(delays) if delays else '?'}分 ({now:%H:%M})", flush=True)
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
