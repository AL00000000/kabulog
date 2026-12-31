# -*- coding: utf-8 -*-
"""適時開示PU（ピックアップ）の下ごしらえ。LLMは使わない。

Claude の定時タスク（毎朝05:00）が最初に呼ぶ。まだ読んでいない適時開示を集め、
時価総額500億円超の会社だけに絞り、読む必要のない定型の開示を外して、
銘柄の数字（時価総額・売買代金・PER・騰落率）と監視リストの所属を付けて書き出す。
どれを本人に伝えるか（1日最大4銘柄）は Claude が本文を読んで決める。

  py fetch_pu.py                 候補を作る → work_pu/candidates.json と要約を表示
  py fetch_pu.py --text <URL>    開示PDFの本文（先頭4ページ）を表示（Claudeが読む用）
  py fetch_pu.py --done          候補を「読んだ」にする（次回は出さない）

本人の基準（2026-12-07）：時価総額500億円以下は一律見ない。
"""
import argparse
import datetime as dt
import json
import re
import sys
import urllib.request
from pathlib import Path

import fetch_jigyou as fj

BASE = Path(__file__).resolve().parent
WORK = BASE / "work_pu"
STATE = WORK / "seen.json"
CAND = WORK / "candidates.json"
BACKLOG = WORK / "backlog.json"   # 5位以下で見送った候補（翌日以降に上位4に入れば伝える）
BACKLOG_DAYS = 5                  # 持ち越す日数（Claudeの仮置き）
WATCH = BASE / "docs" / "data_watch" / "watchlist.json"
TV = "https://scanner.tradingview.com/japan/scan"
MIN_CAP = 500e8
LOOKBACK_DAYS = 4

# 読まなくても中身が決まっている定型の開示（タイトルで外す）
SKIP = re.compile("|".join([
    r"自己株式の取得状況", r"自己株式の消却", r"取得状況に関するお知らせ",
    r"役員", r"人事", r"代表取締役の異動", r"執行役員", r"組織変更",
    r"定款", r"株主総会", r"招集", r"議決権", r"独立役員",
    r"コーポレート・?ガバナンス", r"内部統制", r"訂正", r"一部変更",
    r"ETF", r"投資証券", r"上場投資信託", r"受益証券", r"分配金",
    r"月次", r"月間", r"営業概況", r"販売状況", r"既存店", r"月度", r"売上速報", r"売上高速報",
    r"売上の状況", r"売上高前年同月", r"取得結果",
    r"ストック・?オプション", r"新株予約権の発行", r"譲渡制限付株式",
    r"株式報酬", r"従業員持株", r"信託型",
    r"開示事項の経過", r"日程", r"延期",
    r"説明会", r"資料", r"プレゼンテーション", r"Presentation", r"ＩＲ",
    r"英文", r"English", r"統合報告",
]))
# 決算短信は本文が長いので、要約ページ（1枚目）中心に読む
TANSHIN = re.compile(r"決算短信")


def http_json(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
        "Content-Type": "application/json", "User-Agent": "Mozilla/5.0 kabulog/pu"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def market_data():
    """東証の全銘柄のうち時価総額500億円超の数字。TradingView のスクリーナーから1回で取る。"""
    cols = ["name", "description", "close", "change", "market_cap_basic",
            "average_volume_10d_calc", "price_earnings_ttm",
            "Perf.1M", "Perf.3M", "Perf.Y", "price_52_week_high"]
    body = {"columns": cols,
            "filter": [{"left": "exchange", "operation": "equal", "right": "TSE"},
                       {"left": "market_cap_basic", "operation": "greater", "right": MIN_CAP}],
            "options": {"lang": "ja"}, "range": [0, 3000],
            "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"}}
    out = {}
    for row in http_json(TV, body).get("data", []):
        d = dict(zip(cols, row["d"]))
        code = str(d["name"])
        close, vol = d.get("close") or 0, d.get("average_volume_10d_calc") or 0
        hi = d.get("price_52_week_high")
        out[code] = {
            "mcap_oku": round((d["market_cap_basic"] or 0) / 1e8),
            "turnover10_oku": round(close * vol / 1e8, 1),   # 10日平均の売買代金(概算)
            "per": None if d.get("price_earnings_ttm") is None else round(d["price_earnings_ttm"], 1),
            "chg_1d": d.get("change") and round(d["change"], 1),
            "perf_1m": d.get("Perf.1M") and round(d["Perf.1M"], 1),
            "perf_3m": d.get("Perf.3M") and round(d["Perf.3M"], 1),
            "perf_1y": d.get("Perf.Y") and round(d["Perf.Y"], 1),
            "from_52w_high": None if not hi else round((close / hi - 1) * 100, 1),
        }
    return out


def watch_paths():
    """監視リストの銘柄 → 所属フォルダのパス。"""
    try:
        d = json.loads(WATCH.read_text(encoding="utf-8"))
    except Exception:
        return {}
    res = {}

    def walk(node, path):
        name = node.get("name") or node.get("title") or ""
        p = f"{path}/{name}" if path else name
        for c in node.get("codes", []):
            res.setdefault(str(c), []).append(p)
        for f in node.get("folders", []):
            walk(f, p)
    for lst in d.get("lists", []):
        walk(lst, "")
    return res


def doc_key(it):
    """取得元に左右されない既読キー。PDFのファイル名（例 140120261230505010）を使う。

    yanoshin API と TDnet本家HTMLでは it["id"] の形が違う（7桁と18桁）。
    取得元が日によって入れ替わると、同じ開示が未読に戻っていた（2027-01-01に12/30分を再読）。
    """
    m = re.search(r"(\d{12,})\.pdf", it.get("url") or "")
    return m.group(1) if m else str(it["id"])


def load_seen():
    try:
        return set(json.loads(STATE.read_text(encoding="utf-8")))
    except Exception:
        return set()


def build():
    WORK.mkdir(exist_ok=True)
    seen = load_seen()
    today = dt.date.today()
    items = []
    for i in range(LOOKBACK_DAYS, -1, -1):
        day = today - dt.timedelta(days=i)
        for it in fj.fetch_day(day.strftime("%Y%m%d"), log=lambda *_: None):
            it["date"] = day.isoformat()
            items.append(it)
    mkt = market_data()
    watch = watch_paths()
    new = [it for it in items if doc_key(it) not in seen and str(it["id"]) not in seen]
    cands, skipped_small, skipped_title = [], 0, 0
    for it in new:
        m = mkt.get(it["code"])
        if not m:
            skipped_small += 1
            continue
        if SKIP.search(it["title"]):
            skipped_title += 1
            continue
        cands.append({**it, **m, "watch": watch.get(it["code"], []),
                      "tanshin": bool(TANSHIN.search(it["title"]))})
    cands.sort(key=lambda c: (c["date"], c["time"]))
    out = {"built": dt.datetime.now().isoformat(timespec="seconds"),
           "window": f"{(today - dt.timedelta(days=LOOKBACK_DAYS)).isoformat()}〜{today.isoformat()}",
           "counts": {"new": len(new), "under_500oku_or_unlisted": skipped_small,
                      "routine_skipped": skipped_title, "candidates": len(cands)},
           "ids_all_new": sorted({doc_key(it) for it in new} | {str(it["id"]) for it in new}),
           "candidates": cands}
    CAND.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    c = out["counts"]
    print(f"未読の開示 {c['new']}件 → 500億円以下・非上場 {c['under_500oku_or_unlisted']}件 / "
          f"定型 {c['routine_skipped']}件を除外 → 候補 {c['candidates']}件（{CAND}）")
    # 会社ごとにまとめて1行ずつ（トークン節約）
    by = {}
    for x in cands:
        by.setdefault(x["code"], []).append(x)
    for code, xs in by.items():
        x = xs[0]
        w = " 監視:" + ",".join(x["watch"]) if x["watch"] else ""
        print(f"\n{code} {x['name']} 時価{x['mcap_oku']}億 売買代金10日{x['turnover10_oku']}億 "
              f"PER{x['per']} 1M{x['perf_1m']}% 3M{x['perf_3m']}% 1Y{x['perf_1y']}% 高値比{x['from_52w_high']}%{w}")
        for y in xs:
            print(f"   {y['date'][5:]} {y['time']} {y['title']}  {y['url']}")
    show_backlog(mkt)


def show_backlog(mkt):
    """前日までに5位以下で見送った候補（持ち越し）。古いものは捨て、今の数字に更新して出す。
    work_pu/backlog.json は Claude が毎回書き直す（公開しない）。形式：
    [{"code","name","first_date":"YYYY-MM-DD","score":5,"materials":["..."],"kind","facts","why",
      "disclosures":[...]}]"""
    try:
        bl = json.loads(BACKLOG.read_text(encoding="utf-8"))
    except Exception:
        bl = []
    cutoff = (dt.date.today() - dt.timedelta(days=BACKLOG_DAYS)).isoformat()
    keep = [b for b in bl if b.get("first_date", "") >= cutoff]
    if len(keep) != len(bl):
        BACKLOG.write_text(json.dumps(keep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n=== 持ち越し候補 {len(keep)}件（{BACKLOG_DAYS}日より古いもの {len(bl) - len(keep)}件は破棄）===")
    for b in sorted(keep, key=lambda b: -(b.get("score") or 0)):
        m = mkt.get(str(b.get("code")), {})
        print(f"{b.get('code')} {b.get('name')} 前回{b.get('score')}点（{b.get('first_date')}） "
              f"材料: {' / '.join(b.get('materials', []))}  | 今: 時価{m.get('mcap_oku')}億 "
              f"売買代金10日{m.get('turnover10_oku')}億 1D{m.get('chg_1d')}% 高値比{m.get('from_52w_high')}%")


def show_text(url):
    try:
        print(fj.pdf_text(url, pages=4)[:12000])
    except Exception as e:
        print(f"PDFを読めない: {type(e).__name__}: {e}")


def mark_done():
    d = json.loads(CAND.read_text(encoding="utf-8"))
    seen = load_seen() | set(d["ids_all_new"])
    STATE.write_text(json.dumps(sorted(seen, key=lambda x: (len(x), x))[-20000:]), encoding="utf-8")
    print(f"既読 {len(d['ids_all_new'])}件を記録（累計 {len(seen)}件）")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--text")
    ap.add_argument("--done", action="store_true")
    a = ap.parse_args()
    if a.text:
        show_text(a.text)
    elif a.done:
        mark_done()
    else:
        build()
