# -*- coding: utf-8 -*-
"""TOPIX逆張り優良株（旧C案・優良株の逆張り）の「今日は買いの日か」と「今の買付対象」を毎日出す。

ルール（2026-12-23のバックテスト C-2。優良株の近似はAIが決めたもの、財務は使っていない）:
  買いの日   = TOPIX（1306のYahoo日足で近似）の終値が、直近250営業日の終値の最高値から −15%以上 下げている日
  優良株     = 20営業日平均の売買代金（終値×出来高）が50億円以上、750営業日前より終値が高い、上場から750営業日以上
  買付対象   = 優良株のうち、終値が直近250営業日の終値の最高値から −25%以上 下げている銘柄
  買い方     = 買いの日の終値で総資産の10%ずつ（株とTOPIXの合計は130%まで）。普段はTOPIXを100%
  売り       = TOPIXが250日高値から −10%以内に戻ったら全部売ってTOPIXへ
対象銘柄 = docs/data_period/prices.json の東証P/S/G ＋ kessan_jump/cache/codes_initial.json（売買代金の大きい銘柄）。
出力: docs/data_kenshoc/data.json（表示用）, docs/data_kenshoc/new.json（NEWバッジ用：new_at は買いの日になった日／買いの日に対象が増えた日だけ進む）
GitHub Actions（kensho_c.yml）で平日の9:30ごろ（暫定）と大引け後に動く。標準ライブラリだけで動く。
9:30の回（--early）はYahooの日足の当日分（その時点の値段）で判定する暫定。買いの日でなければTOPIXの判定だけ書き換え、
買付対象の一覧は前の大引けのまま。買いの日なら一覧も暫定値で作り直し、NEWを出す（本人の指示 2026-12-24「9:30の暫定価格でのNEW」）。
"""
import json, sys, time, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "docs" / "data_kenshoc"
JST = timezone(timedelta(hours=9))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
TPX_DD, STOCK_DD, TURN, YEARS_D, EXIT_DD = -0.15, -0.25, 5e9, 750, -0.10


def chart(code, rng="5y"):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{code}.T?range={rng}&interval=1d"
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
                d = json.load(r)["chart"]["result"]
            if not d:
                return None
            d = d[0]; q = d["indicators"]["quote"][0]
            rows = [(datetime.fromtimestamp(t, JST).date().isoformat(), c, v) for t, c, v in zip(d.get("timestamp") or [], q["close"], q["volume"]) if c]
            return rows
        except Exception as e:  # noqa
            print("chart", code, e, flush=True); time.sleep(5 * (k + 1))
    return None


def clean_tpx(rows):
    """1306は日によって1/10の値などが混じるので、前後21日の中央値から0.6〜1.6倍を外れた日は捨てる。"""
    import statistics
    cs = [c for _, c, _ in rows]; out = []
    for i, (d, c, v) in enumerate(rows):
        w = cs[max(0, i - 10):i + 11]; m = statistics.median(w)
        if 0.6 <= c / m <= 1.6:
            out.append((d, c, v))
    return out


def shares(code, cache):
    rec = cache.get(code)
    today = datetime.now(JST).date()
    if rec and (today - datetime.fromisoformat(rec["d"]).date()).days < 30:
        return rec["n"]
    n = None
    if _KB_OK[0]:
        try:
            sys.path.insert(0, str(BASE)); import fetch_period as fp
            time.sleep(1.2); n = fp.fetch_shares(code)
        except Exception as e:  # noqa
            print("shares", code, e)
            if "405" in str(e) or "403" in str(e):
                _KB_OK[0] = False   # GitHub Actionsからは株探に断られる。前に取った株数（shares.json）を使う
    if n:
        cache[code] = {"n": n, "d": today.isoformat()}
    return n or (rec or {}).get("n")


_KB_OK = [True]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    P = json.loads((BASE / "docs" / "data_period" / "prices.json").read_text(encoding="utf-8"))
    names = {c: v.get("n") for c, v in P["stocks"].items()}
    univ = {c for c, v in P["stocks"].items() if v.get("m") in ("東Ｐ", "東Ｓ", "東Ｇ")}
    ci = BASE / "kessan_jump" / "cache" / "codes_initial.json"
    if ci.exists():
        univ |= set(json.loads(ci.read_text(encoding="utf-8")))
    nm = BASE / "kessan_jump" / "cache" / "names.json"
    if nm.exists():
        for k, v in json.loads(nm.read_text(encoding="utf-8")).items():
            names.setdefault(k, v if isinstance(v, str) else (v or {}).get("n"))

    tp = clean_tpx(chart("1306", "2y") or [])
    if len(tp) < 260:
        sys.exit("TOPIX(1306) の日足が足りない")
    last = tp[-1][0]
    hi = max(c for _, c, _ in tp[-250:]); tdd = tp[-1][1] / hi - 1
    # 直近2年の買いの日の並び（表示用）
    hist = []
    for i in range(249, len(tp)):
        h = max(c for _, c, _ in tp[i - 249:i + 1]); hist.append([tp[i][0], round(tp[i][1] / h - 1, 4)])
    buy = tdd <= TPX_DD
    early = "--early" in sys.argv
    now = datetime.now(JST)
    prov = last == now.date().isoformat() and now.hour < 16   # 当日分の足が大引け前＝場中の暫定値
    dp = OUT / "data.json"
    if early and not buy and dp.exists():
        if True:
            d = json.loads(dp.read_text(encoding="utf-8"))
            d.update(early=dict(at=now.isoformat(timespec="minutes"), date=last, prov=prov, close=tp[-1][1], high250=hi, dd=round(tdd, 4), buy=False))
            dp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        print("early", last, "TOPIX", round(tdd * 100, 1), "% buy", buy)
        return

    good, cands, near, goods = 0, [], [], []
    for n, code in enumerate(sorted(univ)):
        rows = chart(code)
        time.sleep(0.25)
        if not rows or len(rows) < YEARS_D + 1:
            continue
        cs = [c for _, c, _ in rows]
        t20 = sum(c * v for _, c, v in rows[-20:] if v) / 20
        if t20 < TURN or cs[-1] <= cs[-1 - YEARS_D]:
            continue
        good += 1
        h250 = max(cs[-250:]); dd = cs[-1] / h250 - 1
        rec = dict(code=code, name=names.get(code) or code, close=cs[-1], date=rows[-1][0], high250=h250,
                   high250_date=rows[len(rows) - 250 + cs[-250:].index(h250)][0], dd=round(dd, 4),
                   t20=round(t20 / 1e8, 1), r3y=round(cs[-1] / cs[-1 - YEARS_D] - 1, 4))
        goods.append(rec)   # 点灯したときの買付候補（3年前より高い優良株）を全部載せる（本人の指示 2026-12-26）
        if dd <= STOCK_DD:
            cands.append(rec)
        elif dd <= -0.18:
            near.append(rec)
    cache_p = OUT / "shares.json"
    cache = json.loads(cache_p.read_text(encoding="utf-8")) if cache_p.exists() else {}
    for r in goods:
        s = shares(r["code"], cache)
        r["mcap"] = round(r["close"] * s / 1e8) if s else None
    cache_p.write_text(json.dumps(cache, ensure_ascii=False, indent=0), encoding="utf-8")
    cands.sort(key=lambda r: r["dd"]); near.sort(key=lambda r: r["dd"]); goods.sort(key=lambda r: r["dd"])

    prev_p = OUT / "new.json"
    prev = json.loads(prev_p.read_text(encoding="utf-8")) if prev_p.exists() else {}
    new_at = prev.get("new_at", "")
    codes_now = sorted(r["code"] for r in cands)
    if buy and (not prev.get("buy") or set(codes_now) - set(prev.get("codes", []))):
        new_at = last   # 買いの日になった日、または買いの日に対象が増えた日だけNEW
    data = dict(updated=last, generated=datetime.now(JST).isoformat(timespec="minutes"), buy=buy, provisional=prov,
                exit_line=EXIT_DD, rules=dict(tpx_dd=TPX_DD, stock_dd=STOCK_DD, turnover_oku=TURN / 1e8, years_days=YEARS_D),
                topix=dict(close=tp[-1][1], high250=hi, dd=round(tdd, 4)), n_good=good, n_univ=len(univ),
                candidates=cands, near=near, goods=goods, tpx_hist=hist[-500:])
    (OUT / "data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    if prov:
        data["early"] = dict(at=now.isoformat(timespec="minutes"), date=last, prov=True, close=tp[-1][1], high250=hi, dd=round(tdd, 4), buy=buy)
    prev_p.write_text(json.dumps(dict(updated=last, new_at=new_at, buy=buy, codes=codes_now), ensure_ascii=False), encoding="utf-8")
    print("updated", last, "TOPIX", round(tdd * 100, 1), "% buy", buy, "good", good, "cands", len(cands), "near", len(near))


if __name__ == "__main__":
    main()
