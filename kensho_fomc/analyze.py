"""FOMC直前の株価の動きを、市場が事前に織り込んだ利上げ/利下げ確率別に集計する。

事前の確率の作り方:
  MP1(発表30分の窓での金利先物の変化=予想外の幅) を実際の変更幅から引くと、発表直前の予想変更幅になる。
  予想変更幅を25bp刻みで挟む2つの結果(例: 0bp と +25bp)のうち、高い方になる確率 = 端数/25bp。
  例: 予想 +23.5bp → 「据え置きか+25bpか」で +25bp の確率 94%。
出力: data/results.json
"""
import datetime as dt
import html
import json
import math
import re
import statistics as st
from pathlib import Path

import openpyxl

BASE = Path(__file__).parent
RAW = BASE / "data" / "raw"


def rate_changes():
    """FRBの変更履歴 → {実施日: 変更幅bp}。上限下限のある期間は上限の動き。"""
    num = lambda x: float(re.findall(r"\d+(?:\.\d+)?", x)[0]) if re.search(r"\d", x) else 0.0
    ch = {}
    for f in ["om.html", "oma.html"]:
        s = (RAW / f).read_text(encoding="utf-8", errors="replace")
        year = None
        for m in re.finditer(r"<h4[^>]*>\s*(\d{4})\s*</h4>|<tr[^>]*>(.*?)</tr>", s, re.S):
            if m.group(1):
                year = int(m.group(1)); continue
            cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip()
                     for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", m.group(2), re.S)]
            if not year or len(cells) < 4 or cells[0] == "Date":
                continue
            d = dt.datetime.strptime(f"{cells[0].rstrip('*').strip()} {year}", "%B %d %Y").date()
            ch.setdefault(d, num(cells[1]) - num(cells[2]))
    return ch


def series(name, tz):
    r = json.loads((RAW / name).read_text())["chart"]["result"][0]
    out = {}
    for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]):
        if c:
            out[(dt.datetime.fromtimestamp(t, dt.timezone.utc) + dt.timedelta(hours=tz)).date()] = c
    ds = sorted(out)
    return ds, [out[d] for d in ds]


def last_le(ds, d):
    lo, hi = 0, len(ds) - 1
    if ds[0] > d:
        return None
    while lo < hi:
        m = (lo + hi + 1) // 2
        if ds[m] <= d: lo = m
        else: hi = m - 1
    return lo


def ret(S, i, j):
    return (S[1][j] / S[1][i] - 1) * 100


def corr(a, b):
    ma, mb = st.mean(a), st.mean(b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(
        sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))


def binom_le(k, n, p):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def main():
    ch = rate_changes()
    SP, NK = series("GSPC.json", -4), series("N225.json", 9)
    wb = openpyxl.load_workbook(RAW / "USMPD.xlsx", read_only=True, data_only=True)
    rows = list(wb["Statements"].iter_rows(values_only=True))
    ev = []
    for r in rows[1:]:
        x = dict(zip(rows[0], r))
        if x["Date"] is None or x["Unscheduled"] or x["MP1"] is None:
            continue                               # 臨時会合は事前に織り込まれないので除く
        d = x["Date"].date()
        a = sum(v for k, v in ch.items() if d <= k <= d + dt.timedelta(days=3))   # 実施日は会合の翌日のことがある
        s = x["MP1"] * 100
        e = a - s
        k = math.floor(e / 25 + 1e-9)
        p = e / 25 - k
        i = last_le(SP[0], d)
        if i is None or SP[0][i] != d or i < 6 or i + 1 >= len(SP[0]):
            continue
        o = dict(d=d.isoformat(), a=a, s=round(s, 2), e=round(e, 2), p=p, lo=25 * k, hi=25 * (k + 1),
                 sp30=x["SP500"], pre5=ret(SP, i - 6, i - 1), pre1=ret(SP, i - 2, i - 1),
                 day=ret(SP, i - 1, i), post=ret(SP, i, i + 1))
        j = last_le(NK[0], d)                     # 日本は発表当日の引けが発表前
        if j and j >= 5 and j + 1 < len(NK[0]):
            o["nk_pre5"], o["nk_react"] = ret(NK, j - 5, j), ret(NK, j, j + 1)
        o["cert"] = max(p, 1 - p)
        hi_side = a >= o["hi"] - 1e-9
        o["hit"] = (p >= 0.5) == hi_side
        ev.append(o)

    def stats(sub):
        if not sub:
            return {"n": 0}
        g = lambda k: [e[k] for e in sub if k in e]
        up = lambda v: sum(x > 0 for x in v) / len(v) * 100
        out = {"n": len(sub)}
        for k in ["pre5", "pre1", "day", "post", "nk_pre5", "nk_react"]:
            v = g(k)
            if v:
                out[k] = {"mean": st.mean(v), "median": st.median(v), "up": up(v)}
        return out

    base5 = [ret(SP, i - 5, i) for i in range(5, len(SP[0])) if SP[0][i].year >= 1994]
    base1 = [ret(SP, i - 1, i) for i in range(1, len(SP[0])) if SP[0][i].year >= 1994]
    z = [(e["s"], e["sp30"]) for e in ev if e["sp30"] is not None]
    prem = {"corr": corr(*zip(*z)), "n": len(z), "groups": []}
    for lab, f in [("予想より利下げ寄り(-5bp以上)", lambda s: s <= -5), ("予想より利上げ寄り(+5bp以上)", lambda s: s >= 5),
                   ("ほぼ予想通り(±2bp以内)", lambda s: abs(s) <= 2)]:
        v = [b for a, b in z if f(a)]
        prem["groups"].append({"label": lab, "n": len(v), "mean": st.mean(v), "up": sum(x > 0 for x in v) / len(v) * 100})

    calib = []
    for a, b in [(0.95, 1.01), (0.9, 0.95), (0.8, 0.9), (0.7, 0.8), (0.5, 0.7)]:
        s = [e for e in ev if a <= e["cert"] < b]
        calib.append({"lo": a, "hi": min(b, 1), "n": len(s), "hit": sum(e["hit"] for e in s),
                      "avgp": st.mean(e["cert"] for e in s) * 100})
    top = [e for e in ev if e["cert"] >= 0.9]

    hk = [e for e in ev if e["lo"] == 0 and e["hi"] == 25]
    ct = [e for e in ev if e["lo"] == -25 and e["hi"] == 0]
    bins = [(0, .1), (.1, .5), (.5, .8), (.8, .9), (.9, 1.01)]
    hike_bins = [{"lo": a, "hi": min(b, 1), **stats([e for e in hk if a <= e["p"] < b])} for a, b in bins]
    cut_bins = [{"lo": a, "hi": min(b, 1), **stats([e for e in ct if a <= 1 - e["p"] < b])} for a, b in bins]
    hike80 = [e for e in hk if e["p"] >= 0.8]
    k_up = sum(e["day"] > 0 for e in hike80)
    p_up = sum(x > 0 for x in base1) / len(base1)

    out = {
        "range": [ev[0]["d"], ev[-1]["d"]], "n": len(ev),
        "baseline": {"pre5_mean": st.mean(base5), "pre5_up": sum(x > 0 for x in base5) / len(base5) * 100,
                     "day_mean": st.mean(base1), "day_up": p_up * 100},
        "premise": prem,
        "calib": calib, "top": {"n": len(top), "hit": sum(e["hit"] for e in top)},
        "misses80": [e for e in ev if e["cert"] >= 0.8 and not e["hit"]],
        "against": [e for e in hk if e["p"] >= 0.5 and e["a"] <= 0] + [e for e in ct if 1 - e["p"] >= 0.5 and e["a"] >= 0],
        "all": stats(ev),
        "hike_bins": hike_bins, "cut_bins": cut_bins, "n_hike_binary": len(hk), "n_cut_binary": len(ct),
        "hike80": hike80, "hike80_test": {"up": k_up, "n": len(hike80), "p_value": binom_le(k_up, len(hike80), p_up)},
        "by_surprise": [{"label": lab, **stats([e for e in ev if f(e["s"])])} for lab, f in [
            ("予想より利下げ寄り(-5bp以上)", lambda s: s <= -5), ("予想より利上げ寄り(+5bp以上)", lambda s: s >= 5),
            ("予想通り(±5bp未満)", lambda s: abs(s) < 5)]],
        "corr_pre5_surprise": corr([e["pre5"] for e in ev], [e["s"] for e in ev]),
        "corr_pre5_day": corr([e["pre5"] for e in ev], [e["day"] for e in ev]),
        "eras": [{"label": f"{a}〜{b}年", **stats([e for e in ev if a <= int(e["d"][:4]) <= b])}
                 for a, b in [(1994, 2007), (2008, 2015), (2016, 2026)]],
        "events": ev,
    }
    (BASE / "data" / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("meetings", len(ev), out["range"], "top", out["top"], "hike80", out["hike80_test"])


if __name__ == "__main__":
    main()
