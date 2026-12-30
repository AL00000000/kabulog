# -*- coding: utf-8 -*-
"""全上場銘柄の騰落率（1・5・10・20営業日、3ヶ月・半年・1年）を docs/data_stock/ret.json に書く。
個別銘柄のページ（docs/shoukai.html?code=XXXX）の一番上に出す（本人の依頼 2026-12-30）。

- 株価は Yahoo の日足終値（株式分割は調整済み）。営業日は市場全体の取引日で数え、その日の値が無い銘柄は直前の終値を使う
- 3ヶ月・半年・1年は暦の同じ日（休みなら直前の取引日）の終値から
- 決算資料の全読み（適時開示ピックアップ・事業整理の開示を含む）に載せた開示は、発表の直前の終値からの騰落率も
  docs/data_stock/since.json に書く（本人の依頼 2026-12-30）
- Yahoo に基準日の値が無い銘柄と、TradingView の前日比と食い違う銘柄は、株探の終値で穴を埋める
"""
import calendar
import datetime as dt
import json
import sys
import time
import urllib.request
from bisect import bisect_right
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "kessan_read"))
import run  # noqa: E402

OUT = ROOT / "docs" / "data_stock" / "ret.json"
SINCE = OUT.with_name("since.json")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"}
JST = run.JST
DAYS = [1, 5, 10, 20]
MONTHS = [3, 6, 12]


def spark(codes):
    """最大20銘柄の2年分の終値。{code: [(日付, 終値)]}"""
    u = ("https://query1.finance.yahoo.com/v7/finance/spark?symbols=" + ",".join(c + ".T" for c in codes)
         + "&range=2y&interval=1d")
    for k in range(4):
        try:
            js = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40))
            out = {}
            for x in js["spark"]["result"]:
                y = x["response"][0]
                q = y["indicators"]["quote"][0].get("close") or []
                out[x["symbol"][:-2]] = [(dt.datetime.fromtimestamp(t, JST).date().isoformat(), v)
                                         for t, v in zip(y.get("timestamp") or [], q) if v]
            return out
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(4 * (k + 1))
    print("取得失敗", codes[0], "ほか", len(codes), type(err).__name__)
    return {}


def back(d, m):
    """m か月前の同じ日（無ければ月末）"""
    y, mo = divmod(d.year * 12 + d.month - 1 - m, 12)
    return dt.date(y, mo + 1, min(d.day, calendar.monthrange(y, mo + 1)[1])).isoformat()


def rets(s, base):
    """s=[(日付,終値)] base=[基準日…]。上場前は None"""
    ds = [d for d, _ in s]
    out = []
    for b in base:
        i = bisect_right(ds, b) - 1
        out.append(round((s[-1][1] / s[i][1] - 1) * 100, 1) if i >= 0 else None)
    return out


def fill(s, kb, need):
    """Yahoo に無い日を株探の終値（分割未調整）で埋める。前後の共通の日で比が同じときだけ、その比を掛けて使う"""
    ya = dict(s)
    both = sorted(d for d in ya if d in kb)
    for d in need:
        if d in ya or d not in kb or not both or d < both[0]:
            continue
        i = bisect_right(both, d)
        p, n = both[i - 1], both[min(i, len(both) - 1)]
        a, b = ya[p] / kb[p], ya[n] / kb[n]
        if abs(a / b - 1) < 0.01:
            ya[d] = kb[d] * a
    return sorted(ya.items())


def news():
    """載せた開示の {キー: (コード, 最初に売買できる日)}。15:30以降と休みの日の開示は次の営業日
    キーは k|コード|発表日（決算資料）、p|コード|選んだ日（ピックアップ。開示が複数なら最初の1本）、j|開示のURLのファイル名（事業整理）、n|コード|発表日（サイゼリヤ型）"""
    hol = run.kj.holidays()
    day = lambda d, hm: run.react_day(dt.date.fromisoformat(d), hm, hol).isoformat()  # noqa: E731
    js = lambda p: json.loads(p.read_text(encoding="utf-8"))  # noqa: E731
    out = {}
    kr = js(run.OUT / "data.json")
    ev = {(e["code"], e["date"]): e["react"] for e in run.load().values()}
    for e in kr["stars"] + kr["sec"] + kr["st"]:
        r = e.get("react") or ev.get((e["code"], e["date"]))
        if r:
            out[f"k|{e['code']}|{e['date']}"] = (e["code"], r)
    nf = run.OUT / "neage.json"
    for e in js(nf)["cand"] if nf.exists() else []:
        out[f"n|{e['code']}|{e['date']}"] = (e["code"], e["react"])
    for d in js(ROOT / "docs/data_pu/data.json")["days"]:
        for p in d["picks"]:
            w = []
            for x in p["disclosures"]:
                md, hm = x["when"].split()
                y = int(d["date"][:4]) - (md.replace("/", "-") > d["date"][5:])      # 年をまたぐ開示
                w.append(day(f"{y}-{md.replace('/', '-')}", hm))
            if w:
                out[f"p|{p['code']}|{d['date']}"] = (p["code"], min(w))
    for f in (ROOT / "docs/data_jigyou").glob("20*.json"):
        d = js(f)
        for i in d["items"]:
            out["j|" + i["url"].rsplit("/", 1)[-1]] = (i["code"], day(d["date"], i["time"]))
    return out


def since(px, cal, items):
    """{キー: [基準日, 騰落率]}。基準は発表の直前の終値。発表後にまだ取引が無ければ騰落率は null"""
    out = {}
    for k, (c, r) in items.items():
        s = px.get(c)
        if not s or r <= cal[0]:
            continue
        ds = [d for d, _ in s]
        i = bisect_right(ds, r) - 1
        if i >= 0 and ds[i] == r:
            i -= 1
        i = max(i, 0)                                        # 上場日の開示は前日の終値が無いので、初日の終値から
        if ds[i] <= r:
            out[k] = [ds[i], round((s[-1][1] / s[i][1] - 1) * 100, 1) if ds[-1] >= r else None]
    return out


def tv():
    cols = ["name", "exchange", "close", "market_cap_basic", "average_volume_10d_calc", "change"]
    rows = run.fp.http_json(run.fp.TV, {"columns": cols, "options": {"lang": "ja"}, "range": [0, 6000],
                                        "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"}})["data"]
    m = {}
    for r in rows:
        code, ex, close, cap, vol, chg = r["d"]
        if str(code) not in m or ex == "TSE":
            m[str(code)] = (round(cap / 1e8, 1) if cap else None, round(close * vol / 1e8, 2) if close and vol else None, chg)
    return m


def main():
    names = {r[0]: r[1] for r in json.loads((ROOT / "docs/data_names/stocks.json").read_text(encoding="utf-8"))["stocks"]
             if not run.FUND.search(r[1])}
    m = tv()
    codes = [c for c in names if m.get(c, [None])[0]]        # 時価総額のある会社（ETFなどを除く）
    px = {}
    with ThreadPoolExecutor(4) as ex:
        for r in ex.map(spark, [codes[i:i + 20] for i in range(0, len(codes), 20)]):
            px.update(r)
    px = {c: s for c, s in px.items() if s}
    if len(px) < len(codes) * 0.9:
        print(f"株価が {len(px)}/{len(codes)} 銘柄しか取れないので前回のまま残す")
        return 1
    cnt = Counter(d for s in px.values() for d, _ in s)
    cal = sorted(d for d, n in cnt.items() if n > len(px) * 0.3)
    last = cal[-1]
    old = ROOT / "docs/data_stock/ret.json"
    if old.exists() and json.loads(old.read_text(encoding="utf-8"))["last"] > last:      # 早朝などは Yahoo に前日の終値が無いことがある
        print(f"Yahoo の最新が {last} で、前回より古いので残す")
        return 0
    base = [cal[-1 - n] for n in DAYS] + [back(dt.date.fromisoformat(last), k) for k in MONTHS]
    # 前日比が TradingView と0.3ポイント以上ずれる銘柄と、基準日の値が Yahoo に無い銘柄は、株探の終値で穴を埋める
    # （順番は、決算資料の全読みに出ている会社、前日比のずれ、売買代金の大きい順。1日300銘柄まで）
    kr = json.loads((run.OUT / "data.json").read_text(encoding="utf-8"))
    tab = {e["code"] for k in ("stars", "sec", "st") for e in kr[k]}
    need = set(base) | {last}
    odd = {c for c, s in px.items() if m[c][2] is not None and abs(rets(s, base)[0] - m[c][2]) > 0.3}
    hole = {c for c, s in px.items() if any(d > s[0][0] for d in need - {d for d, _ in s})}
    items = news()
    nneed = {}                                               # 開示の直前の営業日。ここが欠けると基準の終値がずれる
    for c, r in items.values():
        i = bisect_right(cal, r) - 1
        i -= i >= 0 and cal[i] == r
        if c in px and i >= 0 and cal[i] > px[c][0][0]:
            nneed.setdefault(c, set()).add(cal[i])
    gap = {c for c, x in nneed.items() if x - {d for d, _ in px[c]}}
    order = sorted(odd | hole | gap, key=lambda c: (c not in tab, c not in gap, c not in odd, -(m[c][1] or 0)))
    fixed = 0
    for c in order[:300]:
        k = run.kj.kabutan_daily(c)
        time.sleep(1.0)
        if k:
            px[c] = fill(px[c], {r[0]: r[4] for r in k if r[0] <= last}, need | nneed.get(c, set()))
            fixed += 1
    first = {c: s[0] for c, s in px.items()}
    rows = {}
    for c, s in px.items():
        r = rets(s, base)
        row = [names[c], round(s[-1][1], 1), m[c][0], m[c][1], r]
        # 1年前の値が無い銘柄だけ、値のある最初の日と、そこからの騰落率を付ける。最終日が古い銘柄はその日も
        if r[-1] is None or s[-1][0] != last:
            row.append([first[c][0], round((s[-1][1] / first[c][1] - 1) * 100, 1)] if r[-1] is None else None)
        if s[-1][0] != last:
            row.append(s[-1][0])
        rows[c] = row
    left = sum(1 for c in odd if abs(rets(px[c], base)[0] - m[c][2]) > 0.3)
    print(f"{len(rows)}銘柄 {last} / 前日比のずれ {len(odd)}→{left} / 基準日の欠け {len(hole)} / 株探で確かめた {fixed}")
    sc = since(px, cal, items)
    print(f"発表からの騰落率 {len(sc)}/{len(items)}件 / 直前の終値の欠け {len(gap)}銘柄")
    SINCE.write_text(json.dumps({"last": last, "r": {}}, ensure_ascii=False)[:-2] + "\n"
                     + ",\n".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in sorted(sc.items())) + "\n}}\n", encoding="utf-8")
    js = dict(last=last, base=base, cols=["1日", "5営業日", "10営業日", "20営業日", "3ヶ月", "半年", "1年"], r=rows)
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    if {k: v for k, v in old.items() if k != "updated"} == js:
        return 0
    OUT.parent.mkdir(exist_ok=True)
    head = json.dumps({"updated": dt.datetime.now(JST).isoformat(timespec="minutes"), **{k: v for k, v in js.items() if k != "r"}}, ensure_ascii=False)
    OUT.write_text(head[:-1] + ', "r": {\n' + ",\n".join(f"{json.dumps(c)}: {json.dumps(v, ensure_ascii=False, separators=(',', ':'))}" for c, v in sorted(rows.items())) + "\n}}\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except Exception as e:  # noqa: BLE001  決算の読み込みと同じタスクで動くので、失敗しても止めない（ページに日付が出る）
        print("騰落率の更新に失敗（前回のまま）", type(e).__name__, e)
