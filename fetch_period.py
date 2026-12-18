# -*- coding: utf-8 -*-
"""売買代金ランキングに登場した全銘柄の日足終値(分割調整済み)を集めて
「期間騰落率」タブ用の1ファイルにまとめる。

対象銘柄 = docs/data/*.json(保存済みの売買代金ランキング全日分)に一度でも
登場したコードの和集合。ランキングは上位500位までなので、日によって顔ぶれが
入れ替わる。和集合を使うことで「期間の途中まで上位だったが今は圏外」という
銘柄も拾える。

出力:
  docs/data_period/prices.json … {updated, dates[], stocks{code:{n,m,r,tv,c[]}}, bench{}}
  docs/data_period/index.json  … {"updated": "YYYY-MM-DD"}(NEWバッジ/最終更新日の判定用。
                                  prices.json は1MB近いのでタブ見出しの判定では読まない)

株価も指数も**配当を含まない価格ベース**でそろえてある。
銘柄はYahooの `close`(分割・併合だけ遡って調整、配当は調整しない)、
ベンチマークは指数そのもの(TOPIX / 日経平均 / グロース250)を株探から取る。
どちらも権利落ち日には配当ぶん下がるので、「対TOPIX」で配当が相殺される。
毎回6か月ぶんを取り直すのは、過去分の調整値が後から変わる(分割・併合)のを取り込むため。

使用例:
  py fetch_period.py               … 取得して書き出し(日次実行)
  py fetch_period.py --no-fetch    … キャッシュのまま prices.json を作り直す
  py fetch_period.py --bench-only --shares-limit 0
                                   … ベンチマーク指数だけ取り直して書き出す
"""
import argparse
import csv
import glob
import io
import json
import math
import statistics
import sys
import time
import re
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).parent
RANK = BASE / "docs" / "data"
OUT = BASE / "docs" / "data_period"
CACHE = BASE / "cache_period" / "bars.json"
GROUPS_CSV = BASE / "groups_623.csv"
SECTOR33_CSV = BASE / "sector33.csv"                  # JPXの一覧から自動生成(手で編集しない)
JPX_LIST_URL = "https://www.jpx.co.jp/markets/statistics-equities/misc/tvdivq0000001vg2-att/data_j.xlsx"
SECTOR33_MARKETS = ("プライム（内国株式）", "スタンダード（内国株式）", "グロース（内国株式）")
SHARES = BASE / "cache_period" / "shares.json"        # 発行済株式数(株探)
RAWCLOSE = BASE / "cache_period" / "raw_close.json"   # 未調整の最新終値

OUT0901 = BASE / "docs" / "data_0901"
TOPIX_SUMMARY = BASE / "docs" / "data_topix" / "summary.json"
WATCHLIST = BASE / "docs" / "data_watch" / "watchlist.json"   # 半導体関連リスト(AI関連グループの元)
BOTTOMUP = BASE / "docs" / "data_personal" / "bottom-up.json"   # 「注目銘柄」タブのリスト
START_0901 = "2026-08-31"  # 「9/1-」タブの起点。この日の終値を基準にするので9/1当日の値動きから乗る
PASSIVE_0901 = 0.12        # パッシブ保有 ÷ 浮動株時価総額(TOPIXのウエイトは浮動株基準なので全銘柄共通)

# 知名度で選んだ銘柄(2026-09-01時点、主観)。タブの任意フィルタに使うだけで母集団は絞らない
FAMOUS_0901 = set("""
9413 9405 4839 7860 4337 7844 3668 3632 3656 3932 6238
2211 2288 2908 2209 2804 2819 2933 2594 2266 250A 1375
7522 3561 3196 3053 3395 3193 7554 9979
9946 2698 9278 2674 3028 8281 8185 3333 2792 8244 8165
4951 4218 4574 7962 7955 6718 7952 7990
2305 6571 7823 4331 2378 4801 9470 4718 4668 4714 9795
2440 2193 2120 3660 6027 3665 3922 9474
9046 9052 9081 9726 9534 9535
6310 6445 7238 7222 6986 6222 7102
""".split())

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
URL = ("https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
       "?range=6mo&interval=1d")
JST = timezone(timedelta(hours=9))
SLEEP = 0.35
RETRY = 3

# 横断比較用のベンチマークは「指数そのもの」を株探から取る(以前は連動ETFで代理していた)。
# ETFをやめた理由は配当ではなく、代理指標としての質が悪かったこと。実測した不具合2つ:
#   * Yahooの1306は 2026-03-30〜03-31 の2日間だけ 1/10 の値(37.6/37.1)が入っていた
#   * 1306自身の分配金の権利落ち(7/9)で、Yahooが調整を1日ずらすため adjclose が7/9だけ約-1.9%沈む
# なお ETFは指数構成銘柄の権利落ち日には下がらない(保有株が下がるぶん未収配当金が立ちNAVが変わらない)。
# 実測: 2025-09-29(9月の権利落ち日)に TOPIX現物 -1.74% に対し 1306は -0.64% で、1日で1.11pt開いた。
# 銘柄側も `close`(配当調整なし)にそろえたので、この非対称は解消済み。
BENCH = [("0010", "TOPIX"), ("0000", "日経平均"), ("0012", "グロース250")]
INDEX_URL = "https://kabutan.jp/stock/read?c={code}&m=1&k=1"
# 米国の指数(本人の指示 2026-12-17「SP500 と SOX も足して」「ナスダックも」)。株探に無いのでYahooの指数そのもの。
# 日付は米国の取引日。日本の営業日 D には「米国の日付が D 以前で一番新しい終値」を入れる(17時の日本の引け時点で分かっている値)
US_BENCH = [("SPX", "S&P500", "%5EGSPC"), ("IXIC", "ナスダック総合", "%5EIXIC"), ("SOX", "SOX指数", "%5ESOX")]


def fetch_yahoo_index(sym, rng="2y"):
    """Yahooの指数の日足 [日付(取引所の現地日), 終値, 0] を古い順で"""
    import datetime as _dt
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range={rng}&interval=1d"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
        j = json.load(r)
    r0 = ((j.get("chart") or {}).get("result") or [None])[0] or {}
    off = (r0.get("meta") or {}).get("gmtoffset", 0)
    cl = ((r0.get("indicators") or {}).get("quote") or [{}])[0].get("close") or []
    reg = ((r0.get("meta") or {}).get("currentTradingPeriod") or {}).get("regular") or {}
    now = time.time()
    out = []
    for t, c in zip(r0.get("timestamp") or [], cl):
        if not c:
            continue
        if reg.get("start") and reg["start"] <= t and now < reg.get("end", 0):
            continue                     # 米国の場中(まだ引けていない当日の足)は入れない
        out.append([_dt.datetime.fromtimestamp(t + off, tz=_dt.timezone.utc).date().isoformat(), float(c), 0.0])
    return out


def ffill_on(dates, series):
    """series={米国の日付: 終値} を日本の営業日 dates に、その日以前で一番新しい値で並べる"""
    ks = sorted(series)
    out, j, last = [], 0, None
    for d in dates:
        while j < len(ks) and ks[j] <= d:
            last = series[ks[j]]
            j += 1
        out.append(last)
    return out

# 時価総額 = 未調整の最新終値 × 発行済株式数。
# 株式数は株探の銘柄ページから取る。めったに変わらないので取り直しは間引く。
KABUTAN_URL = "https://kabutan.jp/stock/?code={code}"
KABUTAN_SLEEP = 0.9
SHARES_RE = re.compile(r"発行済株式数</th>\s*<td>([\d,]+)")
SHARES_MAX_AGE = 30        # 何日たったら取り直すか
SHARES_DEFAULT_LIMIT = 150 # 1回の実行で取り直す上限(日次実行を長引かせないため)

# 未調整の最新終値。fetch_bars が埋める(時価総額の計算にだけ使う)
RAW_CLOSE = {}

# 直近6か月の高値つき日足 {code: [[日付, 高値, 終値, 出来高], ...]}。build_ath_gap.py(金色・銀色の判定)が使う
HIGH_BARS = {}
HIGHS = BASE / "cache_period" / "highs.json"


def compact_price(v):
    """JSONを軽くするため、終値は小数1桁に丸め、整数なら整数で書く。
    全銘柄×半年ぶんを1ファイルで配るので、1数値あたり数文字の差がMB単位で効く。"""
    r = round(v, 1)
    return int(r) if r == int(r) else r


def load_json(path, default=None):
    if not Path(path).exists():
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path, obj, compact=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        if compact:
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
        else:
            json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def refresh_sector33():
    """JPXの上場銘柄一覧(月次更新)から sector33.csv を作り直す。

    対象は東証3市場の内国株式。PRO Market・外国株式・ETF/REITは入れない。
    取得に失敗したときや中身がおかしいときは、前回のCSVをそのまま使う。"""
    try:
        from openpyxl import load_workbook
        req = urllib.request.Request(JPX_LIST_URL, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            wb = load_workbook(io.BytesIO(r.read()), read_only=True)
        rows = wb.worksheets[0].iter_rows(values_only=True)
        ix = {k: i for i, k in enumerate(next(rows))}
        out = []
        for r in rows:
            if r[ix["市場・商品区分"]] not in SECTOR33_MARKETS:
                continue
            out.append((int(r[ix["33業種コード"]]), str(r[ix["33業種区分"]]).strip(),
                        str(r[ix["コード"]]).strip(), str(r[ix["銘柄名"]]).strip()))
        if len(out) < 3000 or len({x[1] for x in out}) != 33:
            raise ValueError(f"想定外の内容: {len(out)}銘柄 / {len({x[1] for x in out})}業種")
    except Exception as e:                       # noqa: BLE001
        print(f"  ! 33業種の一覧を更新できず前回分を使用: {e}", flush=True)
        return
    out.sort()
    with SECTOR33_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["33業種コード", "33業種", "コード", "銘柄名"])
        w.writerows(out)


def load_sector33():
    """sector33.csv を {33業種名: [(コード, 銘柄名), ...]} で返す(JPXの業種コード順)。"""
    if not SECTOR33_CSV.exists():
        return {}
    sectors = {}
    with SECTOR33_CSV.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            sectors.setdefault(row["33業種"], []).append((row["コード"], row["銘柄名"]))
    return sectors


def load_groups():
    """groups_623.csv を {グループ名: [(コード, 銘柄名), ...]} で返す(CSVの並び順を保つ)。"""
    if not GROUPS_CSV.exists():
        return {}
    groups = {}
    with GROUPS_CSV.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            g = (row.get("グループ") or "").strip()
            code = (row.get("コード") or "").strip()
            if g and code:
                groups.setdefault(g, []).append((code, (row.get("銘柄名") or "").strip()))
    groups.update(bottomup_group())
    groups.update(watchlist_ai_group())
    return groups


def watchlist_ai_group():
    """半導体関連リストの「AI半導体」フォルダ(配下フォルダも全部)を「AI関連」グループにする。

    フォルダに銘柄を足せば翌日の定時実行で自動的にグループにも入る。
    「AI日経」(日経225のうちウエートの大きいAI関連)は groups_623.csv に固定で持つ。"""
    d = load_json(WATCHLIST, {}) or {}
    root = next((x for x in d.get("lists", []) if x.get("id") == "ai_semi"), None)
    if not root:
        return {}
    names = load_json(WATCHLIST.parent / "names.json", {}) or {}

    def walk(node):
        out = list(node.get("codes") or [])
        for f in node.get("folders") or []:
            out += walk(f)
        return out

    seen, out = set(), []
    for code in walk(root):
        code = str(code).strip().upper()
        if re.fullmatch(r"\d[0-9A-Z]{3}", code) and code not in seen:
            seen.add(code)
            nm = names.get(code)
            out.append((code, nm if isinstance(nm, str) else ""))
    return {"AI関連": out} if out else {}


def bottomup_group():
    """「注目銘柄」タブ(手動更新のメモ)の銘柄を1グループにする。
    あわせてテーマが LLMO関連/AIO関連 の銘柄を「AIO関連」グループにする。

    メモを足せば翌日の定時実行で自動的にグループにも入る(CSVへの転記は要らない)。
    米国株などYahooの「.T」で引けないコードは除く。
    """
    items = (load_json(BOTTOMUP, {}) or {}).get("items") or []
    seen, out, aio = set(), [], []
    for x in items:
        code = str(x.get("code") or "").strip().upper()
        if not re.fullmatch(r"\d[0-9A-Z]{3}", code):
            continue
        if code not in seen:
            seen.add(code)
            out.append((code, x.get("name") or ""))
        theme = (x.get("theme") or "").upper()
        if ("LLMO" in theme or "AIO" in theme) and code not in {c for c, _ in aio}:
            aio.append((code, x.get("name") or ""))
    groups = {}
    if out:
        groups["注目銘柄"] = out
    if aio:
        groups["AIO関連"] = aio
    return groups


def topix_groups():
    """TOPIX入替タブの推計から「除外」「採用」の2グループを作る。

    risk が "low"(=確定的)のものだけを使う。mid/high(当落線上)は
    **株価を持っている銘柄が3割前後しかなく**(TOPIX Small 2 の小型株が多く、
    売買代金ランキングに載らないため日足キャッシュに無い)、
    グループの平均が母集団を代表しなくなるので入れない。
    """
    summary = load_json(TOPIX_SUMMARY, {})
    out = {}
    for key, label in (("excluded", "TOPIX除外(確定的)"), ("added", "TOPIX採用(確定的)")):
        rows = [x for x in summary.get(key, []) if x.get("risk") == "low"]
        if rows:
            out[label] = [(x["code"], x.get("name") or "") for x in rows]
    return out


def fetch_index(code, volume=False):
    """株探の指数日足(約300営業日ぶん返る)。銘柄の日足と同じ [日付, 終値, 出来高] 形式で
    古い順に返す(出来高は使わないので0)。

    個別銘柄のコードでも同じ形で返るので、Yahooに無い銘柄(名証単独上場の岡谷鋼機など)の
    代わりにも使う。そのときは volume=True で出来高(6列目・株数)も拾う。"""
    req = urllib.request.Request(INDEX_URL.format(code=code), headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        text = r.read().decode("utf-8", "replace")
    lines = text.strip().splitlines()
    head = lines[0].split(",")
    div = 100 if (len(head) > 1 and head[1] == "0") else 10
    out = []
    for line in lines[1:]:
        p = line.split(",")
        if len(p) < 5 or not p[4]:
            continue
        ymd = p[0].split("#")[0]            # 当日行は "20260902#15:22" 形式
        if len(ymd) != 8 or not ymd.isdigit():
            continue
        try:
            vol = float(p[5]) if volume and len(p) > 5 and p[5] else 0
            out.append([f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}", float(p[4]) / div, vol])
        except ValueError:
            continue
    out.sort()
    return out


def close_at_or_before(series, day):
    """day以前で最も新しい終値。指数だけ銘柄より1日先に進むのを防ぐために使う
    (Yahooが直近1日を落とすことがある → feedback_data_source_may_drop_latest_day)。"""
    ds = [d for d in series if d <= day]
    return series[max(ds)] if ds else None


def close_at_or_after(series, day):
    ds = [d for d in series if d >= day]
    return series[min(ds)] if ds else None


def bench_returns(cache, start, end):
    """ベンチマーク指数の start〜end の騰落率(%)。終端は銘柄側の最終営業日にそろえる。"""
    out = []
    for code, label in BENCH:
        s = {d: c for d, c, _ in (cache.get(code) or []) if c}
        c0, c1 = close_at_or_after(s, start), close_at_or_before(s, end)
        if c0 and c1:
            out.append({"name": label, "ret": (c1 / c0 - 1) * 100})
    return out


def period_return(bars, start):
    """start以降の最初の終値から最新終値までの騰落率(%)と、使った日付を返す。"""
    pts = [(d, c) for d, c, _ in bars if d >= start and c]
    if len(pts) < 2:
        return None
    (d0, c0), (d1, c1) = pts[0], pts[-1]
    if not c0:
        return None
    return (c1 / c0 - 1) * 100, d0, d1


def write_0901(cache):
    """「9/1-」タブ用。2026年10月のTOPIX入替で確定除外(margin<0.80)となる銘柄の、
    8/31終値を起点とした騰落率。母集団は data_topix/summary.json が正。

    売日数(パッシブ売却総額 ÷ 60日平均売買代金)も併記する。除外は8段階に分かれるので
    1回あたりはこの1/8。指標の定義は notes の 投資/需給指標の考え方 を参照。
    """
    summary = load_json(TOPIX_SUMMARY, {})
    members = [x for x in summary.get("excluded", []) if x.get("risk") == "low"]
    if not members:
        print("skip 9/1- tab: TOPIX除外リストが読めない", flush=True)
        return

    tpx = {d: c for d, c, _ in (cache.get("0010") or []) if c}

    out, end, starts = [], "", []
    for x in members:
        code = x["code"]
        bars = cache.get(code) or []
        r = period_return(bars, START_0901)
        if r is None:
            continue
        ret, d0, d1 = r
        end = max(end, d1)

        # 売日数: 浮動株時価総額は8月平均ベースなので、現値との比で今の水準に直す
        recent = [(c, v) for d, c, v in bars][-60:]
        adv = sum(c * v for c, v in recent) / len(recent) if recent else 0
        aug = [c for d, c, _ in bars if d[:7] == "2026-08"]
        days = None
        if adv > 0 and aug and x.get("float_mktcap"):
            now = bars[-1][1]
            fmc = x["float_mktcap"] * now / (sum(aug) / len(aug))
            days = round(fmc * PASSIVE_0901 / adv, 1)

        out.append([code, x["name"], x.get("sector", ""), round(ret, 2),
                    x.get("margin"), days, round(adv / 1e6, 1), None,
                    1 if code in FAMOUS_0901 else 0])
        starts.append(d0)

    # 対TOPIXは end が確定してから入れる(指数だけ1日先に進まないようにするため)
    tpx_end = close_at_or_before(tpx, end)
    for row, d0 in zip(out, starts):
        c0 = close_at_or_after(tpx, d0)
        if tpx_end and c0:
            row[7] = round(row[3] - (tpx_end / c0 - 1) * 100, 2)

    out.sort(key=lambda r: r[3])          # 昇順(下落が大きい順)
    bench = [{"name": b["name"], "ret": round(b["ret"], 2)}
             for b in bench_returns(cache, START_0901, end)]

    base_day = START_0901
    save_json(OUT0901 / "data.json",
              {"start": START_0901, "base": base_day, "end": end, "updated": end,
               "count": len(out), "famous": sum(r[8] for r in out),
               "benchmarks": bench, "stocks": out}, compact=True)
    save_json(OUT0901 / "index.json", {"updated": end, "count": len(out)})
    size = (OUT0901 / "data.json").stat().st_size / 1024
    print(f"wrote 9/1- tab: {len(out)} rows ({START_0901}〜{end}) {size:.0f}KB", flush=True)


def universe():
    """ランキング保存分の和集合。あわせて最新日の売買代金順位も返す。"""
    meta, rank = {}, {}
    files = sorted(glob.glob(str(RANK / "*.json")))
    for p in files:
        if Path(p).name == "index.json":
            continue
        d = load_json(p, {})
        for r in d.get("stocks", []):
            meta[r["code"]] = {"name": r["name"], "market": r.get("market", "")}
    latest = [p for p in files if Path(p).name != "index.json"]
    if latest:
        for r in load_json(latest[-1], {}).get("stocks", []):
            rank[r["code"]] = r.get("rank")
    return meta, rank


def fetch_bars(sym):
    """[[YYYY-MM-DD, 終値(分割調整のみ), 出来高], ...] を返す。

    Yahooの `close` は**分割・併合だけを遡って調整した終値**で、配当は調整しない
    (`adjclose` のほうは配当も調整する)。ベンチマークが配当を含まない価格指数なので、
    銘柄側も価格ベースにそろえるためにこちらを使う。実測で確認済み:
    5801(2026-07-01に1:10分割)の close は 6/30=4730 → 7/1=4351 と連続していて分割で壊れず、
    配当については 8306 の 2026-03-30(権利落ち日)を境に adj/close が 0.9812 → 1.0000 に戻る。"""
    req = urllib.request.Request(URL.format(sym=sym), headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        j = json.load(r)
    res = j["chart"]["result"][0]
    ts = res["timestamp"]
    q = res["indicators"]["quote"][0]
    bars, hb = [], []
    for i, t in enumerate(ts):
        c = q["close"][i]
        if c is None:
            continue
        hb.append([datetime.fromtimestamp(t, JST).strftime("%Y-%m-%d"),
                   round(q["high"][i] or c, 2), round(c, 2), q["volume"][i] or 0])
        bars.append([datetime.fromtimestamp(t, JST).strftime("%Y-%m-%d"),
                     round(c, 2), q["volume"][i] or 0])
    if bars:
        # 時価総額は「最新の終値 × 発行済株式数」。最新日は分割調整も効かないので終値そのもの
        RAW_CLOSE[sym.split(".")[0]] = [bars[-1][0], bars[-1][1]]
        HIGH_BARS[sym.split(".")[0]] = hb
    return bars


JUMP = 3.0          # 前日比がこれ以上(または1/これ以下)なら値幅制限上ありえない
FACTORS = (2, 3, 4, 5, 10, 20, 25, 50, 100, 200, 500, 1000, 10000)  # 10000: 1357 の併合直後2日だけ100倍の値(2024-12-16・17)
SPIKE_DAYS = 5      # これ以内に元の水準へ戻ったら「数日だけ壊れた値」とみなす


def _factor(r):
    """r に一番近い分割・併合比率(r<1なら逆数側)を返す。"""
    inv = r < 1
    x = 1 / r if inv else r
    f = min(FACTORS, key=lambda k: abs(math.log(x / k)))
    return 1 / f if inv else f


def fix_jumps(bars):
    """Yahooの日足に残る**未調整の分割・併合**と**数日だけ桁がずれた値**を直す。

    2026-10-19に1366(iFreeETF日経225ダブルインバース)が100株→1株に併合したが、
    Yahooは併合前の終値を遡って調整せず(10/16=68 → 10/19=7000)、さらに10/20・10/21だけ
    717000・701700 と実際(株探で7170・7017)の100倍が入っていた。そのまま使うと期間騰落率が
    +11528% になった。東証の値幅制限では1日で3倍・1/3にはならないので、それを超える
    前日比は値動きではなくデータの不具合とみなす:
      - SPIKE_DAYS 以内に元の水準へ戻る → その数日だけ比率で割り戻す
      - 戻らない → 分割・併合。それより前の全日を比率で調整する(出来高は逆に割る)
    比率は計算値そのままでなく近い整数比(FACTORS)に丸める(1366なら103倍→100倍)。
    2026-10-30時点で同じ不具合が他に10銘柄あった(ETFの分割を中心に 1321/1328/1365/
    1367/1545/2558/2559/2869、6574の併合、上場廃止前後の 1909/2180)。
    Yahooが後から正しく調整すれば段差が無くなり、何もしない。"""
    bars = [list(b) for b in bars]
    i = 1
    while i < len(bars):
        prev, cur = bars[i - 1][-2], bars[i][-2]
        if not prev or not cur or 1 / JUMP < cur / prev < JUMP:
            i += 1
            continue
        f = _factor(cur / prev)
        if abs(math.log(cur / prev / f)) > 0.15:
            # どの整数比にも当たらない段差は値そのものが壊れている。上場廃止の前後で
            # 1909・2180が数か月ぶん136億などの値(出来高0)になっていた。水準が戻るまで捨てる
            back = next((j for j in range(i + 1, len(bars)) if bars[j][-2]
                         and 1 / JUMP < bars[j][-2] / prev < JUMP), len(bars))
            del bars[i:back]
            continue
        back = next((j for j in range(i + 1, min(i + 1 + SPIKE_DAYS, len(bars)))
                     if bars[j][-2] and 1 / JUMP < bars[j][-2] / prev < JUMP), None)
        if back is not None:
            for b in bars[i:back]:
                b[1:-1] = [x / f if x else x for x in b[1:-1]]
                b[-1] = b[-1] * f
            i = back
        else:
            for b in bars[:i]:
                b[1:-1] = [x * f if x else x for x in b[1:-1]]
                b[-1] = b[-1] / f
            i += 1
    for b in bars:
        b[1:-1] = [round(x, 2) if x else x for x in b[1:-1]]
        b[-1] = round(b[-1])
    return bars


KEEP_BARS = 140   # キャッシュに残す日足の本数(6か月=約123本+余裕)


def merge_bars(old, new):
    """取得できた日足で上書きしつつ、今回返ってこなかった日は消さない。

    データ提供側が直近の1日を一時的に落とすことがある(2026-08-29にYahooで発生し、
    8/28の日足が全銘柄から消えた)。単純に置き換えると、その日を永久に失って
    公開済みの数字まで巻き戻ってしまうため、日付をキーにマージする。
    分割・併合で過去の調整値が変わったときは新しい値が勝つ。"""
    if not old:
        return new[-KEEP_BARS:]
    m = {d: [d, c, v] for d, c, v in old}
    for d, c, v in new:
        m[d] = [d, c, v]
    return [m[d] for d in sorted(m)][-KEEP_BARS:]


def fetch_shares(code):
    """株探の銘柄ページから発行済株式数を取る。取れなければ None。"""
    req = urllib.request.Request(KABUTAN_URL.format(code=code),
                                 headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        html = r.read().decode("utf-8", "replace")
    m = SHARES_RE.search(html)
    return int(m.group(1).replace(",", "")) if m else None


def update_shares(codes, limit):
    """発行済株式数のキャッシュを更新する。未取得の銘柄を優先し、
    古いものは limit 件までしか取り直さない(日次実行を長引かせないため)。"""
    shares = load_json(SHARES, {}) or {}
    today = datetime.now(JST).date()
    stale = []
    for code in codes:
        rec = shares.get(code)
        if not rec:
            stale.append((0, code))            # 未取得は最優先
        else:
            age = (today - to_date(rec["d"])).days
            if age >= SHARES_MAX_AGE:
                stale.append((1, code))
    stale.sort()
    todo = [c for _, c in stale][:limit]
    if not todo:
        return shares
    print(f"shares: {len(todo)} 銘柄を取得(未取得 "
          f"{sum(1 for k, _ in stale if k == 0)} / 期限切れ "
          f"{sum(1 for k, _ in stale if k == 1)})", flush=True)
    for i, code in enumerate(todo, 1):
        n = None
        for attempt in range(RETRY):
            try:
                n = fetch_shares(code)
                break
            except Exception as e:
                if attempt == RETRY - 1:
                    print(f"  FAIL shares {code}: {e}", flush=True)
                else:
                    time.sleep(2)
        # 取れなかった銘柄も日付だけ記録して、毎回叩き直さないようにする
        shares[code] = {"n": n, "d": today.isoformat()}
        time.sleep(KABUTAN_SLEEP)
        if i % 100 == 0:
            save_json(SHARES, shares, compact=True)
            print(f"  shares {i}/{len(todo)}", flush=True)
    save_json(SHARES, shares, compact=True)
    return shares


def to_date(ymd):
    y, m, d = (int(x) for x in ymd.split("-"))
    return date(y, m, d)


def market_caps(shares, raw):
    """時価総額(億円)。株式数・終値のどちらかが無ければ入れない。"""
    out = {}
    for code, rec in shares.items():
        n, r = rec.get("n"), raw.get(code)
        if n and r and r[1]:
            out[code] = round(r[1] * n / 1e8, 1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-fetch", action="store_true",
                    help="取得せずキャッシュから prices.json を作り直す")
    ap.add_argument("--bench-only", action="store_true",
                    help="ベンチマーク指数だけ取り直す(銘柄の日足はキャッシュのまま)")
    ap.add_argument("--shares-limit", type=int, default=SHARES_DEFAULT_LIMIT,
                    help="発行済株式数を取り直す上限件数(0で取得しない)")
    ap.add_argument("--only-missing", action="store_true",
                    help="日足キャッシュに無い銘柄だけ取得する(対象を広げた直後の穴埋め用)")
    args = ap.parse_args()

    if not (args.no_fetch or args.bench_only):
        refresh_sector33()
    meta, rank = universe()
    codes = sorted(meta)
    groups = load_groups()
    gcodes = sorted({c for members in groups.values() for c, _ in members})
    # 「9/1-」タブの母集団(TOPIX確定除外)も取得対象に含める
    xcodes = sorted({x["code"] for x in (load_json(TOPIX_SUMMARY, {}).get("excluded") or [])
                     if x.get("risk") == "low"})
    # 「東証33業種」の母集団。業種平均が大型株に偏らないよう東証3市場の全銘柄を取る
    scodes33 = sorted({c for members in load_sector33().values() for c, _ in members})
    print(f"universe: {len(codes)} codes / groups: {len(gcodes)} / TOPIX除外: {len(xcodes)} "
          f"/ 33業種: {len(scodes33)} "
          f"(union {len(set(codes) | set(gcodes) | set(xcodes) | set(scodes33))})", flush=True)

    cache = load_json(CACHE, {}) or {}
    if not (args.no_fetch or args.bench_only):
        targets = sorted(set(codes) | set(gcodes) | set(xcodes) | set(scodes33))
        if args.only_missing:
            targets = [c for c in targets if not cache.get(c)]
        for i, code in enumerate(targets, 1):
            for attempt in range(RETRY):
                try:
                    try:
                        bars = fetch_bars(f"{code}.T")
                    except urllib.error.HTTPError as e:
                        # Yahooに銘柄が無い(名証単独上場など)。株探の日足で代用する
                        if e.code != 404:
                            raise
                        bars = fetch_index(code, volume=True)
                        if bars:
                            RAW_CLOSE[code] = [bars[-1][0], bars[-1][1]]   # 時価総額の計算に使う
                    cache[code] = merge_bars(cache.get(code), bars)
                    break
                except Exception as e:
                    if attempt == RETRY - 1:
                        print(f"FAIL {code}: {e}", flush=True)
                    else:
                        time.sleep(2)
            time.sleep(SLEEP)
            if i % 100 == 0:
                save_json(CACHE, cache, compact=True)
                print(f"{i}/{len(targets)}", flush=True)
        save_json(CACHE, cache, compact=True)
        save_json(HIGHS, {**(load_json(HIGHS, {}) or {}), **HIGH_BARS}, compact=True)

    # 未調整の併合や桁ずれを直す。--no-fetch でもキャッシュの既存分に効くよう取得とは別に回す
    fixed = []
    for code in set(codes) | set(gcodes) | set(xcodes) | set(scodes33):
        if cache.get(code):
            nb = fix_jumps(cache[code])
            if nb != cache[code]:
                fixed.append(code)
                cache[code] = nb
    if fixed:
        print(f"併合・桁ずれを補正: {','.join(sorted(fixed))}", flush=True)
        save_json(CACHE, cache, compact=True)

    # ベンチマークは指数そのもの。取得元が株探で銘柄(Yahoo)と別なので取得も分ける
    if args.bench_only or not args.no_fetch:
        for code, label in BENCH:
            for attempt in range(RETRY):
                try:
                    cache[code] = merge_bars(cache.get(code), fetch_index(code))
                    print(f"bench {label}({code}): {len(cache[code])}本 "
                          f"最新 {cache[code][-1][0]} {cache[code][-1][1]}", flush=True)
                    break
                except Exception as e:
                    if attempt == RETRY - 1:
                        print(f"FAIL bench {code}: {e}", flush=True)
                    else:
                        time.sleep(2)
            time.sleep(SLEEP)
        for code, label, sym in US_BENCH:
            for attempt in range(RETRY):
                try:
                    m = {x[0]: x for x in (cache.get(code) or [])}   # 140本で切らない(期間騰落率の最初の日まで要る)
                    new = fetch_yahoo_index(sym)
                    m = {d: x for d, x in m.items() if d < new[0][0] or d in {y[0] for y in new}} if new else m
                    m.update({x[0]: x for x in new})
                    cache[code] = [m[d] for d in sorted(m)]
                    print(f"bench {label}({code}): {len(cache[code])}本 最新 {cache[code][-1][0]} {cache[code][-1][1]}", flush=True)
                    break
                except Exception as e:
                    if attempt == RETRY - 1:
                        print(f"FAIL bench {code}: {e}", flush=True)
                    else:
                        time.sleep(2)
        save_json(CACHE, cache, compact=True)

    # 時価総額はグループ別で使うので、対象はグループ銘柄と「TOPIX除外(確定的)」と33業種
    scodes = sorted(set(gcodes) | set(xcodes) | set(scodes33))
    shares = update_shares(scodes, args.shares_limit) if args.shares_limit else         (load_json(SHARES, {}) or {})
    raw = load_json(RAWCLOSE, {}) or {}
    raw.update(RAW_CLOSE)
    if RAW_CLOSE:
        save_json(RAWCLOSE, raw, compact=True)
    caps = market_caps(shares, raw)
    print(f"時価総額: {len(caps)}/{len(scodes)} 銘柄", flush=True)

    # 全銘柄の営業日を統合(念のため和集合)
    dates = sorted({b[0] for code in codes for b in cache.get(code, [])})
    if not dates:
        print("no data", file=sys.stderr)
        return 1
    idx = {d: i for i, d in enumerate(dates)}

    stocks = {}
    for code in codes:
        bars = cache.get(code) or []
        if not bars:
            continue
        closes = [None] * len(dates)
        turn = []          # 直近20営業日の売買代金(百万円)
        for d, c, v in bars:
            if d in idx:
                closes[idx[d]] = compact_price(c)
                turn.append(c * v / 1e6)
        row = {"n": meta[code]["name"], "m": meta[code]["market"], "c": closes}
        if rank.get(code):
            row["r"] = rank[code]
        if turn:
            row["tv"] = round(sum(turn[-20:]) / len(turn[-20:]), 1)
        stocks[code] = row

    bench = {}
    for code, label in BENCH:
        bars = cache.get(code) or []
        if not bars:
            continue
        closes = [None] * len(dates)
        for d, c, _ in bars:
            if d in idx:
                closes[idx[d]] = compact_price(c)
        bench[code] = {"n": label, "c": closes}
    for code, label, _ in US_BENCH:
        ser = {d: c for d, c, _ in (cache.get(code) or []) if c}
        if ser:
            bench[code] = {"n": label, "us": 1,
                           "c": [compact_price(x) if x is not None and d >= min(ser) else None
                                 for d, x in zip(dates, ffill_on(dates, ser))]}

    updated = dates[-1]
    save_json(OUT / "prices.json",
              {"updated": updated, "dates": dates, "stocks": stocks, "bench": bench},
              compact=True)
    save_json(OUT / "index.json", {"updated": updated, "count": len(stocks)})
    size = (OUT / "prices.json").stat().st_size / 1e6
    print(f"wrote {len(stocks)} stocks / {len(dates)} days "
          f"({dates[0]}〜{dates[-1]}) {size:.2f}MB", flush=True)

    write_0901(cache)
    return 0


if __name__ == "__main__":
    sys.exit(main())
