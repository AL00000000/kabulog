# -*- coding: utf-8 -*-
"""「公募割れ」タブのデータ。IPOの初値が公募価格(公開価格)を下回った銘柄の履歴。

取得元: IPO基礎知識(ipokiso.com)の年別一覧 /company/YYYY/index.html(2011年〜)と今年の一覧 /company/index.html。
        年によって表の形が2通りある(〜2017: 1つの表に企業名も入る / 2018〜: 企業名の表とデータの表が別)。
        どちらも見出し(th)の名前で列を決めるので、列の並びが変わっても読める。
        2001〜2010年は old_2001_2010.json(2026-12-14 に 96ut.com/ipo/list.php?year= から一度だけ取ったもの)を足す。
        2002〜2010年は社数が学術統計(慶應・金子名誉教授)と一致、2001年だけ169社中150社。REITは入れていない。
出力: docs/data_kobowari/data.json
      {"updated": 最新の公募割れの上場日, "fetched": 取得時刻, "source": ..., "rows": [全IPO(初値の決まったもの)]}
      rows の各行: {"date","code","name","market","kari"(仮条件),"souten"(想定価格),"kobo"(公募価格),"hatsune"(初値),"pct","url"}
      updated は公募割れが新しく出たときだけ進む(株ログの NEW 表示はこの値で決まる)。

毎日 19:30 にタスクスケジューラ(\\StockAutomation\\kobowari)が動かす。過去の年は data.json に残っている分を使い、
取り直すのは今年と去年だけ。`py build_kobowari.py --all` で全年を取り直す。
"""
import datetime
import json
import re
import sys
import time
import unicodedata
import urllib.request
from pathlib import Path

BASE = Path(__file__).parent
OUT = BASE / "docs" / "data_kobowari" / "data.json"
SITE = "https://www.ipokiso.com"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
OLD = BASE / "docs" / "data_kobowari" / "old_2001_2010.json"
FIRST_YEAR = 2011


def get(url):
    last = None
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2)
    raise last


def txt(h):
    h = re.sub(r"<br\s*/?>", " ", h)
    h = re.sub(r"<[^>]+>", " ", h).replace("&nbsp;", " ")
    return re.sub(r"\s+", " ", h).strip()


def yen(s):
    m = re.search(r"([\d,]+(?:\.\d+)?)\s*円", s or "")
    if not m:
        return None
    t = m.group(1).replace(",", "")
    if re.fullmatch(r"\d+\.\d{3}", t):          # 「10.480円」のように桁区切りをピリオドで打ってある行がある(2013年 オークファン)
        t = t.replace(".", "")
    v = float(t)
    return int(v) if v.is_integer() else v


def code_of(h, bare=False):
    """「（1234）」の形のコード。bare=True は括弧なしの列(〜2014年の「銘柄コード」列)"""
    m = re.search(r"^\s*([0-9][0-9A-Z]{3})\b" if bare else r"[（(]\s*([0-9][0-9A-Z]{3})\s*[）)]", txt(h))
    return m.group(1) if m else None


def name_of(h):
    m = re.search(r"<a[^>]*>(.*?)</a>", h, re.S)
    s = txt(m.group(1)) if m else re.split(r"[（(]", txt(h))[0]
    return s.replace("・ ", "・").replace(" ", "") if re.search(r"[ぁ-んァ-ヶ一-龥]", s) else s


def link_of(h):
    m = re.search(r'href="(/company/[^"]+\.html)"', h)
    return SITE + m.group(1) if m else ""


def parse(html, year):
    """年の一覧ページから行を取り出す。見出し行(th)を覚えておき、その後の行をその見出しで読む。"""
    html = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    names, rows = [], []          # 2018年以降は企業名の表が先に来るので、名前を順に積んでおいてデータ行と組にする
    for tb in re.findall(r'<table class="sche"[^>]*>(.*?)</table>', html, re.S):
        head = []
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S):
            ths = re.findall(r"<th[^>]*>(.*?)</th>", tr, re.S)
            if ths:
                head = [txt(x).replace(" ", "") for x in ths]
                continue
            tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            if not tds or not head:
                continue
            if head == ["企業名"] * len(head) and len(tds) == 1:
                names.append(tds[0])
                continue
            if "公募価格" not in head or len(tds) < len(head) - 1:
                continue
            col = {h: tds[i] for i, h in enumerate(head) if i < len(tds)}
            if "企業名" in col:
                nh = col["企業名"]
                code = code_of(col.get("銘柄コード", ""), True) or code_of(col.get("銘柄コード", "")) or code_of(nh)
            else:
                nh = names.pop(0) if names else ""
                code = code_of(nh)
            m = re.search(r"(\d{1,2})/(\d{1,2})", txt(col.get("上場日", "")))
            if not m or not code:
                continue
            rows.append({
                "date": f"{year}-{int(m.group(1)):02d}-{int(m.group(2)):02d}",
                "code": code, "name": name_of(nh),
                "market": txt(col.get("上場市場", "")).replace(" ", ""),
                "souten": yen(col.get("想定価格")), "kari": txt(col.get("仮条件", "")).replace(" ", ""),
                "kobo": yen(col.get("公募価格")), "hatsune": yen(col.get("初値")),
                "url": link_of(nh),
            })
    return rows


MARKETS = ["東証プライム", "東証スタンダード", "東証グロース", "東証マザーズ", "東証1部", "東証2部", "東証REIT", "東証インフラ",
           "JASDAQ", "名証", "札証", "福証"]


# 取得元の市場欄が「未定」のまま残っている銘柄
FIX_MARKET = {"7354": "東証1部"}   # ダイレクトマーケティングミックス(2020-10-05 東証1部に直接上場)


def market_of(s):
    """表記ゆれ(全角・「東証マザーズ名証セントレックス」のような重複上場の併記)を主市場1つにそろえる"""
    s = unicodedata.normalize("NFKC", s or "").replace(" ", "")
    s = s.replace("東証・名証1部", "東証1部").replace("札幌", "札証").replace("福岡", "福証")
    for m in MARKETS:
        if s.startswith(m):
            return m
    if s.startswith("東証"):
        return "東証1部" if s == "東証" else s[:4]
    return s or "不明"


def fetch_year(y, this_year):
    url = f"{SITE}/company/index.html" if y == this_year else f"{SITE}/company/{y}/index.html"
    rows = parse(get(url), y)
    print(f"  {y}: {len(rows)}社", flush=True)
    return rows


def main():
    today = datetime.date.today()
    this_year = today.year
    old = {}
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            old = {}
    full = "--all" in sys.argv or not old.get("rows")
    years = range(FIRST_YEAR, this_year + 1) if full else range(this_year - 1, this_year + 1)
    got, failed = {}, set()
    for y in years:
        try:
            got[y] = fetch_year(y, this_year)
        except Exception as e:  # noqa: BLE001
            print(f"  {y}: 取得失敗 {e}", flush=True)
            failed.add(y)
        time.sleep(0.7)
    if not got:
        raise SystemExit("1年も取れなかった")
    rows = [r for r in old.get("rows") or [] if FIRST_YEAR <= int(r["date"][:4]) and int(r["date"][:4]) not in got]   # 取り直した年は入れ替え
    rows += json.loads(OLD.read_text(encoding="utf-8"))
    for y in sorted(got):
        rows += got[y]
    seen, out = set(), []
    for r in sorted(rows, key=lambda r: (r["date"], r["code"]), reverse=True):
        if (r["code"], r["date"]) in seen:
            continue
        seen.add((r["code"], r["date"]))
        r["market_raw"] = r.get("market_raw") or r["market"]
        r["market"] = FIX_MARKET.get(r["code"]) or market_of(r["market_raw"])
        if r["kobo"] and r["hatsune"]:
            r["pct"] = round((r["hatsune"] / r["kobo"] - 1) * 100, 2)
        else:
            r["pct"] = None
        # 上場日が先の行(まだ初値が無い)と、上場中止で値の無い行は出さない
        if r["date"] > today.isoformat() or r["pct"] is None:
            continue
        out.append(r)
    wari = [r for r in out if r["pct"] < 0]
    updated = wari[0]["date"] if wari else None
    res = {"updated": updated, "fetched": datetime.datetime.now().isoformat(timespec="seconds"),
           "source": "IPO基礎知識(ipokiso.com)の年別一覧、2001〜2010年は96ut.com", "rows": out}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"data_kobowari/data.json: IPO {len(out)}社 / 公募割れ {len(wari)}社 / 最新 {updated}", flush=True)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
