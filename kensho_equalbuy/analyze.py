# 起点(各年12/20)に時価総額100億円未満/500億円以上の全銘柄を同額ずつ買ったら、1か月〜5年後・今で何倍か
# 配当は税引前・再投資なし(現金で足す)。上場廃止は最終取引日の終値で現金化、以後は現金のまま。
import json, re, bisect, calendar, statistics, sys
MODE = sys.argv[1] if len(sys.argv) > 1 else "final"
from pathlib import Path
H = Path(__file__).parent
C = json.load(open(H / "data/codes.json", encoding="utf8"))
E = json.load(open(H / "data/est_mcap.json"))
NOW = "2026-12-18"
STARTS = ["2021-12-20", "2022-12-20", "2023-12-20", "2024-12-20"]
HZ = [("1か月後", 0, 1), ("半年後", 0, 6), ("1年後", 1, 0), ("3年後", 3, 0), ("5年後", 5, 0)]
def add(d, y, m):
    Y, M, D = int(d[:4]) + y, int(d[5:7]) + m, int(d[8:])
    Y += (M - 1) // 12; M = (M - 1) % 12 + 1
    return f"{Y:04d}-{M:02d}-{min(D, calendar.monthrange(Y, M)[1]):02d}"
def tod(s): return re.sub(r"\s+", "", re.sub("<[^>]+>", "", s))
def mcap_yen(s):
    s = s.replace(",", ""); v = 0.0
    m = re.search(r"([\d.]+)兆", s); v += float(m.group(1)) * 1e4 if m else 0
    m = re.search(r"([\d.]+)億", s); v += float(m.group(1)) if m else 0
    m = re.search(r"([\d.]+)万", s); v += float(m.group(1)) / 1e4 if m else 0
    return v if v else None
def irbank_rows(c):
    d = H / "data/irbank" / c; rows = {}
    if not d.exists(): return rows
    for f in d.glob("20*.html"):
        t = re.sub(r"<script.*?</script>", " ", f.read_text("utf8"), flags=re.S); year = None
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, flags=re.S):
            cs = [tod(x) for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, flags=re.S)]
            if cs and re.fullmatch(r"20\d\d", cs[0]): year = cs[0]; continue
            if len(cs) >= 8 and year and re.fullmatch(r"\d\d/\d\d", cs[0]):
                try: rows[f"{year}-{cs[0][:2]}-{cs[0][3:]}"] = (float(cs[4].replace(",", "")), mcap_yen(cs[7]))
                except ValueError: pass
    return rows
def irbank_divs(c):
    # 年度ごとに「実績」行(無ければ最後の行)。分割調整列/合計 の比で調整。権利落ちは各期末月の末日と近似。
    f = H / "data/irbank" / c / "dividend.html"
    if not f.exists(): return None
    t = re.sub(r"<script.*?</script>", " ", f.read_text("utf8"), flags=re.S)
    tbs = re.findall(r"<table.*?</table>", t, flags=re.S)
    if not tbs: return []
    tb = tbs[0]
    head = [tod(x) for x in re.findall(r"<th[^>]*>(.*?)</th>", tb, flags=re.S)]
    per = [h for h in head if h in ("1Q", "中間", "3Q", "期末")]
    byfy = {}; fy = None
    for m in re.finditer(r"(\d{4})年<br>(\d{1,2})月|<span class=\"co_\w+\">(予想|修正|実績)</span></td>(.*?)</tr>", tb, flags=re.S):
        if m.group(1): fy = (int(m.group(1)), int(m.group(2))); continue
        if not fy: continue
        cs = [tod(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", m.group(4), flags=re.S)]
        kind = m.group(3)
        if fy in byfy and byfy[fy][0] == "実績": continue
        byfy[fy] = (kind, cs)
    out = []
    def num(x):
        try: return float(x.replace(",", ""))
        except ValueError: return None
    for (Y, M), (kind, cs) in byfy.items():
        if kind != "実績": continue
        vals = [num(x) for x in cs[:len(per)]]
        tot, adj = num(cs[len(per)]), num(cs[len(per) + 1])
        k = adj / tot if tot and adj is not None else 1.0
        back = {"1Q": 9, "中間": 6, "3Q": 3, "期末": 0}
        for p, v in zip(per, vals):
            if v:
                yy, mm = Y, M - back[p]
                if mm <= 0: yy -= 1; mm += 12
                out.append([f"{yy:04d}-{mm:02d}-{calendar.monthrange(yy, mm)[1] - 2:02d}", v * k])
    return sorted(out)
def last_le(bars, d):
    ds = [b[0] for b in bars]; i = bisect.bisect_right(ds, d) - 1
    return bars[i] if i >= 0 else None
def longest_zero_after(bars, s):
    run = best = 0
    for b in bars:
        if b[0] <= s: continue
        run = run + 1 if b[2] == 0 else 0; best = max(best, run)
    return best
KIND = json.load(open(H / "data/dead_kind.json", encoding="utf8")) if (H / "data/dead_kind.json").exists() else {}
stocks = {}; miss = []
for c, info in C.items():
    y = json.load(open(H / f"data/yahoo/{c}.json"))
    live = bool(y["bars"]) and y["bars"][-1][0] >= NOW
    if live:
        ir = irbank_rows(c)
        mc = {}
        for s in STARTS:
            e = E.get(c, {}).get(s)
            if not e: continue
            # 起点前1か月に出来高が無ければ未上場扱い(Yahooは上場前を出来高0の偽値で埋めることがある)
            if not any(b[2] > 0 for b in y["bars"] if add(s, 0, -1) < b[0] <= s): continue
            # 起点より前の東証一覧に無く、起点後に60営業日以上の出来高0が続く銘柄は、別会社のデータ混入とみて除く
            listed_before = any(f"{f[:4]}-{f[4:6]}-{f[6:]}" <= s for f in info["in"] if f[0].isdigit())
            if not listed_before and longest_zero_after(y["bars"], s) >= 60: continue
            r = ir.get(s) or ir.get(last_le(sorted([[k] for k in ir]), s)[0]) if ir and last_le(sorted([[k] for k in ir]), s) else None
            mc[s] = (r[1], "irbank") if r and r[1] else (e["mcap"], "est")
        stocks[c] = {"live": True, "bars": y["bars"], "divs": y["divs"], "mcap": mc, "name": info["name"]}
    else:
        ir = irbank_rows(c)
        if not ir: miss.append(c); continue
        ks = sorted(ir)
        bars = [[k, ir[k][0]] for k in ks]
        mc = {}
        for s in STARTS:
            p = last_le([[k] for k in ks], s)
            if p and ks[0] <= s and p[0] >= add(s, 0, -1)[:10] and ir[p[0]][1]:
                mc[s] = (ir[p[0]][1], "irbank")
        dv = irbank_divs(c)
        alive = ks[-1] >= "2026-12-11"   # Yahooに無い/欠けているだけで今も上場している銘柄
        stocks[c] = {"live": alive, "bars": bars, "divs": (dv or []) if (MODE == "final" or alive) else [], "divs_missing": dv is None, "mcap": mc, "name": info["name"], "last": ks[-1],
                     "kind": KIND.get(c, {}).get("kind")}
res = {"miss": miss, "table": []}
for s in STARTS:
    for band, ok in (("100億円未満", lambda m: m < 100), ("500億円以上", lambda m: m >= 500)):
        U = [c for c, st in stocks.items() if s in st["mcap"] and ok(st["mcap"][s][0])]
        row = {"start": s, "band": band, "n": len(U),
               "n_dead_by_now": sum(1 for c in U if not stocks[c]["live"]),
               "n_est": sum(1 for c in U if stocks[c]["mcap"][s][1] == "est")}
        cols = [(nm, add(s, yy, mm)) for nm, yy, mm in HZ if add(s, yy, mm) <= "2026-12-20" and (MODE == "final" or nm != "半年後")] + [("今(2026-12-18)", NOW)]
        for nm, h in cols:
            h = min(h, NOW); mults = []; pr_only = []; dead_by = 0
            for c in U:
                st = stocks[c]; b0 = last_le(st["bars"], s)
                if not b0 or b0[1] <= 0: continue
                hb = last_le(st["bars"], h)
                end = hb[0]
                if not st["live"] and st["last"] < h: dead_by += 1
                dv = sum(v for d, v in st["divs"] if s < d <= end)
                pe = hb[1]
                if MODE == "tob0" and not st["live"] and st["last"] < h and st["kind"] != "TOB": pe = 0.0
                mults.append((pe + dv) / b0[1]); pr_only.append(pe / b0[1])
            row[nm] = {"date": h, "mult": statistics.mean(mults), "mult_price_only": statistics.mean(pr_only),
                       "median": statistics.median(mults), "up_ratio": sum(m > 1 for m in mults) / len(mults),
                       "dead_by": dead_by, "n": len(mults)}
        res["table"].append(row)
json.dump(res, open(H / f"result_{MODE}.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
for r in res["table"]:
    print(r["start"], r["band"], "n=", r["n"], "廃止", r["n_dead_by_now"], "推計時価総額", r["n_est"])
    for k, v in r.items():
        if isinstance(v, dict): print("   ", k, v["date"], f"{v['mult']:.3f}倍 (株価のみ {v['mult_price_only']:.3f} 中央値 {v['median']:.3f} 上昇割合 {v['up_ratio']:.0%} 廃止 {v['dead_by']})")
print("IRBANKにも無い廃止銘柄:", len(miss))
