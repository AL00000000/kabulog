# -*- coding: utf-8 -*-
"""公募割れタブ: 公募割れ銘柄の現在値と「公募価格→現在値」の騰落率(本人の指示 2026-12-17)。

現在値 = Yahooの最新の終値(毎日19:30に build_kobowari.py の後で更新)。上場から30日以内でYahooに無い/判定不能の銘柄は株探の株価。
分割の調整: Yahooの日足は分割調整済みなので、上場日の始値(=初値)と ipokiso の初値の比を分割の倍率とみなす。
  倍率 = 初値 ÷ Yahooの上場日の始値。Yahooの分割履歴は古い銘柄で抜けがあるので使わない。
  倍率が「分母10以下の簡単な分数」から2%以上ずれる/上場日の足が無い/Yahooの分割履歴の積と2%以上違う → 判定不能(別会社がコードを使っている・Yahooのデータが上場時まで無い等)
  騰落率 = 現在値 × 倍率 ÷ 公募価格 − 1(配当は含まない)
上場廃止などでYahooに無い/最終の足が10日以上前 → 現在値なし。平均は現在値の出た銘柄だけで出す。
出力: docs/data_kobowari/now.json  {"updated","items":{"コード|上場日": {...}}}
"""
from __future__ import annotations
import datetime as dt, json, re, threading, time, urllib.request, urllib.error
from fractions import Fraction
from pathlib import Path

BASE = Path(__file__).resolve().parent
SRC = BASE / "docs" / "data_kobowari" / "data.json"
OUT = BASE / "docs" / "data_kobowari" / "now.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
JST = dt.timezone(dt.timedelta(hours=9))


def ymd(ts):
    return dt.datetime.fromtimestamp(ts, JST).date().isoformat()


def yahoo(code, since):
    p1 = int(dt.datetime.fromisoformat(since).replace(tzinfo=JST).timestamp()) - 86400 * 3
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{code}.T?period1={p1}&period2={int(time.time())}&interval=1d&events=split"
    for t in range(4):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30))
            r = d["chart"]["result"][0]
            q = r["indicators"]["quote"][0]
            bars = [(ymd(ts), q["open"][i], q["close"][i]) for i, ts in enumerate(r.get("timestamp") or []) if q["close"][i]]
            sp = 1.0
            for e in ((r.get("events") or {}).get("splits") or {}).values():
                if ymd(e["date"]) > since:
                    sp *= e["numerator"] / e["denominator"]
            return {"bars": bars, "split": sp}
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(3 * (t + 1))
        except Exception:  # noqa: BLE001
            time.sleep(3 * (t + 1))
    return "fail"


def kabutan(code):
    h = urllib.request.urlopen(urllib.request.Request(f"https://kabutan.jp/stock/?code={code}", headers={"User-Agent": UA}), timeout=30).read().decode("utf-8", "ignore")
    m = re.search(r'<span class="kabuka">([\d,\.]+)円', h)
    return float(m.group(1).replace(",", "")) if m else None


def nice(f):
    """f に近い簡単な分数(分母10以下)。2%以内に無ければ None"""
    best = Fraction(f).limit_denominator(10)
    return best if best > 0 and abs(float(best) / f - 1) < 0.02 else None


def main():
    rows = [r for r in json.loads(SRC.read_text(encoding="utf-8"))["rows"]
            if r.get("hatsune") is not None and r.get("kobo") and r["hatsune"] < r["kobo"]]
    today = dt.datetime.now(JST).date()
    res, todo, lock = {}, list(rows), threading.Lock()

    def work():
        while True:
            with lock:
                if not todo:
                    return
                r = todo.pop()
            res[r["code"] + "|" + r["date"]] = (r, yahoo(r["code"], r["date"]))

    ts = [threading.Thread(target=work) for _ in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    items, n = {}, {"ok": 0, "gone": 0, "unknown": 0, "fail": 0}
    for key, (r, bars) in res.items():
        it = {}
        recent = (today - dt.date.fromisoformat(r["date"])).days <= 30
        if bars == "fail":
            it = {"status": "fail"}
        elif not bars or not bars["bars"]:
            if recent:
                time.sleep(3)
                p = kabutan(r["code"])
                it = {"status": "ok", "now": p, "now_date": today.isoformat(), "factor": 1, "src": "株探"} if p else {"status": "gone"}
            else:
                it = {"status": "gone"}
        else:
            sp, bars = bars["split"], bars["bars"]
            last = bars[-1]
            first = next((b for b in bars if b[0] == r["date"]), None)
            if (today - dt.date.fromisoformat(last[0])).days > 10:
                it = {"status": "gone", "last_date": last[0]}
            elif not first or not first[1]:
                it = {"status": "unknown", "why": "Yahooに上場日の足が無い"}
            else:
                f = nice(r["hatsune"] / first[1])
                if f is None:
                    it = {"status": "unknown", "why": f"初値とYahooの上場日の始値の比が{r['hatsune'] / first[1]:.3f}で分割の倍率にならない"}
                elif abs(sp / float(f) - 1) > 0.02:
                    it = {"status": "unknown", "why": f"株価から出した分割の倍率({float(f):g})とYahooの分割履歴({sp:g})が合わない"}
                else:
                    it = {"status": "ok", "now": round(last[2], 1), "now_date": last[0], "factor": float(f), "src": "Yahoo"}
        if it.get("status") == "unknown" and recent:   # 上場直後は分割が無いので株探の株価でよい
            time.sleep(3)
            p = kabutan(r["code"])
            if p:
                it = {"status": "ok", "now": p, "now_date": today.isoformat(), "factor": 1, "src": "株探"}
        if it.get("status") == "ok":
            it["adj_kobo"] = round(r["kobo"] / it["factor"], 2)
            it["ret"] = round((it["now"] * it["factor"] / r["kobo"] - 1) * 100, 2)
        n[it["status"]] += 1
        items[key] = it
    if n["fail"] > len(rows) * 0.2:
        raise SystemExit(f"Yahooの取得失敗が多すぎるので保存しない {n}")
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    for k, v in items.items():   # 取得に失敗した銘柄は前回の値を残す
        if v["status"] == "fail" and k in (old.get("items") or {}):
            items[k] = old["items"][k]
    OUT.write_text(json.dumps({"updated": dt.datetime.now(JST).strftime("%Y-%m-%dT%H:%M+09:00"), "counts": n, "items": items},
                              ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    rs = [v["ret"] for v in items.values() if v.get("ret") is not None]
    print(n, "平均", round(sum(rs) / len(rs), 2) if rs else None)


if __name__ == "__main__":
    main()
