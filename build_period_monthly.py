# -*- coding: utf-8 -*-
"""期間騰落率タブの「月末ぶん」(日足の過去ぶん data_long より前)を作る。

本人の指示(2026-12-18)「開始日を今の1日ごと選べる機能は一応残しつつ、可能な限り遡ってデータを集め、
起点日を毎年1月1日と7月1日を選べるようにして、ネットを遡れば出てくる限界までデータを集めてほしい」。

1/1・7/1 起点の騰落率に要るのは「前年12月末」「6月末」の終値なので、日足ではなく **月末の終値** を持つ。
(日足で1999年から持つと 3,800銘柄×6,500日で100MB級になりページで読めない)
  - 銘柄: Yahoo の月足(interval=1mo)の close。分割・併合だけ遡って調整、配当は調整なし(日足側と同じ)。
          月足の終値 = その月の最終営業日の日足終値 であることを 7203・6920 の全月で確認済み(不一致0)。
  - 日付: 日経平均(^N225)の日足から、各月の最終営業日を取る。
  - 期間: 銘柄の月足が始まる 1999年5月 〜 日足の過去ぶん(data_long)の初日の前の月末。
  - 指数: 日経平均 = ^N225 そのもの / TOPIX = 1305(ダイワTOPIX ETF・2008年1月〜)を、
          data_long の初日で本物の TOPIX にそろえる倍率を掛けて代用 / グロース250 = 2516(マザーズETF・2018年1月〜)を同様に代用。
          S&P500・ナスダック・SOX = Yahoo の指数の日足を「各月末(日本の日付)以前の最新の終値」で。
  - 母集団: 期間騰落率(全銘柄)・グループ別・東証33業種の3ファイルの銘柄の和集合。**今ある銘柄だけ**(上場廃止は入らない)。

出力: docs/data_monthly/{index,period,groups,sector33}.json
キャッシュ: cache_period/monthly.json {code: [[YYYY-MM, close], ...]}。分割が後から起きると Yahoo は過去の月足ごと
          割り戻すので、取得から7日以上たった銘柄を古い順に1回 ROTATE 件ずつ取り直す(平日17:10の期間騰落率タスクの中で。
          全件は約70分かかりタスクの制限時間を越えるため。5営業日で一巡する)。銘柄ごとの取得日は cache_period/monthly_meta.json

  py build_period_monthly.py            … キャッシュに無い銘柄だけ取得して書き出す
  py build_period_monthly.py --refetch  … 全銘柄を取り直す(約40分)
  py build_period_monthly.py --no-fetch … キャッシュだけで書き出す
"""
import argparse
import datetime as dt
import json
import sys
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).parent
sys.path.insert(0, str(BASE))
import fetch_period as fp  # noqa: E402

OUT = BASE / "docs" / "data_monthly"
CACHE = BASE / "cache_period" / "monthly.json"
META = BASE / "cache_period" / "monthly_meta.json"
REFETCH_DAYS = 7
ROTATE = 800
UA = {"User-Agent": "Mozilla/5.0"}
SRC = {"all": "data_period/prices.json", "grp": "data_groups/prices.json", "sec": "data_sector33/prices.json"}
NAME = {"all": "period", "grp": "groups", "sec": "sector33"}
SEAM_MONTH = ""


def chart(sym, interval):
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1=0&period2=9999999999&interval={interval}"
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r:
        res = json.load(r)["chart"]["result"][0]
    off = res["meta"].get("gmtoffset", 0)
    cl = res["indicators"]["quote"][0]["close"]
    out = []
    for t, c in zip(res.get("timestamp") or [], cl):
        if c is None:
            continue
        out.append([dt.datetime.fromtimestamp(t + off, dt.UTC).strftime("%Y-%m-%d"), float(c)])
    return out


def monthly(sym):
    """[[YYYY-MM, 月末終値], ...]。同じ月に2本あれば(当月の途中の足など)後のほうを使う"""
    m = {}
    for d, c in chart(sym, "1mo"):
        m[d[:7]] = c
    return sorted(m.items())


BIG = (10, 20, 25, 50, 100, 200, 500, 1000)


def fix_unadjusted(rows, code):
    """Yahoo の月足の明らかな崩れを捨てる。2〜5倍の飛びは本物の値動き(例: 東京電力 2011年3月 -78%)と
    見分けがつかないので触らない。10倍以上で整数倍に近いものだけ:
      - 3か月以内に元の水準へ戻る → その月だけ単位が崩れた値とみて、その月を捨てる
      - 戻らない → 分割の調整漏れか、別の会社の株価がつながっている(スカイマーク 9204 の旧株など)。
        どちらか見分けられないので倍率を当て推量せず、**飛ぶ前の月を全部捨てる**(その銘柄はそこから始まる扱い)"""
    rows = [list(r) for r in rows]
    i = 1
    while i < len(rows):
        a, b = rows[i - 1][1], rows[i][1]
        if a and b:
            r = a / b if a > b else b / a
            f = min(BIG, key=lambda x: abs(r / x - 1))
            if r >= 8 and abs(r / f - 1) <= 0.12:
                back = next((j for j in range(i + 1, min(i + 4, len(rows))) if rows[j][1] and 0.7 < rows[j][1] / a < 1.4), None)
                if back:
                    for j in range(i, back):
                        rows[j][1] = None
                    print(f"  崩れた月を捨てる {code} {rows[i][0]}〜{rows[back - 1][0]}", flush=True)
                    i = back
                    continue
                for j in range(i):
                    rows[j][1] = None
                print(f"  {rows[i][0]}より前を捨てる {code}({r:.0f}倍の飛び)", flush=True)
        i += 1
    return [r for r in rows if r[1]]


def anchor_scale(rows, code, daily_at):
    """つなぎ目の月(2024年6月)の月足終値を、手元の日足(data_long・分割補正済み)の同じ日の終値と比べる。
    2%を超えてずれる銘柄は月末ぶんを使わない(日足とつながらない値を出さないため)"""
    m = dict(rows)
    mon, day = m.get(SEAM_MONTH), daily_at.get(code)
    if not mon or not day:
        return rows
    k = day / mon
    if abs(k - 1) <= 0.02:
        return rows
    # 合わないのは Yahoo 側の株価が壊れている銘柄(例: 5537 は値が何か月も同じで分割とも合わない)。直さず使わない
    print(f"  日足と合わないので月末ぶんを使わない {code}(月足 {mon} / 日足 {day})", flush=True)
    return []


def topix_year_end():
    """JPX「TOPIXの過去の推移(終値ベース)」から {年: 年末値}"""
    import xlrd
    u = "https://www.jpx.co.jp/markets/indices/topix/tvdivq00000030ne-att/topixyear_j.xls"
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r:
        sh = xlrd.open_workbook(file_contents=r.read()).sheet_by_index(0)
    out = {}
    for i in range(sh.nrows):
        y, v = sh.cell_value(i, 1), sh.cell_value(i, 7)
        if isinstance(y, float) and 1900 < y < 2100 and isinstance(v, float) and v > 0:
            out[int(y)] = v
    return out


LISTING = BASE / "cache_period" / "listing.json"     # {code: "YYYY-MM-DD" or ""}  上場年月日
IPO_CACHE = BASE / "cache_period" / "ipo_first.json"  # {code: [date, close, 取得日]}


def listing_date(code):
    """Yahoo!ファイナンスのプロフィールの「上場年月日」。日まで無い(古い会社)・取れないときは "" """
    import re
    u = f"https://finance.yahoo.co.jp/quote/{code}.T/profile"
    h = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30).read().decode("utf-8", "ignore")
    i = h.find("上場年月日")
    m = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", h[i:i + 1500]) if i >= 0 else None
    return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}" if m else ""


def first_daily(sym, ymd):
    """上場日を含む日足の最初の足 [日付, 終値]"""
    t0 = int(dt.datetime.fromisoformat(ymd).replace(tzinfo=dt.UTC).timestamp()) - 86400 * 3
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1={t0}&period2={t0 + 86400 * 40}&interval=1d"
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r:
        res = json.load(r)["chart"]["result"][0]
    off = res["meta"].get("gmtoffset", 0)
    for t, c in zip(res.get("timestamp") or [], res["indicators"]["quote"][0]["close"]):
        if c is not None:
            return [dt.datetime.fromtimestamp(t + off, dt.UTC).strftime("%Y-%m-%d"), float(c)]
    return None


def build_ipo(codes, cache, fixed, refreshed, no_fetch):
    """開始日より後に上場した銘柄の起点 = 上場初日の終値(本人の指示 2026-12-18)。
    Yahoo の株価は上場日より後から始まる銘柄が多い(例: レーザーテックは1990年上場だが月足は2010年2月から)ので、
    上場年月日を Yahoo!ファイナンスのプロフィールで確かめ、**株価が上場月から始まっている銘柄だけ**上場初日の終値を持つ。
    出力 docs/data_monthly/ipo.json {code: [上場日, 上場初日の終値(つなぎ目より後の上場は null=日足を使う)]}"""
    lst = fp.load_json(LISTING, {}) or {}
    ipo = fp.load_json(IPO_CACHE, {}) or {}
    today = dt.date.today().isoformat()
    if not no_fetch:
        miss = [c for c in codes if c not in lst]
        print(f"上場年月日の取得 {len(miss)} 銘柄", flush=True)
        for i, c in enumerate(miss, 1):
            for att in range(3):
                try:
                    lst[c] = listing_date(c)
                    break
                except urllib.error.HTTPError as e:
                    if e.code == 404:
                        lst[c] = ""
                        break
                    time.sleep(3)
                except Exception:
                    time.sleep(3)
            time.sleep(0.6)
            if i % 200 == 0:
                fp.save_json(LISTING, lst)
                print(f"  {i}/{len(miss)}", flush=True)
        fp.save_json(LISTING, lst)
    out = {}
    nseam = 0
    for c in codes:
        L = lst.get(c) or ""
        rows = cache.get(c) or []
        if not L or L <= "1999-06-01":
            continue
        if L >= SEAM:
            out[c] = [L, None]          # 日足(data_long/data_period)の最初の値を使う
            nseam += 1
            continue
        if not rows:
            continue
        if rows[0][0] != L[:7] or min(fixed.get(c) or {"9": 0}) != L[:7]:   # 株価が上場月から始まっていない(崩れで捨てた銘柄も) → 上場初日の値は無い
            continue
        hit = ipo.get(c)
        if not no_fetch and (not hit or hit[0] != L or c in refreshed):
            try:
                fd = first_daily(f"{c}.T", L)
                hit = [fd[0], round(fd[1], 4), today] if fd else None
            except Exception:
                hit = None
            time.sleep(0.25)
            if hit:
                ipo[c] = hit
        if not hit:
            continue
        # 最初の足が上場日から5日以上ずれる・月末値と桁が違う(分割の取り違え)ものは使わない
        if (dt.date.fromisoformat(hit[0]) - dt.date.fromisoformat(L)).days > 5:
            continue
        if not (0.25 < hit[1] / rows[0][1] < 4):
            continue
        out[c] = [L, fp.compact_price(hit[1])]
    fp.save_json(IPO_CACHE, ipo, compact=True)
    fp.save_json(OUT / "ipo.json", out, compact=True)
    print(f"ipo.json {len(out)} 銘柄(うち日足を使う {nseam})", flush=True)


SEAM = ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refetch", action="store_true")
    ap.add_argument("--no-fetch", action="store_true")
    a = ap.parse_args()

    long_idx = fp.load_json(BASE / "docs" / "data_long" / "index.json", {}) or {}
    long_dates = long_idx.get("dates") or []
    seam = long_dates[0] if long_dates else fp.load_json(BASE / "docs" / "data_period" / "prices.json", {})["dates"][0]

    srcs = {k: fp.load_json(BASE / "docs" / v, {}) for k, v in SRC.items()}
    codes = sorted(set().union(*[set((s or {}).get("stocks") or {}) for s in srcs.values()]))
    print(f"銘柄 {len(codes)} / つなぎ目 {seam}", flush=True)

    global SEAM
    SEAM = seam
    refreshed = set()
    cache = fp.load_json(CACHE, {}) or {}
    meta = fp.load_json(META, {}) or {}
    at = meta.get("at") or {}
    today = dt.date.today().isoformat()
    if not a.no_fetch:
        if a.refetch:
            todo = codes
        else:
            miss = [c for c in codes if c not in cache]
            old = sorted((c for c in codes if c in cache and (dt.date.today() - dt.date.fromisoformat(at.get(c, "2000-01-01"))).days >= REFETCH_DAYS),
                         key=lambda c: at.get(c, ""))
            todo = miss + old[:max(0, ROTATE - len(miss))]
        refreshed = set(todo)
        print(f"取得 {len(todo)} 銘柄", flush=True)
        for i, c in enumerate(todo, 1):
            for att in range(3):
                try:
                    cache[c] = [[m, round(v, 4)] for m, v in monthly(f"{c}.T")]
                    at[c] = today
                    break
                except urllib.error.HTTPError as e:
                    if e.code == 404:
                        cache[c] = []
                        break
                    time.sleep(3)
                except Exception:
                    time.sleep(3)
            time.sleep(0.25)
            if i % 200 == 0:
                fp.save_json(CACHE, cache, compact=True)
                print(f"{i}/{len(todo)}", flush=True)
        fp.save_json(CACHE, cache, compact=True)
        fp.save_json(META, {"at": at})

    # 月末の営業日(日本)。日経平均の日足から
    n225 = chart("%5EN225", "1d")
    last = {}
    for d, _ in n225:
        last[d[:7]] = d
    first_stock = min((r[0][0] for r in cache.values() if r), default="1999-05")
    months = sorted(m for m, d in last.items() if m >= first_stock and d < seam)
    dates = [last[m] for m in months]
    print(f"月末 {len(dates)} 本 {dates[0]}〜{dates[-1]}", flush=True)

    # ---- 指数 ----
    def on_months(series):          # {YYYY-MM: v} → 月末の並び
        return [fp.compact_price(series[m]) if series.get(m) else None for m in months]

    def etf_scaled(sym, bench_code):
        """ETFの月末値を、つなぎ目の日の本物の指数値にそろえる倍率で指数の水準に直す"""
        ld = fp.load_json(BASE / "docs" / "data_long" / "period.json", {})
        bc = ((ld.get("bench") or {}).get(bench_code) or {}).get("c") or []
        idx_v = next((v for v in bc if v), None)
        daily = dict(chart(sym, "1d"))
        etf_v = daily.get(seam) or next((v for d, v in sorted(daily.items()) if d >= seam), None)
        if not idx_v or not etf_v:
            return [None] * len(months)
        k = idx_v / etf_v
        ser = dict(fix_unadjusted([r for r in monthly(sym) if r[0] < seam[:7]], sym))
        print(f"  {bench_code} ← {sym}×{k:.4f}(つなぎ目 {seam}: 指数 {idx_v} / ETF {etf_v})", flush=True)
        return on_months({m: v * k for m, v in ser.items()})

    def topix_calibrated(etf):
        """1305 で代用した TOPIX を、JPX 公式の年末値(1949年〜)に合わせる。
        1305 は年0.3%前後ずつ本物の TOPIX から下にずれる(2012年末で -4.9%)ので、
        12月末は公式値そのもの、その間の月は前後の12月末の「公式値 ÷ 1305」の比を日数で按分して掛ける。
        1305 が無い2007年以前は12月末(公式値)だけ入れ、6月末などは空欄"""
        ye = topix_year_end()
        out = list(etf)
        anchors = []                       # (添字, 比)
        for i, m in enumerate(months):
            if m[5:] == "12" and int(m[:4]) in ye:
                if etf[i]:
                    anchors.append((i, ye[int(m[:4])] / etf[i]))
                out[i] = ye[int(m[:4])]
        anchors.append((len(months), 1.0))  # つなぎ目(2024-06-19)で etf_scaled は本物にそろえてある
        for i in range(len(months)):
            if months[i][5:] == "12" or etf[i] is None:
                continue
            lo = max((x for x in anchors if x[0] <= i), default=None)
            hi = min((x for x in anchors if x[0] > i), default=None)
            if lo is None or hi is None:
                out[i] = None
                continue
            w = (i - lo[0]) / (hi[0] - lo[0])
            out[i] = fp.compact_price(etf[i] * (lo[1] + (hi[1] - lo[1]) * w))
        print(f"  0010 を JPX 公式の年末値 {len(ye)} 年ぶんで補正(比 {min(r for _, r in anchors):.4f}〜{max(r for _, r in anchors):.4f})", flush=True)
        return out

    bench = {"0000": {"c": on_months(dict(monthly("%5EN225")))},
             "0010": {"c": topix_calibrated(etf_scaled("1305.T", "0010"))},
             "0012": {"c": etf_scaled("2516.T", "0012")}}
    for code, _, sym in fp.US_BENCH:
        ser = dict(chart(sym, "1d"))
        bench[code] = {"c": [fp.compact_price(x) if x else None for x in fp.ffill_on(dates, ser)]}

    # ---- 銘柄 ----
    # つなぎ目の月の最終営業日の日足終値(data_long。3ファイルのどれかにあればよい)
    global SEAM_MONTH
    SEAM_MONTH = seam[:7]
    seam_day = max(d for d in long_dates if d[:7] == SEAM_MONTH)
    daily_at = {}
    for nm in ("sector33", "groups", "period"):
        ld = fp.load_json(BASE / "docs" / "data_long" / f"{nm}.json", {}) or {}
        if seam_day in (ld.get("dates") or []):
            ix = ld["dates"].index(seam_day)
            for c, arr in (ld.get("stocks") or {}).items():
                if c not in daily_at and ix < len(arr) and arr[ix]:
                    daily_at[c] = arr[ix]
    print(f"つなぎ目の日足 {seam_day}: {len(daily_at)} 銘柄", flush=True)
    fixed = {}
    for c in codes:
        rows = cache.get(c) or []
        if rows:
            rows = anchor_scale(rows, c, daily_at)
            # 崩れの検出は月足の全期間でやってから、つなぎ目より前だけ使う。先に切ると、つなぎ目より後の
            # 併合(1357 の 2024-12 の 100→1)を見逃し、併合前の値(148円)がそのまま残って年初来が約20倍と出た(2026-12-18)
            fixed[c] = dict(r for r in fix_unadjusted(rows, c) if r[0] < SEAM_MONTH)
    OUT.mkdir(parents=True, exist_ok=True)
    for k, s in srcs.items():
        st = {}
        for c in (s or {}).get("stocks") or {}:
            ser = fixed.get(c)
            if not ser:
                continue
            arr = on_months(ser)
            if any(v is not None for v in arr):
                st[c] = arr
        fp.save_json(OUT / f"{NAME[k]}.json", {"dates": dates, "bench": bench, "stocks": st}, compact=True)
        print(f"  {NAME[k]}.json {len(st)} 銘柄 {(OUT / f'{NAME[k]}.json').stat().st_size / 1e6:.2f}MB", flush=True)
    build_ipo(codes, cache, fixed, refreshed, a.no_fetch)
    fp.save_json(OUT / "index.json", {"dates": dates, "seam": seam,
                                     "note": "月末の終値(日足の過去ぶんより前)。1/1・7/1起点用"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
