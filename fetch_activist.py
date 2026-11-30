# -*- coding: utf-8 -*-
"""主要アクティビストの大量保有報告(EDINET)を毎営業日に集め、株ログ「アクティビスト動向」タブへ出す。

  py fetch_activist.py                     今日(日本時間)と直前2営業日を取り直す
  py fetch_activist.py --date 2026-11-26   日付指定(その日と直前2営業日)
  py fetch_activist.py --backfill 10       直近10営業日をまとめて取り直す
  py fetch_activist.py --debug             最初の1件の CSV 項目を表示して終わる(項目名の確認用)

- 対象ファンドは activist_funds.json(提出者名の部分一致)。足すときはそこに1行追加
- 日付ごとに丸ごと入れ替える(同じ日を取り直しても重複しない)。遅れて出た報告は翌営業日以降の実行で拾う
- 放送画面から書き起こした見本行(src=tv)が残っている日は、自動で取り直して EDINET の値に置き換える
- 必要: EDINET API v2 のキー。C:\\Users\\yt\\automation\\edinet_api_key.txt に1行で置く(環境変数 EDINET_API_KEY でも可)
- 定時実行: Windowsタスク \\StockAutomation\\activist(平日18:10、install_activist_task.ps1 で登録)。休場日は何もせず終わる
- 推定単価=「最近60日間の取得又は処分の状況」の加重平均。推定金額=保有割合の増減×発行済株式数×推定単価
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT = BASE / "docs" / "data_activist" / "data.json"
FUNDS = BASE / "activist_funds.json"
HOLIDAYS = BASE / "docs" / "holidays.json"
KEY_FILE = Path.home() / "automation" / "edinet_api_key.txt"   # 公開リポジトリに置かない
API = "https://api.edinet-fsa.go.jp/api/v2"
UA = {"User-Agent": "Mozilla/5.0 kabulog/activist"}
JST = dt.timezone(dt.timedelta(hours=9))
KEEP_DAYS = 400       # これより古い行は捨てる
PRICE_DAYS = 31       # 現在値を取り直す範囲(提出日がこの日数以内の行)


def norm(s: str) -> str:
    return unicodedata.normalize("NFKC", s or "").lower().replace(" ", "")


def get(url: str, retries: int = 3) -> bytes:
    for i in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            if i == retries - 1:
                raise
            print(f"  retry {i + 1}: {e}", file=sys.stderr)
            time.sleep(3 * (i + 1))
    raise RuntimeError("unreachable")


# ---------- 営業日 ----------

def holidays() -> set[str]:
    return set(json.loads(HOLIDAYS.read_text(encoding="utf-8"))["dates"])


def is_bday(d: dt.date, hol: set[str]) -> bool:
    return d.weekday() < 5 and d.isoformat() not in hol


def prev_bdays(d: dt.date, n: int, hol: set[str]) -> list[dt.date]:
    """d を含めて遡った n 営業日(新しい順)。"""
    out = []
    while len(out) < n:
        if is_bday(d, hol):
            out.append(d)
        d -= dt.timedelta(days=1)
    return out


# ---------- EDINET ----------

def list_docs(day: dt.date, key: str) -> list[dict]:
    q = urllib.parse.urlencode({"date": day.isoformat(), "type": 2, "Subscription-Key": key})
    js = json.loads(get(f"{API}/documents.json?{q}"))
    st = str(js.get("metadata", {}).get("status", js.get("statusCode", "")))
    if st not in ("200", ""):
        raise RuntimeError(f"EDINET {day}: {js.get('metadata') or js}")
    return js.get("results") or []


def doc_csv_rows(doc_id: str, key: str) -> list[dict]:
    """type=5 は XBRL を CSV にした zip。中身は UTF-16 のタブ区切り。"""
    q = urllib.parse.urlencode({"type": 5, "Subscription-Key": key})
    raw = get(f"{API}/documents/{doc_id}?{q}")
    rows: list[dict] = []
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for n in z.namelist():
            if n.lower().endswith(".csv"):
                rows += list(csv.DictReader(io.StringIO(z.read(n).decode("utf-16")), delimiter="\t"))
    return rows


def num(v) -> float | None:
    if v is None:
        return None
    s = unicodedata.normalize("NFKC", str(v)).replace(",", "").replace("円", "").strip()
    m = re.search(r"-?\d+(\.\d+)?", s)
    return float(m.group()) if m else None


def pick(rows, label, exact=False):
    return [r for r in rows if ((r.get("項目名", "") == label) if exact else (label in r.get("項目名", "")))]


def total_value(rows, label, exact=False):
    """共同保有者がいると提出者ごとの値と合計が両方出る。Member の付かないコンテキスト(合計)を優先。"""
    cand = [r for r in pick(rows, label, exact) if num(r.get("値")) is not None]
    if not cand:
        return None
    plain = [r for r in cand if "Member" not in r.get("コンテキストID", "")]
    return max(num(r["値"]) for r in (plain or cand))


def pct(v):
    """保有割合は 0.0531 のような比率で入ることがあるので % にそろえる。"""
    if v is None:
        return None
    return v * 100 if v <= 1 else v


def avg_unit_price(rows, want: str):
    """「最近60日間の取得又は処分の状況」を行(コンテキスト)ごとに束ね、取得/処分の加重平均単価を出す。"""
    by_ctx: dict[str, dict] = {}
    for r in rows:
        name, ctx = r.get("項目名", ""), r.get("コンテキストID", "")
        if not ctx:
            continue
        slot = by_ctx.setdefault(ctx, {})
        if "単価" in name:
            slot["price"] = num(r.get("値"))
        elif name == "数量" or name.endswith("数量"):
            slot["qty"] = num(r.get("値"))
        elif "取得又は処分の別" in name:
            slot["side"] = r.get("値", "")
    q = v = 0.0
    for s in by_ctx.values():
        if s.get("price") and s.get("qty") and want in (s.get("side") or ""):
            q += s["qty"]
            v += s["qty"] * s["price"]
    return v / q if q else None


# ---------- 株価 ----------

def last_price(code: str):
    try:
        js = json.loads(get(f"https://query1.finance.yahoo.com/v8/finance/chart/{code}.T?range=5d&interval=1d", retries=2))
        closes = [c for c in js["chart"]["result"][0]["indicators"]["quote"][0]["close"] if c]
        return round(closes[-1], 1) if closes else None
    except Exception as e:  # noqa: BLE001
        print(f"  price {code}: {e}", file=sys.stderr)
        return None


# ---------- 組み立て ----------

def load_funds():
    js = json.loads(FUNDS.read_text(encoding="utf-8"))
    return [(f["name"], [norm(m) for m in f["match"] if m]) for f in js["funds"]]


def which_fund(filer: str, funds):
    f = norm(filer)
    for name, pats in funds:
        if any(p in f for p in pats):
            return name
    return None


def build_row(doc, fund, key, debug=False):
    rows = doc_csv_rows(doc["docID"], key)
    if debug:
        for r in rows[:400]:
            print("   ", r.get("項目名"), "|", r.get("コンテキストID"), "|", r.get("値"))
    after = pct(total_value(rows, "株券等保有割合", exact=True))
    before = pct(total_value(rows, "直前の報告書に記載された株券等保有割合"))
    shares = total_value(rows, "発行済株式等総数")
    issuer = next((r["値"] for r in pick(rows, "発行者の名称")), "")
    code = next((r["値"] for r in pick(rows, "証券コード")), "")
    code = re.sub(r"[^0-9A-Z]", "", unicodedata.normalize("NFKC", code).upper())[:4]
    if after is None:
        print(f"  skip {doc['docID']}: 保有割合が読めない", file=sys.stderr)
        return None
    before = before or 0.0
    delta = after - before
    kind = "new" if before == 0 and after >= 5 else "out" if after < 5 else "buy" if delta >= 0 else "sell"
    unit = avg_unit_price(rows, "取得" if delta >= 0 else "処分")
    amount = round(abs(delta) / 100 * shares * unit / 1e8, 1) if unit and shares else None
    return {
        "date": (doc.get("submitDateTime") or "")[:10],
        "time": (doc.get("submitDateTime") or "")[11:16],
        "fund": fund,
        "filer": doc.get("filerName"),
        "code": code,
        "name": issuer,
        "kind": kind,
        "doc": doc.get("docDescription"),
        "before": round(before, 2),
        "after": round(after, 2),
        "unit": round(unit, 1) if unit else None,
        "amount": amount,
        "price": None,
        "docID": doc["docID"],
        "src": "edinet",
    }


def fetch_day(day, key, funds, include_corr, debug):
    out = []
    for d in list_docs(day, key):
        if d.get("docTypeCode") not in ("350", "360"):
            continue
        if "訂正" in (d.get("docDescription") or "") and not include_corr:
            continue
        if d.get("withdrawalStatus") not in (None, "0"):
            continue
        fund = which_fund(d.get("filerName") or "", funds)
        if not fund:
            continue
        print(f"  {day} {fund} {d['docID']} {d.get('docDescription')}")
        row = build_row(d, fund, key, debug)
        if debug:
            print(json.dumps(row, ensure_ascii=False, indent=1))
            sys.exit(0)
        if row:
            row["date"] = row["date"] or day.isoformat()
            out.append(row)
        time.sleep(0.5)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="基準日 YYYY-MM-DD(既定: 今日・日本時間)")
    ap.add_argument("--lookback", type=int, default=3, help="基準日を含めて取り直す営業日数(既定3)")
    ap.add_argument("--backfill", type=int, help="直近N営業日をまとめて取り直す")
    ap.add_argument("--include-corrections", action="store_true", help="訂正報告書も含める")
    ap.add_argument("--debug", action="store_true")
    a = ap.parse_args()

    key = os.environ.get("EDINET_API_KEY", "").strip()
    if not key and KEY_FILE.exists():
        key = KEY_FILE.read_text(encoding="utf-8").strip()
    if not key:
        sys.exit(f"EDINET API キーがありません。{KEY_FILE} に1行で保存するか、環境変数 EDINET_API_KEY を設定")

    hol = holidays()
    base = dt.date.fromisoformat(a.date) if a.date else dt.datetime.now(JST).date()
    if not a.date and not a.backfill and not is_bday(base, hol):
        print(f"{base} は休場日なので何もしない")
        return

    data = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"rows": []}
    rows = data.get("rows", [])

    days = set(prev_bdays(base, a.backfill or a.lookback, hol))
    days |= {dt.date.fromisoformat(r["date"]) for r in rows if r.get("src") == "tv"}   # 見本行の日は本物に置き換える
    funds = load_funds()

    for day in sorted(days, reverse=True):
        got = fetch_day(day, key, funds, a.include_corrections, a.debug)
        ds = day.isoformat()
        rows = [r for r in rows if r.get("date") != ds] + got
        print(f"{ds}: {len(got)} 件")

    # 現在値は直近 PRICE_DAYS 日分だけ取り直す(同じ銘柄は1回)
    today = dt.datetime.now(JST).date()
    recent = [r for r in rows if r.get("code") and (today - dt.date.fromisoformat(r["date"])).days <= PRICE_DAYS]
    prices = {}
    for c in sorted({r["code"] for r in recent}):
        prices[c] = last_price(c)
        time.sleep(0.3)
    for r in recent:
        if prices.get(r["code"]) is not None:
            r["price"] = prices[r["code"]]
            r["price_date"] = today.isoformat()

    cutoff = (today - dt.timedelta(days=KEEP_DAYS)).isoformat()
    rows = [r for r in rows if r.get("date", "") >= cutoff]
    rows.sort(key=lambda r: (r.get("date", ""), r.get("time", ""), r.get("fund", "")), reverse=True)
    data = {"updated": today.isoformat(), "updated_at": dt.datetime.now(JST).strftime("%Y-%m-%d %H:%M"), "rows": rows}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"保存: {OUT.relative_to(BASE)} {len(rows)} 行")


if __name__ == "__main__":
    main()
