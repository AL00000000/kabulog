# -*- coding: utf-8 -*-
"""「見るべきその他指数」タブの実質金利(10年)。本人の指示 2026-12-17「実質金利を追いたい」(米10年TIPS・日10年 名目−期待インフレ)。

米国: 米財務省 Daily Treasury Par Real Yield Curve の 10 YR(TIPSの実質利回り)。
日本: 10年物価連動国債の最新回(いまは第31回・表面利率0.6%・2036/3/10償還)の複利利回り。
      日本証券業協会の公社債店頭売買参考統計値(日次CSV)の単価から、半年複利で自前に計算する(CSVに利回りが無い)。
      財務省のBEI資料と同じ定義(「物価連動国債の複利利回り」)。名目10年−BEI と同じもの。
      2026/11/19 で財務省 0.954% に対し 0.955% を確認。
      **CSVの日付は翌営業日**(参考統計値は翌営業日の売買の参考として発表される)。値はひとつ前のファイルの日付の分として並べる。
新しい回が出たら COUPON に表面利率を足す(財務省の入札結果ページ)。足さないと前の回のまま計算し、警告を出す。
"""
import csv, datetime as dt, io, json, re, time, urllib.request
from pathlib import Path

BASE = Path(__file__).parent
CACHE = BASE / "cache_period" / "jgbi_real.json"
UA = {"User-Agent": "Mozilla/5.0"}
JSDA = "https://market.jsda.or.jp/shijyo/saiken/baibai/baisanchi/"
COUPON = {30: 0.005, 31: 0.6}      # 回: 表面利率(%)。財務省の入札結果で確認(2026-12-17)


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def comp_yield(price, coupon, settle, mat):
    """単価(経過利子抜き)から半年複利の最終利回り(%)。利払いは償還日と半年前の同日"""
    s, m = dt.date.fromisoformat(settle), dt.date.fromisoformat(mat)
    pays, d = [], m
    while d > s:
        pays.append(d)
        d = dt.date(d.year - (1 if d.month <= 6 else 0), (d.month + 6 - 1) % 12 + 1, d.day)
    pays.reverse()
    frac = (pays[0] - s).days / (pays[0] - d).days
    dirty = price + coupon / 2 * (1 - frac)
    lo, hi = -5.0, 10.0
    for _ in range(80):
        r = (lo + hi) / 2
        pv = sum((coupon / 2 + (100 if i == len(pays) - 1 else 0)) / (1 + r / 200) ** (i + frac) for i in range(len(pays)))
        lo, hi = (r, hi) if pv > dirty else (lo, r)
    return round(r, 3)


def jsda_files(since):
    """発表されている S*.csv の [(ファイル日付, URL)] を古い順"""
    out = set()
    pages = ["index.html"] + [f"archive{y}.html" for y in range(int(since[:4]), dt.date.today().year + 1)]
    for p in pages:
        try:
            h = get(JSDA + p).decode("utf-8", "ignore")
        except Exception as e:  # noqa: BLE001
            print(f"  JSDA {p}: {e}", flush=True)
            continue
        for f in re.findall(r'href="\./(files/\d{4}/S(\d{6})\.csv)"', h):
            d = f"20{f[1][:2]}-{f[1][2:4]}-{f[1][4:]}"
            if d >= since:
                out.add((d, JSDA + f[0]))
        time.sleep(1)
    return sorted(out)


def jp_series(since):
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    files = jsda_files(since)
    for fd, url in files:
        if fd in cache:
            continue
        try:
            rows = list(csv.reader(io.StringIO(get(url).decode("cp932", "ignore"))))
        except Exception as e:  # noqa: BLE001
            print(f"  JSDA {fd}: {e}", flush=True)
            continue
        il = {}
        for p in rows:
            m = re.match(r"物価連動国債\s*(\d+)", p[3] if len(p) > 3 else "")
            if m and p[7] not in ("", "999.999"):
                il[int(m.group(1))] = (p[4], float(p[7]))
        cache[fd] = {str(k): v for k, v in il.items()}
        time.sleep(2)
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps(cache), encoding="utf-8")
    fds = [fd for fd, _ in files]
    d, c, warned = [], [], False
    for i in range(1, len(fds)):
        il = cache.get(fds[i]) or {}
        if not il:
            continue
        newest = max(int(k) for k in il)
        if newest not in COUPON and not warned:
            print(f"  ! 物価連動国債 第{newest}回 の表面利率が COUPON に無い。前の回で計算する", flush=True)
            warned = True
        n = max(k for k in (int(x) for x in il) if k in COUPON)
        mat, price = il[str(n)]
        day = fds[i - 1]                       # ファイルの日付は翌営業日。値はひとつ前の営業日の分
        d.append(day)
        c.append(comp_yield(price, COUPON[n], day, f"{mat[:4]}-{mat[4:6]}-{mat[6:]}"))
    return {"d": d, "c": c}


def us_series(since):
    pts = {}
    for y in range(int(since[:4]), dt.date.today().year + 1):
        url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
               f"{y}/all?type=daily_treasury_real_yield_curve&field_tdr_date_value={y}&page&_format=csv")
        for r in csv.DictReader(io.StringIO(get(url).decode("utf-8", "ignore"))):
            mm, dd, yy = r["Date"].split("/")
            day = f"{yy}-{mm}-{dd}"
            if day >= since and r.get("10 YR"):
                pts[day] = float(r["10 YR"])
        time.sleep(1)
    ks = sorted(pts)
    return {"d": ks, "c": [pts[k] for k in ks]}


def series(since):
    out = {}
    for key, fn, name in (("us_real", us_series, "米10年 実質金利（TIPS）"), ("jp_real", jp_series, "日10年 実質金利（物価連動国債）")):
        try:
            s = fn(since)
            if s["d"]:
                out[key] = {"name": name, "unit": "%", "group": "real", "sym": "US 10Y TIPS" if key == "us_real" else "JGBi 10Y", **s}
                print(f"  {key}: {len(s['d'])}日 最新 {s['d'][-1]} {s['c'][-1]}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"  {key}: 取得失敗 {e}", flush=True)
    return out


if __name__ == "__main__":
    s = series((dt.date.today() - dt.timedelta(days=372)).isoformat())
    for k, v in s.items():
        print(k, v["d"][:2], v["c"][:2], v["d"][-3:], v["c"][-3:])
