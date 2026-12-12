"""直近3年の2連続以上ストップ安について、株探の銘柄別ニュース一覧から前後の見出しを集める。

出力: news_recent.json  [{code, name, d1, d2, run, cc, items:[[日時, 区分, 見出し, URL], ...]}]
"""
import json, re, time, html, pathlib, datetime as dt, urllib.request
import pandas as pd

HERE = pathlib.Path(__file__).parent
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
SINCE = "2023-12-12"
ROW = re.compile(r'<td class="news_time"><time datetime="([^"]+)">.*?</time></td>\s*<td><div class="newslist_ctg[^"]*">([^<]*)</div></td>\s*<td[^>]*><a href="([^"]+)"[^>]*>(.*?)</a>', re.S)

nm = dict(pd.read_excel(HERE.parent / "cache_jpx" / "data_j_latest.xls", dtype=str)[["コード", "銘柄名"]].values)
ev = [e for e in json.loads((HERE / "events.json").read_text()) if e["d1"] >= SINCE]


def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception:
            time.sleep(3 * (i + 1))
    return ""


pages = {}


def news(code, oldest):
    """oldest 以前の記事が出るまでページを遡る"""
    out = pages.setdefault(code, {"items": [], "next": 1, "done": False})
    while not out["done"] and (not out["items"] or out["items"][-1][0][:10] >= oldest):
        t = get(f"https://kabutan.jp/stock/news?code={code}&page={out['next']}")
        rows = ROW.findall(t)
        time.sleep(0.4)
        if not rows:
            out["done"] = True
            break
        for ts, ctg, url, title in rows:
            title = html.unescape(re.sub(r"<[^>]+>", "", title)).strip()
            out["items"].append([ts[:16].replace("T", " "), ctg, title, url])
        out["next"] += 1
        if out["next"] > 80:
            out["done"] = True
    return out["items"]


res = []
for k, e in enumerate(sorted(ev, key=lambda e: e["d1"])):
    d1 = dt.date.fromisoformat(e["d1"])
    lo = str(d1 - dt.timedelta(days=10))
    hi = str(dt.date.fromisoformat(e["d2"]) + dt.timedelta(days=1)) + " 99"
    items = [x for x in news(e["code"], lo) if lo <= x[0] <= hi]
    res.append({"code": e["code"], "name": nm.get(e["code"], ""), "d1": e["d1"], "d2": e["d2"],
                "run": e["run"], "cc": round(e.get("cc", 0), 2), "items": items})
    print(k + 1, e["code"], e["d1"], len(items), flush=True)
(HERE / "news_recent.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print("done")
