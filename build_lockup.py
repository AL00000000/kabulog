"""IPO銘柄のロックアップ期限を集める(本人の指示 2026-12-07)。
ipokiso.com の銘柄ページの「株主構成、ロックアップなど」の表から、株主ごとの期間(180日間・約7か月間など)と
解除条件(1.5倍など)を読み、上場日から期限の目安を計算して docs/data_lockup/lockup.json に書く。
株ログの全タブで、ファンドが売れるようになる頃の銘柄に「!」を付ける(表示は docs/stockmemo.js・本人の指示 2026-12-07)。
  - ファンドのロックアップ期限の31日前〜期限の7日後
  - ファンドの「公開価格の◯倍で解除」条件に株価(終値)が90%以上まで近づいたとき・届いた日から14日間

注意:
  - 期限は「上場日 + 日数」の目安。正式な起算日・最終日は目論見書の記載(「上場日から起算して180日目の日まで」等)による
  - 「1.5倍」は公開価格の1.5倍以上で売れる(期限前に解除される)条件。株価がその水準なら期限前でも売りが出うる
  - ページを取り直すのは上場から21日以内の銘柄と未取得の銘柄だけ(上場後は表がほぼ変わらないため)
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT = BASE / "docs" / "data_lockup" / "lockup.json"
SITE = "https://www.ipokiso.com"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"}
KEEP_DAYS = 400          # 上場からこの日数を過ぎた銘柄は捨てる(ロックアップはほぼ1年以内。3年などの長期は対象外になる)
REFRESH_DAYS = 21
FULL = "--all" in sys.argv     # 全銘柄のページを取り直す(読み方を直したとき用)


# ファンド(VC・PE・投資事業組合など)かどうかは株主名で判定する。資産管理会社などが少し紛れうる
FUND = re.compile(r"投資事業有限責任組合|投資組合|ファンド|Fund|FUND|L\.?P\.?|LLC|LPS|リミテッド|パートナーシップ|キャピタル|Capital|CAPITAL|"
                  r"ベンチャー|Venture|VENTURE|ジャフコ|JAFCO|インキュベ|Incubat|Investment|インベストメント|GP|号|投資育成|INCJ|政策投資|支援機構|産業革新")
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{}.T?period1={}&period2={}&interval=1d"


def closes(code: str, since: dt.date):
    """上場日からの日足終値 [(日付, 終値)]。取れなければ []"""
    p1 = int(dt.datetime(since.year, since.month, since.day).timestamp()) - 86400
    try:
        req = urllib.request.Request(YAHOO.format(code, p1, int(time.time())), headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r:
            j = json.load(r)
        res = j["chart"]["result"][0]
        jst = dt.timezone(dt.timedelta(hours=9))
        return [(dt.datetime.fromtimestamp(t, jst).date().isoformat(), c)
                for t, c in zip(res.get("timestamp") or [], res["indicators"]["quote"][0]["close"]) if c]
    except Exception as e:
        print("株価が取れない", code, e, file=sys.stderr)
        return []


def add_prices(stocks: dict, today: dt.date):
    """ファンドに「公開価格の◯倍で解除」の条件がある銘柄だけ、直近終値と、条件に初めて届いた日(終値)を付ける"""
    for code, v in stocks.items():
        fr = [t for t in v["terms"] if t.get("fund") and t.get("release") and v.get("offer")]
        if not fr:
            v.pop("px", None)
            continue
        cl = [x for x in closes(code, dt.date.fromisoformat(v["listed"])) if x[0] >= v["listed"]]
        time.sleep(0.4)
        if not cl:
            continue
        v["px"] = {"date": cl[-1][0], "close": round(cl[-1][1], 1)}
        for t in fr:
            t["release_price"] = round(v["offer"] * t["release"], 1)
            t["met"] = next((d for d, c in cl if c >= t["release_price"]), None)


def get(url: str) -> str:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def text(h: str) -> str:
    h = re.sub(r"<br\s*/?>", " ", h)
    h = re.sub(r"<[^>]+>", "", h)
    return re.sub(r"\s+", " ", h.replace("&nbsp;", " ")).strip()


def add_months(d: dt.date, n: int) -> dt.date:
    y, m = divmod(d.month - 1 + n, 12)
    y += d.year
    m += 1
    for day in (d.day, 30, 29, 28):
        try:
            return dt.date(y, m, day)
        except ValueError:
            continue
    raise ValueError


def parse(url: str, html: str) -> dict | None:
    m = re.search(r"（([0-9][0-9A-Z]{3})）", html[:20000])
    if not m:
        return None
    code = m.group(1)
    nm = re.search(r"<title>\s*([^<（\[]+)", html)
    name = nm.group(1).strip() if nm else ""
    i = html.find("上場日")
    lm = re.search(r"(20\d\d)年(\d{1,2})月(\d{1,2})日", html[i:i + 1500]) if i >= 0 else None
    if not lm:
        return None
    listed = dt.date(int(lm.group(1)), int(lm.group(2)), int(lm.group(3)))
    offer = None
    om = re.search(r"公募価格\s*([\d,]+)円", text(html))     # 「公募価格 未発表」のときは拾わない
    if om:
        offer = int(om.group(1).replace(",", ""))
    terms = []
    t = re.search(r'<table class="kobetudate05">(.*?)</table>', html, re.S)
    if t:
        for row in re.findall(r"<tr>(.*?)</tr>", t.group(1), re.S):
            cells = [text(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
            if len(cells) < 3 or not cells[2]:
                continue
            lk = cells[2]
            end = None
            dm = re.search(r"(\d+)日", lk)
            mm = re.search(r"(\d+)\s*(?:か|ヶ|ケ|カ)?月", lk)
            ym = re.search(r"(\d+)\s*年", lk)
            if dm:
                end = listed + dt.timedelta(days=int(dm.group(1)))
            elif mm:
                end = add_months(listed, int(mm.group(1)))
            elif ym:
                end = add_months(listed, 12 * int(ym.group(1)))
            # 「継続保有」「継続所有」は期限の書き方が銘柄ごとに違うので期限なし(表示だけする)
            rel = re.search(r"([\d.]+)倍", lk)
            terms.append({"holder": cells[0], "pct": cells[1], "text": lk, "fund": bool(FUND.search(cells[0])),
                          "end": end.isoformat() if end else None, "release": float(rel.group(1)) if rel else None})
    return {"code": code, "name": name, "listed": listed.isoformat(), "offer": offer, "url": url, "terms": terms}


def index_links() -> list[str]:
    out = []
    y = dt.date.today().year
    for u in (f"{SITE}/company/index.html", f"{SITE}/company/{y - 1}/index.html"):
        try:
            h = get(u)
        except Exception as e:      # 年の切り替わり直後などで無いページは飛ばす
            print("一覧を取れない", u, e, file=sys.stderr)
            continue
        for p in re.findall(r'href="(/company/20\d\d/[\w\-]+\.html)"', h):
            if not p.endswith("/index.html") and p not in out:
                out.append(p)
    return out


def main() -> int:
    today = dt.date.today()
    old = {}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8")).get("stocks", {})
    by_url = {v["url"]: v for v in old.values()}
    links = index_links()
    if not links:
        print("ipokisoの一覧が取れない", file=sys.stderr)
        return 1
    stocks, n_get = {}, 0
    for p in links:
        url = SITE + p
        v = by_url.get(url)
        if v and not FULL and (today - dt.date.fromisoformat(v["listed"])).days > REFRESH_DAYS:
            stocks[v["code"]] = v
            continue
        try:
            v = parse(url, get(url)) or v
            n_get += 1
        except Exception as e:
            print("取れない", url, e, file=sys.stderr)
        time.sleep(1.0)
        if v:
            stocks[v["code"]] = v
    stocks = {c: v for c, v in stocks.items() if (today - dt.date.fromisoformat(v["listed"])).days <= KEEP_DAYS
              and v["listed"] <= today.isoformat() and v["terms"]}
    for v in stocks.values():          # 古いキャッシュにも fund を付け直す(判定の正規表現を変えたとき用)
        for t in v["terms"]:
            t["fund"] = bool(FUND.search(t["holder"]))
    add_prices(stocks, today)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"updated": today.isoformat(), "source": SITE + "/company/",
                               "note": "期限は上場日+期間の目安。正式な日は目論見書による。releaseは公開価格の何倍で解除か",
                               "stocks": dict(sorted(stocks.items()))}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    soon = [(t["end"], c, v["name"], t["holder"]) for c, v in stocks.items() for t in v["terms"]
            if t.get("fund") and t["end"] and -7 <= (dt.date.fromisoformat(t["end"]) - today).days <= 31]
    soon += [("条件" + str(t.get("met") or "未達"), c, v["name"], f'{t["holder"]} {t["release_price"]}円 現在{v["px"]["close"]}')
             for c, v in stocks.items() if v.get("px") for t in v["terms"] if t.get("release_price")
             and (v["px"]["close"] >= t["release_price"] * 0.9)]
    print(f"一覧 {len(links)}件・取得 {n_get}件 → 記録 {len(stocks)}銘柄・31日以内に期限 {len({s[1] for s in soon})}銘柄")
    for s in sorted(soon):
        print(" ", *s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
