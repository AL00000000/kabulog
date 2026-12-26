"""投資信託の騰落率ランキング（年率）— 株ログ「投資信託の年率リターン」タブのデータを作る。

母集団: Yahoo!ファイナンスの「投資信託ランキング 人気（資金流入）」上位50
        https://finance.yahoo.co.jp/funds/ranking/inflowamount
        （全販売会社合計・直近1か月の資金流入額。買付金額そのものではない。
          無料・ログインなしで50位まで出す買付金額ランキングが見つからなかったため、本人が 2026-12-26 に選んだ）
基準価額と分配金: 投資信託協会「投信総合検索ライブラリー」のCSV（設定日から毎日）
        ファンド一覧（協会コード→ISIN・設定日）は同サイトの fundDataSearch から1回で取る。

計算（本人の指定 2026-12-26）:
- 期間は今日から遡った 6か月・1年・3年・5年・10年 と 設定来（固定の列）
- 分配金は再投資したものとして計算する（指数_t = 指数_{t-1} × (基準価額_t + 分配金_t) ÷ 基準価額_{t-1}）
- 騰落率は年率（年平均）にそろえる：(終点 ÷ 起点)^(365 ÷ 日数) − 1
- 期間の始まりより後に設定されたファンドは、設定日から年率にする（since=True の印）

出力: docs/data_fund/returns.json
基準価額のCSVは cache_fund/（Git管理外）に置き、公開しない。
"""
import csv
import io
import json
import re
import sys
import time
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent
CACHE = BASE / "cache_fund"
OUT = BASE / "docs" / "data_fund" / "returns.json"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}
RANK_URL = "https://finance.yahoo.co.jp/funds/ranking/inflowamount"
LIST_URL = "https://toushin-lib.fwg.ne.jp/FdsWeb/FDST999900/fundDataSearch"
CSV_URL = "https://toushin-lib.fwg.ne.jp/FdsWeb/FDST030000/csv-file-download?isinCd={isin}&associFundCd={code}"
PERIODS = [("6m", 6), ("1y", 12), ("3y", 36), ("5y", 60), ("10y", 120)]


def get(url, data=None, headers=None, timeout=60):
    h = dict(UA)
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h)
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:
            if i == 2:
                raise
            print("  retry", url[:80], e)
            time.sleep(5)


def unesc(s):
    return (s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
            .replace("&quot;", '"').replace("&#x27;", "'").replace("&#39;", "'"))


def ranking():
    """Yahoo の資金流入ランキング上位50。[(順位, 協会コード, 名前, 分類, 流入額百万円)], 更新日時"""
    s = get(RANK_URL).decode("utf-8", "replace")
    m = re.search(r"更新日時：\s*(\d{4}/\d{1,2}/\d{1,2}\s+\d{1,2}:\d{2})", re.sub(r"<[^>]+>", "", s))
    upd = m.group(1) if m else ""
    rows = []
    for tr in re.findall(r"<tr>(.*?)</tr>", s, re.S):
        rk = re.search(r'aria-label="(\d+)位"', tr)
        a = re.search(r'href="/quote/([0-9A-Z]{8})"[^>]*FundsRanking__fundNameLink[^>]*>(.*?)<span[^>]*FundsRanking__fundCategory[^>]*>(.*?)</span>', tr, re.S)
        fl = re.search(r'FundsRanking__totalReturn.*?StyledNumber__value[^>]*>([^<]+)<', tr, re.S)
        if not (rk and a):
            continue
        inflow = None
        if fl:
            try:
                inflow = float(fl.group(1).replace(",", "").replace("+", ""))
            except ValueError:
                pass
        rows.append({"rank": int(rk.group(1)), "code": a.group(1), "name": unesc(a.group(2).strip()),
                     "cat": unesc(a.group(3).strip()), "inflow": inflow})
    rows.sort(key=lambda r: r["rank"])
    return rows[:50], upd


def fund_list():
    """協会コード → {isin, 設定日, 正式名}。1日1回だけ取り直す。"""
    CACHE.mkdir(exist_ok=True)
    f = CACHE / "_list.json"
    if f.exists() and datetime.fromtimestamp(f.stat().st_mtime).date() == date.today():
        return json.loads(f.read_text(encoding="utf-8"))
    arr = ['s_investAssetKindCd', 's_investArea3kindCd', 's_instCd', 's_fdsInstCd', 's_dcFundCD', 't_investArea10kindCd',
           't_investAssetKindCd', 't_instCd', 't_fdsInstCd', 's_investArea10kindCd', 's_setlFqcy', 's_dividend1y',
           's_totalNetAssets', 's_nowToRedemptionDate', 's_establishedDateToNow', 's_isinCd']
    body = {"startNo": 0, "draw": 1, "searchBtnClickFlg": True, "pageSize": 10000}
    for k in arr:
        body[k] = []
    j = json.loads(get(LIST_URL, json.dumps(body).encode(), {"Content-Type": "application/json"}, timeout=120))
    out = {}
    for r in j["searchResultInfo"]["resultInfoMapList"]:
        if r.get("associFundCd") and r.get("isinCd"):
            out[r["associFundCd"]] = {"isin": r["isinCd"], "est": (r.get("establishedDate") or "")[:10],
                                      "name": r.get("fundNm") or "", "redemption": (r.get("redemptionDate") or "")[:10]}
    if len(out) < 1000:
        raise SystemExit(f"協会のファンド一覧が少なすぎる({len(out)}件)。取得方法が変わった可能性")
    f.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def history(code, isin):
    """[(日付, 基準価額, 純資産百万円, 分配金)] 古い順"""
    raw = get(CSV_URL.format(isin=isin, code=code)).decode("cp932", "replace")
    if not raw.startswith("年月日"):
        raise ValueError("CSVの形が違う: " + raw[:60])
    (CACHE / f"{code}.csv").write_text(raw, encoding="utf-8")
    out = []
    for row in csv.reader(io.StringIO(raw)):
        m = re.match(r"(\d{4})年(\d{2})月(\d{2})日", row[0] if row else "")
        if not m:
            continue
        try:
            nav = float(row[1])
        except (ValueError, IndexError):
            continue
        aum = float(row[2]) if len(row) > 2 and row[2] not in ("", "-") else None
        div = float(row[3]) if len(row) > 3 and row[3] not in ("", "-") else 0.0
        out.append((date(int(m[1]), int(m[2]), int(m[3])), nav, aum, div))
    out.sort()
    return out


def months_ago(d, n):
    y, m = d.year, d.month - n
    while m <= 0:
        m += 12
        y -= 1
    for day in (d.day, 30, 29, 28):
        try:
            return date(y, m, day)
        except ValueError:
            continue


def returns(hist):
    """分配金再投資の指数から、各期間の年率と累積を出す。"""
    idx = []
    v = 1.0
    for i, (d, nav, _aum, div) in enumerate(hist):
        if i:
            v *= (nav + div) / hist[i - 1][1]
        idx.append((d, v))
    end_d, end_v = idx[-1]
    res = {}

    def one(start_target, label_since):
        # 起点 = 起点日以前で最後の営業日。設定日より前なら設定日（最初の値）
        since = False
        s = None
        for d, v in idx:
            if d <= start_target:
                s = (d, v)
            else:
                break
        if s is None:
            s = idx[0]
            since = True
        days = (end_d - s[0]).days
        if days <= 0:
            return None
        tot = end_v / s[1] - 1
        ann = (end_v / s[1]) ** (365.0 / days) - 1
        return {"a": round(ann * 100, 2), "t": round(tot * 100, 2), "from": s[0].isoformat(), "days": days,
                "since": since or label_since}

    for key, n in PERIODS:
        res[key] = one(months_ago(end_d, n), False)
    res["all"] = one(date(1900, 1, 1), True)
    return res, end_d, yearly(idx)


def yearly(idx):
    """暦年ごとの騰落率（分配金再投資・年率にしない）。本人の指示 2026-12-26「年初から年末までのリターン」。
    起点 = 前年の最終営業日の値（設定した年は設定日の値 → p="since"）、終点 = その年の最終営業日の値（今年は最新日 → p="ytd"）。
    1年に満たない年もそのままの騰落率（本人の回答）。"""
    out = {}
    last_of = {}
    for d, v in idx:
        last_of[d.year] = (d, v)
    years = sorted(last_of)
    end_year = idx[-1][0].year
    for y in years:
        if y - 1 in last_of:
            s, p = last_of[y - 1], None
        else:
            s, p = idx[0], "since"
        e = last_of[y]
        if y == end_year:
            p = p or "ytd"   # 今年は最新日まで（年初来）。年末を過ぎて翌年の値が無いあいだも年初来の扱い
        if e[0] <= s[0]:
            continue
        out[str(y)] = {"t": round((e[1] / s[1] - 1) * 100, 2), "from": s[0].isoformat(), "to": e[0].isoformat(), **({"p": p} if p else {})}
    return out


def main():
    rows, upd = ranking()
    if len(rows) < 40:
        raise SystemExit(f"Yahooのランキングが {len(rows)} 件しか読めない。ページの形が変わった可能性")
    print(f"Yahoo 資金流入ランキング {len(rows)}件（{upd}）")
    lst = fund_list()
    funds, miss = [], []
    for r in rows:
        info = lst.get(r["code"])
        if not info:
            miss.append(r["code"])
            funds.append({**r, "err": "協会の一覧に無い"})
            continue
        try:
            h = history(r["code"], info["isin"])
        except Exception as e:
            print("  !", r["code"], r["name"], e)
            funds.append({**r, "isin": info["isin"], "est": info["est"], "err": "基準価額を取れなかった"})
            continue
        time.sleep(1)
        if len(h) < 2:
            funds.append({**r, "isin": info["isin"], "est": info["est"], "err": "基準価額が足りない"})
            continue
        res, end_d, yr = returns(h)
        aum = next((x[2] for x in reversed(h) if x[2] is not None), None)
        funds.append({**r, "isin": info["isin"], "est": info["est"] or h[0][0].isoformat(), "nav": h[-1][1],
                      "aum": aum, "asof": end_d.isoformat(), "r": res,
                      "divs": sum(1 for x in h if x[3] > 0), "y": yr})
        print(f"  {r['rank']:>2} {r['name'][:24]:<24} 1y={res['1y'] and res['1y']['a']}%")
    if miss:
        print("協会の一覧に無い:", miss)
    asof = max((f["asof"] for f in funds if f.get("asof")), default="")
    out = {"updated": datetime.now().strftime("%Y-%m-%d %H:%M"), "rank_updated": upd, "asof": asof,
           "source_rank": RANK_URL, "periods": [k for k, _ in PERIODS] + ["all"], "funds": funds}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    old = None
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:
            pass
    if old and {k: v for k, v in old.items() if k != "updated"} == {k: v for k, v in out.items() if k != "updated"}:
        print("前回と同じなので書かない")
        return
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("wrote", OUT, len(funds))


if __name__ == "__main__":
    sys.exit(main())
