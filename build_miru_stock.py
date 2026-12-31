# -*- coding: utf-8 -*-
"""「株価指数」タブのデータを作る(本人の依頼 2026-12-21)。

  py build_miru_stock.py          … 取得して書き出す(値が前回と同じなら書かない=コミットを増やさない)
  py build_miru_stock.py --force  … 値が同じでも書く

出力 docs/data_miru/stock.json(＋日経平均の半導体/それ以外の内訳 n225_semi.json は n225_semi.py)。中身は指数ごとに
  今日の騰落率 = 最新の値 ÷ その前の営業日の終値(開いている間は場中の値。「場中も動く速報」は本人の選択)
  ◯前騰落率   = 最新の値 ÷ 「今の日付から暦日で◯前」以前で最後の営業日の終値
金利(米10年・日10年)だけは比率ではなく**利回りの差(%ポイント)**で持つ(2.0%→2.2%を「+10%」と書くと誤読するため)。

場中の値はページから直接は取れない(Yahoo・株探とも CORS で不可、corsproxy.io は2026-12時点でAPIキー必須)。
そのため PC のタスク miru-stock が場中に15分おきに回す(作業フォルダのgitと競合しないよう、専用の複製 C:/Users/yt/automation/kabulog-live で動く)。ページには取得した時刻を出す。
取得関数は fetch_streaks.py と共用。TOPIX・グロース250は株探(当日行が場中の値と時刻を持つ)。
日経VIは配布元が転載を禁じているので水準を書かず、騰落率だけ(fetch_streaks.HIDE_CLOSE と同じ扱い)。
"""
import datetime as dt
import json
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).parent
sys.path.insert(0, str(BASE))
import fetch_streaks as fs  # noqa: E402

OUT = BASE / "docs" / "data_miru" / "stock.json"
JST = dt.timezone(dt.timedelta(hours=9))

ITEMS = [  # key, 表示名, 区分, 取得元, 記号, 小数
    ("n225", "日経平均", "日本", "yahoo", "^N225", 2),
    ("topix", "TOPIX", "日本", "kabutan", "0010", 2),
    ("growth", "グロース250", "日本", "kabutan", "0012", 2),
    ("gspc", "S&P500", "米国", "yahoo", "^GSPC", 2),
    ("ixic", "NASDAQ総合", "米国", "yahoo", "^IXIC", 2),
    ("dji", "NYダウ", "米国", "yahoo", "^DJI", 2),
    ("sox", "SOX（半導体）", "米国", "yahoo", "^SOX", 2),
    ("rut", "ラッセル2000", "米国", "yahoo", "^RUT", 2),
    ("ks11", "KOSPI（韓国）", "アジア", "yahoo", "^KS11", 2),
    ("vix", "VIX（恐怖指数）", "変動率・金利", "yahoo", "^VIX", 2),
    ("nkvi", "日経VI", "変動率・金利", "nkvi", "", 2),
    ("tnx", "米10年債利回り", "変動率・金利", "yahoo", "^TNX", 3),
    ("jgb10", "日10年債利回り", "変動率・金利", "mof", "10年", 3),
    # ---- マイナー株式指数(本人の指示 2026-12-31「その他マイナー株式指数みたいな感じで…ハンセンとか上海も…台湾加権とかも」)
    # 取引来高値(終値)を更新したら5営業日、主要ページに NEW で出す(本人の選択)。銘柄の選定はClaude(本人は「主要国を広めに(約20)」)
    ("twii", "台湾加権", "アジア・オセアニア", "yahoo", "^TWII", 2),
    ("hsi", "ハンセン（香港）", "アジア・オセアニア", "yahoo", "^HSI", 2),
    ("ssec", "上海総合", "アジア・オセアニア", "yahoo", "000001.SS", 2),
    ("sensex", "SENSEX（インド）", "アジア・オセアニア", "yahoo", "^BSESN", 2),
    ("nifty", "Nifty50（インド）", "アジア・オセアニア", "yahoo", "^NSEI", 2),
    ("sti", "STI（シンガポール）", "アジア・オセアニア", "yahoo", "^STI", 2),
    ("jkse", "ジャカルタ総合（インドネシア）", "アジア・オセアニア", "yahoo", "^JKSE", 2),
    ("klse", "KLCI（マレーシア）", "アジア・オセアニア", "yahoo", "^KLSE", 2),
    ("axjo", "ASX200（豪州）", "アジア・オセアニア", "yahoo", "^AXJO", 2),
    ("nz50", "NZX50（NZ）", "アジア・オセアニア", "yahoo", "^NZ50", 2),
    ("dax", "DAX（ドイツ）", "欧州", "yahoo", "^GDAXI", 2),
    ("ftse", "FTSE100（英国）", "欧州", "yahoo", "^FTSE", 2),
    ("cac", "CAC40（フランス）", "欧州", "yahoo", "^FCHI", 2),
    ("stoxx", "STOXX600（欧州）", "欧州", "yahoo", "^STOXX", 2),
    ("smi", "SMI（スイス）", "欧州", "yahoo", "^SSMI", 2),
    ("ibex", "IBEX35（スペイン）", "欧州", "yahoo", "^IBEX", 2),
    ("mib", "FTSE MIB（イタリア）", "欧州", "yahoo", "FTSEMIB.MI", 2),
    ("tsx", "TSX総合（カナダ）", "米州・中東・アフリカ", "yahoo", "^GSPTSE", 2),
    ("bvsp", "ボベスパ（ブラジル）", "米州・中東・アフリカ", "yahoo", "^BVSP", 2),
    ("mxx", "IPC（メキシコ）", "米州・中東・アフリカ", "yahoo", "^MXX", 2),
    ("ta125", "TA125（イスラエル）", "米州・中東・アフリカ", "yahoo", "^TA125.TA", 2),
    ("bist", "BIST100（トルコ）", "米州・中東・アフリカ", "yahoo", "XU100.IS", 2),
    ("jse", "全株指数（南アフリカ）", "米州・中東・アフリカ", "yahoo", "^J203.JO", 2),
]
RATE = {"tnx", "jgb10"}          # 差(%ポイント)で見せる
PERIODS = [("2w", "2週間前", 14, 0), ("1m", "1か月前", 0, 1), ("3m", "3か月前", 0, 3),
           ("6m", "半年前", 0, 6), ("1y", "1年前", 0, 12)]


def yahoo(ticker):
    """[(日付, 終値)], 最新値の時刻(JST ISO), 場中か"""
    u = ("https://query1.finance.yahoo.com/v8/finance/chart/"
         f"{urllib.parse.quote(ticker)}?range=2y&interval=1d")
    r = json.loads(fs.http_get(u))["chart"]["result"][0]
    m = r["meta"]
    off = m.get("gmtoffset", 0)
    day = lambda t: dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date().isoformat()  # noqa: E731
    ser = {day(t): float(c) for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]) if c is not None}
    t, px = m.get("regularMarketTime"), m.get("regularMarketPrice")
    live, at = False, None
    if t and px:
        ser[day(t)] = float(px)          # 当日の足が欠けていても最新値を入れる
        at = dt.datetime.fromtimestamp(t, JST).isoformat(timespec="minutes")
        # 寄り付き前は最新値が前の営業日のもの(=今日の取引時間より前)なので場中にしない
        reg = (m.get("currentTradingPeriod") or {}).get("regular") or {}
        now = dt.datetime.now(dt.timezone.utc).timestamp()
        live = bool(reg.get("end") and reg["start"] <= t < reg["end"] - 60 and now < reg["end"] + 1200)
    return sorted(ser.items()), at, live


def kabutan(code):
    text = fs.http_get(fs.KABUTAN.format(code=code), "utf-8")
    at, live = None, False
    for ln in text.split("\n"):
        d = ln.split(",")[0]
        if "#" in d:                     # 当日行 "20261221#13:05"
            ymd, hm = d.split("#")[:2]
            at = f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:8]}T{hm}+09:00"
            live = hm < "15:30"
    return fs.from_kabutan(code), at, live


def fetch(kind, sym):
    if kind == "yahoo":
        return yahoo(sym)
    if kind == "kabutan":
        return kabutan(sym)
    return (fs.from_nkvi(sym) if kind == "nkvi" else fs.from_mof(sym)), None, False


def back(d, days, months):
    if days:
        return (d - dt.timedelta(days=days)).isoformat()
    y, m = divmod(d.year * 12 + d.month - 1 - months, 12)
    last = (dt.date(y + (m == 11), (m + 1) % 12 + 1, 1) - dt.timedelta(days=1)).day
    return dt.date(y, m + 1, min(d.day, last)).isoformat()


MINOR_FROM = "twii"   # ITEMS のこれ以降がマイナー株式指数
ATH_CACHE = BASE / "cache_miru" / "ath.json"   # 取引来高値(終値)。無ければ全期間の日足から作る(公開しない)
ATH = json.loads(ATH_CACHE.read_text(encoding="utf-8")) if ATH_CACHE.exists() else {}
ATH_DAYS = 5          # 更新から何営業日 NEW にするか(本人の選択)


def ath_info(key, sym, ser, live):
    """取引来高値(終値)と、その日が直近 ATH_DAYS 本以内か。場中の足は終値でないので数えない"""
    cache = ATH
    done = ser[:-1] if live else ser
    c = cache.get(key)
    if c is None:
        u = ("https://query1.finance.yahoo.com/v8/finance/chart/"
             f"{urllib.parse.quote(sym)}?period1=0&period2={int(dt.datetime.now().timestamp())}&interval=1d")
        r = json.loads(fs.http_get(u))["chart"]["result"][0]
        off = r["meta"].get("gmtoffset", 0)
        full = [(dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date().isoformat(), float(v))
                for t, v in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]) if v is not None]
        full = [x for x in full if x[0] < done[0][0]] if done else full
        d, v = max(full, key=lambda x: x[1]) if full else ("", 0.0)
        c = {"d": d, "v": v, "since": full[0][0] if full else done[0][0]}
    for d, v in done:
        if v > c["v"]:
            c = {**c, "d": d, "v": v}
    cache[key] = c                         # 書き出しは main の最後(スレッドで同時に書かない)
    recent = [d for d, _ in done[-ATH_DAYS:]]
    return {"d": c["d"], "v": round(c["v"], 2), "since": c["since"], "new": c["d"] in recent}


def build(it, today):
    key, name, group, kind, sym, dec = it
    ser, at, live = fetch(kind, sym)
    if len(ser) < 30:
        raise RuntimeError(f"日足が {len(ser)} 本しか無い")
    d1, v1 = ser[-1]
    d0, v0 = ser[-2]
    diff = (lambda a: round(v1 - a, 4)) if key in RATE else (lambda a: round((v1 / a - 1) * 100, 3))
    hide = key in fs.HIDE_CLOSE
    t3 = back(today, 0, 12)
    i0 = max(0, next(i for i, (d, _) in enumerate(ser) if d >= t3) - 1)   # 1年前の起点の足から
    sp = [v for _, v in ser[i0:]]
    lo, hi = min(sp), max(sp)
    pos = {d: i - i0 for i, (d, _) in enumerate(ser)}
    chg = {}
    for pk, _, days, months in PERIODS:
        t = back(today, days, months)
        b = next(((d, v) for d, v in reversed(ser) if d <= t), None)
        chg[pk] = None if b is None else {"c": diff(b[1]), "d": b[0], "v": None if hide else round(b[1], dec), "i": pos[b[0]]}
    return {"key": key, "name": name, "group": group, "rate": key in RATE, "dec": dec,
            "last": None if hide else round(v1, dec), "date": d1, "at": at, "live": live,
            "prev": d0, "today": diff(v0), "chg": chg,
            # 前日比の幅(値の下に小さく出す。本人の指定 2026-12-23)。金利は today がすでに差、日経VIは水準を出さない
            "diff": None if hide or key in RATE else round(v1 - v0, dec),
            # 1年ぶんの形だけ(0〜100に直した値)。水準は入れない。chg[..]["i"] が起点の位置
            "spark": [round((v - lo) / (hi - lo or 1) * 100) for v in sp],
            # 1年ぶんの実際の値(下の「直近1年の推移」の大きいグラフ用。本人の指示 2026-12-31)。日経VIは水準を出さない
            "hist": None if hide else [[d, round(v, dec)] for d, v in ser[i0:]],
            "minor": key in MINOR, "ath": ath_info(key, it[4], ser, live) if key in MINOR else None}


MINOR = {it[0] for it in ITEMS[[x[0] for x in ITEMS].index(MINOR_FROM):]}
SEMI_RES = {}


def semi_rows(today, prev, failed):
    """日経平均の前日比を半導体とそれ以外に分けた2行(n225_semi.py)。取れなければ前回の行"""
    try:
        import n225_semi
        res = n225_semi.compute(yahoo)
        SEMI_RES["res"] = res
        return n225_semi.items(res, today, back, PERIODS)
    except Exception as e:               # noqa: BLE001
        print("! n225semi:", type(e).__name__, e, file=sys.stderr)
        failed.append("n225semi")
        return [prev[k] for k in ("n225semi", "n225other") if k in prev]


def main():
    today = dt.datetime.now(JST).date()
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    prev = {x["key"]: x for x in old.get("items", [])}

    def one(it):
        try:
            return build(it, today), None
        except Exception as e:           # noqa: BLE001
            return None, f"{it[0]}: {type(e).__name__} {e}"
    with ThreadPoolExecutor(5) as ex:
        res = list(ex.map(one, ITEMS))
    items, failed = [], []
    for it, (x, err) in zip(ITEMS, res):
        if err:
            print("!", err, file=sys.stderr)
            failed.append(it[0])
            x = prev.get(it[0])          # 取れなかった指数は前回の値のまま(日付も前回のまま出る)
        if x:
            items.append(x)
        if it[0] == "n225":              # 日経平均のすぐ下に「半導体」「半導体以外」(本人の指定 2026-12-23)
            items.extend(semi_rows(today, prev, failed))
    ATH_CACHE.parent.mkdir(exist_ok=True)
    ATH_CACHE.write_text(json.dumps(ATH, ensure_ascii=False, indent=1), encoding="utf-8")
    if len([f for f in failed if f != "n225semi"]) > len(ITEMS) // 2:
        print("半分以上取れなかったので書かない", file=sys.stderr)
        return 1
    if items == old.get("items") and "--force" not in sys.argv:
        print("前回と同じなので書かない")
        return 0
    now = dt.datetime.now(JST)
    OUT.write_text(json.dumps({
        "updated": max(x["date"] for x in items), "generated": now.isoformat(timespec="minutes"),
        "periods": [{"k": k, "label": lb} for k, lb, _, _ in PERIODS],
        "failed": failed, "items": items}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if "res" in SEMI_RES:
        import n225_semi
        n225_semi.write(SEMI_RES["res"])
    for x in items:
        print(f"{x['name']:14} {x['date']} {x['at'] or '':22} live={x['live']!s:5} {x['last']} 今日{x['today']:+} "
              + " ".join(f"{k}:{(v or {}).get('c')}({(v or {}).get('d')})" for k, v in x["chg"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
