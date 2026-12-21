# 今も上場している銘柄の、各起点の時価総額(推計=Yahoo終値×株式数)
import json, bisect
from pathlib import Path
H = Path(__file__).parent
C = json.load(open(H / "data/codes.json", encoding="utf8"))
STARTS = ["2021-12-20", "2022-12-20", "2023-12-20", "2024-12-20"]
def px(bars, d):
    ds = [b[0] for b in bars]; i = bisect.bisect_right(ds, d) - 1
    return bars[i] if i >= 0 else None
out = {}
for c in C:
    y = json.load(open(H / f"data/yahoo/{c}.json"))
    b = y["bars"]
    if not b or b[-1][0] < "2026-12-18": continue
    sh = json.load(open(H / f"data/shares/{c}.json"))
    r = {}
    for s in STARTS:
        p = px(b, s)
        if not p or b[0][0] > s or p[0] < s[:8] + "01" and False: continue
        if b[0][0] > s: continue
        if not sh: r[s] = None; continue
        prev = [v for d, v in sh if d <= s]
        n = prev[-1] if prev else sh[0][1]
        r[s] = {"close": p[1], "date": p[0], "mcap": p[1] * n / 1e8, "shares_from": (sh[[d for d, v in sh].index([d for d, v in sh if d <= s][-1])][0] if prev else sh[0][0])}
    out[c] = r
json.dump(out, open(H / "data/est_mcap.json", "w"), ensure_ascii=False)
for s in STARTS:
    v = [r[s]["mcap"] for r in out.values() if r.get(s)]
    none = sum(1 for r in out.values() if s in r and r[s] is None)
    print(s, len(v), "株式数なし", none, "<100:", sum(x < 100 for x in v), ">=500:", sum(x >= 500 for x in v),
          "境界(60-170):", sum(60 <= x < 170 for x in v), "境界(300-850):", sum(300 <= x < 850 for x in v))
