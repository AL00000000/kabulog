"""ここ3ヶ月のIPOの初値からの騰落率(1週・2週・1ヶ月・2ヶ月・3ヶ月後)と、同期間のグロース250の騰落率を集計する。

使い方: python kensho_ipo3m/fetch.py [上場日の下限 YYYY-MM-DD]  → kensho_ipo3m/results.json
その後 python kensho_ipo3m/build_page.py → docs/kensho_ipo3m.html

定義(2026-12-21、AIが決めたもの):
- 対象: docs/data_lockup/lockup.json(ipokiso.com の一覧から build_lockup.py が作る)にある、上場日が下限以降の銘柄
- 初値 = 株探の日足で最初に値が付いた日(初値日)の始値。公開初日に寄らなかった銘柄は寄った日が初値日
- 1週間後=初値日から5営業日後、2週間後=10、1ヶ月後=20、2ヶ月後=40、3ヶ月後=60営業日後の終値
- グロース250 = 株探の指数日足(0012)。初値日の始値から同じ日の終値まで
"""
import datetime as dt, json, os, re, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"}
HOR = [("1週間後", 5), ("2週間後", 10), ("1ヶ月後", 20), ("2ヶ月後", 40), ("3ヶ月後", 60)]


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def growth():
    out = {}
    for line in get("https://kabutan.jp/stock/read?c=0012&m=1&k=1").strip().splitlines()[1:]:
        p = line.split(",")
        ymd = p[0].split("#")[0]
        if len(ymd) == 8 and ymd.isdigit() and p[1] and p[4]:
            out[f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}"] = (float(p[1]) / 100, float(p[4]) / 100)
    return out


def bars(code, since):
    """株探の日足(約300営業日)。[日付, 始値, 終値] を古い順に。出来高0(気配だけ)の日は除く。
    Yahooの日足は上場直後の日が抜ける銘柄があったので使わない(2026-12-21に664A等で確認)。"""
    lines = get(f"https://kabutan.jp/stock/read?c={code}&m=1&k=1").strip().splitlines()
    head = lines[0].split(",")
    div = 100 if (len(head) > 1 and head[1] == "0") else 10
    out = []
    for line in lines[1:]:
        p = line.split(",")
        ymd = p[0].split("#")[0]
        if len(p) < 6 or len(ymd) != 8 or not ymd.isdigit() or not p[1] or not p[4] or not p[5] or float(p[5]) == 0:
            continue
        out.append((f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}", float(p[1]) / div, float(p[4]) / div))
    out.sort()
    return out


def kabutan_info(code):
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", get(f"https://kabutan.jp/stock/?code={code}"))).replace("&nbsp;", " ")
    m = re.search(r"時価総額 ([\d,\.]+) (兆|億)円", t)
    cap = None
    if m:
        cap = float(m.group(1).replace(",", "")) * (10000 if m.group(2) == "兆" else 1)
    m2 = re.search(r"売買代金 ([\d,\.]+) 百万円", t)
    tv = float(m2.group(1).replace(",", "")) if m2 else None
    return cap, tv


def main():
    lo = sys.argv[1] if len(sys.argv) > 1 else (dt.date.today() - dt.timedelta(days=91)).isoformat()
    src = json.load(open(os.path.join(ROOT, "docs", "data_lockup", "lockup.json"), encoding="utf-8"))["stocks"]
    L = sorted((v for v in src.values() if v["listed"] >= lo), key=lambda v: (v["listed"], v["code"]))
    G = growth()
    gd = sorted(G)
    rows = []
    for v in L:
        code = v["code"]
        try:
            b = bars(code, dt.date.fromisoformat(v["listed"]))
        except Exception as e:
            print("株探の日足が取れない", code, e, file=sys.stderr)
            b = []
        b = [x for x in b if x[0] >= v["listed"]]
        time.sleep(3)
        try:
            cap, tv = kabutan_info(code)
        except Exception as e:
            print("株探取れない", code, e, file=sys.stderr)
            cap = tv = None
        time.sleep(3)          # 株探の Crawl-delay: 3
        row = {"code": code, "name": v["name"], "listed": v["listed"], "offer": v.get("offer"),
               "cap_oku": cap, "turnover_mil": tv, "url": v.get("url")}
        if not b:
            row["first"] = None
            rows.append(row); print(code, "初値なし"); continue
        d0, o0, _ = b[0]
        row.update(first_date=d0, first=o0, last_date=b[-1][0], last=b[-1][2],
                   first_vs_offer=(o0 / v["offer"] - 1) if v.get("offer") else None)
        g0 = G.get(d0, (None,))[0]
        res = {}
        for lab, n in HOR:
            if len(b) > n:
                d, _, c = b[n]
                gc = G.get(d, (None, None))[1]
                res[lab] = {"date": d, "close": c, "ret": c / o0 - 1,
                            "g": (gc / g0 - 1) if (g0 and gc) else None}
            else:
                res[lab] = None
        # 直近(今日まで)も参考に入れる
        gl = G[gd[-1]][1]
        res["直近"] = {"date": b[-1][0], "close": b[-1][2], "ret": b[-1][2] / o0 - 1,
                      "g": (gl / g0 - 1) if g0 else None}
        row["res"] = res
        rows.append(row)
        print(code, v["name"], d0, o0, {k: (round(x["ret"] * 100, 1) if x else None) for k, x in res.items()})
    json.dump({"made": dt.date.today().isoformat(), "since": lo, "growth_last": gd[-1], "rows": rows},
              open(os.path.join(HERE, "results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
