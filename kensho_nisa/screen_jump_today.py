# -*- coding: utf-8 -*-
"""今日(損出し最終日)に前日比+13%以上のグロース株・上場1年以内の株を株探の値上がり率ランキングから洗い出す。
時価総額は株探の個別ページ、売買代金は cache_period/bars.json の直近10営業日平均(今日を含まない)。
上場日は panel.pkl の最初の値(11/30まで)。panel に無い銘柄は12月以降の上場とみなす。"""
import json, re, sys, time
from pathlib import Path
import pandas as pd, requests
sys.stdout.reconfigure(encoding="utf8")
HERE = Path(__file__).resolve().parent
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}
TODAY = pd.Timestamp.now().normalize()
txt = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)).strip()
BR = [(100, 30), (200, 50), (500, 80), (700, 100), (1000, 150), (1500, 300), (2000, 400), (3000, 500), (5000, 700), (7000, 1000),
      (10000, 1500), (15000, 3000), (20000, 4000), (30000, 5000), (50000, 7000), (70000, 10000), (100000, 15000), (1e12, 30000)]
lim = lambda p: next(v for b, v in BR if p < b)

fp = HERE / "data" / "first_date.json"
if not fp.exists():
    P = pd.read_pickle(HERE / "data" / "panel.pkl")
    fp.write_text(json.dumps({c: str(s.first_valid_index().date()) for c, s in P["c"].items() if s.first_valid_index() is not None}))
FIRST = json.loads(fp.read_text())

rows = []
for page in range(1, 15):
    h = requests.get(f"https://kabutan.jp/warning/?mode=2_1&market=0&page={page}", headers=UA, timeout=30).text
    h = h[h.find("stock_table st_market"):]
    body = h[h.find("<tbody>"):h.find("</tbody>")]
    stop = False
    for tr in re.findall(r"<tr>(.*?)</tr>", body, re.S):
        cells = [txt(x) for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
        f = lambda s: float(s.replace(",", "").replace("%", "").strip())
        px, chg, pct = f(cells[5]), f(cells[7]), f(cells[8])
        if pct < 13: stop = True; break
        rows.append(dict(code=cells[0], name=cells[1], mkt=cells[2], px=px, chg=chg, pct=pct, S=cells[6]))
    time.sleep(3)
    if stop: break
R = pd.DataFrame(rows)
print("前日比+13%以上:", len(R), "銘柄（全市場）", pd.Timestamp.now().strftime("%H:%M"))

def age(c):
    f = FIRST.get(c)
    return None if f is None else (TODAY - pd.Timestamp(f)).days
R["first"] = R.code.map(FIRST)
R["young"] = R.code.map(lambda c: FIRST.get(c) is None or age(c) <= 365)
R = R[(R.mkt == "東Ｇ") | R.young].copy()
R["stop"] = [s == "S" or chg >= lim(px - chg) for s, px, chg in zip(R.S, R.px, R.chg)]

B = json.loads((HERE.parent / "cache_period" / "bars.json").read_text(encoding="utf8"))
def tv10(c):
    b = [r for r in B.get(c, []) if r[2]]
    return round(sum(r[1] * r[2] for r in b[-10:]) / len(b[-10:]) / 1e8, 2) if len(b) >= 10 else None
R["tv10"] = R.code.map(tv10)

jpx = ""
for u in ("https://www.jpx.co.jp/markets/equities/margin-reg/index.html", "https://www.jpx.co.jp/markets/equities/margin-daily/index.html"):
    r = requests.get(u, headers=UA, timeout=30); r.encoding = "utf-8"; jpx += txt(r.text)

out = []
for _, r in R.iterrows():
    c = r.code; d = r.to_dict()
    h = requests.get(f"https://kabutan.jp/stock/?code={c}", headers=UA, timeout=30).text; t = txt(h)
    m = re.search(r"時価総額\s*([\d,\.]+)\s*(兆)?\s*([\d,\.]*)\s*億円", t)
    d["cap"] = (float(m[1].replace(",", "")) * 1e4 + (float(m[3].replace(",", "")) if m[3] else 0)) if m and m[2] else (float(m[1].replace(",", "")) if m else None)
    m = re.search(r"売買代金\s*([\d,\.]+)\s*百万円", t); d["tv_today"] = round(float(m[1].replace(",", "")) / 100, 2) if m else None
    news = re.findall(r'<a href="/stock/news\?code=' + c + r'[^"]*"[^>]*>(.*?)</a>', h)
    d["news"] = txt(news[0])[:40] if news else ""
    time.sleep(3)
    try:
        y = requests.get(f"https://minkabu.jp/stock/{c}/yutai", headers=UA, timeout=30).text
        m = re.search(r"権利確定月は([^！!。]+)", y); d["yutai"] = m[1] if m else "なし"
    except Exception:
        d["yutai"] = "?"
    d["jpx"] = "規制/日々公表" if re.search(r"(?<![0-9A-Z])" + c + r"(?![0-9A-Z])", jpx) else ""
    time.sleep(2)
    out.append(d)
O = pd.DataFrame(out).sort_values("pct", ascending=False)
O.to_csv(HERE / "data" / f"jump_today_{TODAY:%Y%m%d_%H%M}.csv".replace("_0000", "") , index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
print(O[["code", "name", "mkt", "px", "pct", "stop", "first", "cap", "tv10", "tv_today", "yutai", "jpx", "news"]].to_string(index=False))
