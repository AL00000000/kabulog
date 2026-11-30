# 「時価総額が小さいまま上がった株は行ってこいになりやすい」仮説の検証。
# イベント = 終値が60営業日前の終値から+50%以上になった最初の日(同じ銘柄は以後250営業日は数えない)。
# イベント日の時価総額で帯に分け、その後 60/125/250 営業日の値動きを比べる。
# 時価総額・日足・株式数の作り方は kensho_yearly/analyze.py をそのまま使う
# (株式数は多くが2023年3月期末から。それより前は最古値で代用 → 過去の時価総額は概算)。
import bisect, json, statistics as st, sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "kensho_yearly"))
import analyze as A  # noqa: E402  B, S, U, IDX, ALL, shares_at を読む

LOOK, GAP = 60, 250
HOR = [60, 125, 250]
RISE = 0.5
BANDS = [(0, 100), (100, 300), (300, 500), (500, 1000), (1000, 3000), (3000, 1e12)]
BL = ["100億未満", "100〜300億", "300〜500億", "500〜1000億", "1000〜3000億", "3000億以上"]
LAST_EV = A.ALL[-1 - GAP]


def band(cap):
    for i, (lo, hi) in enumerate(BANDS):
        if lo <= cap < hi:
            return i


def contiguous(b, j0, j1, n):
    return A.IDX[b[j1][0]] - A.IDX[b[j0][0]] <= n + 10


events, control = [], []
for c, b in A.B.items():
    ser = A.S[c]
    cl = [x[1] for x in b]
    vol = None
    j = LOOK
    while j < len(b) - 1:
        if b[j][0] > LAST_EV:
            break
        if cl[j - LOOK] > 0 and cl[j] / cl[j - LOOK] - 1 >= RISE and contiguous(b, j - LOOK, j, LOOK):
            cap = cl[j] * A.shares_at(ser, b[j][0]) / 1e8
            base, p0 = cl[j - LOOK], cl[j]
            ev = dict(c=c, d=b[j][0], cap=round(cap), band=band(cap), rise=round(p0 / base - 1, 3), mkt=A.U[c]["mkt"])
            for h in HOR:
                k = j + h
                if k < len(b) and contiguous(b, j, k, h):
                    p = cl[k]
                    ev[f"r{h}"] = p / p0 - 1                      # イベント日からの騰落率
                    ev[f"keep{h}"] = (p - base) / (p0 - base)     # 上昇分の維持率(1=維持, 0=元の水準)
                    ev[f"max{h}"] = max(cl[j + 1:k + 1]) / p0 - 1  # 期間中の最高値
                    ev[f"cap{h}"] = p * A.shares_at(ser, b[k][0]) / 1e8
            events.append(ev)
            j += GAP
            continue
        j += 1
    # 対照群: 毎月末(20営業日おき)の全銘柄。同じ帯の「上がっていない株も含む普通の1年」
    for j in range(LOOK, len(b) - GAP, 20):
        if b[j][0] > LAST_EV or not contiguous(b, j, j + GAP, GAP):
            continue
        cap = cl[j] * A.shares_at(ser, b[j][0]) / 1e8
        control.append((b[j][0][:4], band(cap), cl[j + GAP] / cl[j] - 1))

print("events", len(events), "control", len(control))
(HERE / "data/events.json").write_text(json.dumps(events, ensure_ascii=False), encoding="utf8")


def pct(xs, f):
    return round(sum(map(f, xs)) / len(xs) * 100, 1) if xs else None


def med(xs):
    return round(st.median(xs) * 100, 1) if xs else None


def summarize(evs, ctl):
    rows = []
    for i, name in enumerate(BL):
        e = [x for x in evs if x["band"] == i and "r250" in x]
        cc = [r for (_, bb, r) in ctl if bb == i]
        rows.append(dict(band=name, n=len(e),
                         rise_med=med([x["rise"] for x in e]),
                         r60=med([x["r60"] for x in e]), r125=med([x["r125"] for x in e]), r250=med([x["r250"] for x in e]),
                         keep250=round(st.median([x["keep250"] for x in e]), 2) if e else None,
                         roundtrip=pct(e, lambda x: x["keep250"] <= 0.2),   # 上昇分の8割以上を失った
                         hold=pct(e, lambda x: x["r250"] >= 0),             # 1年後もイベント日以上
                         up50=pct(e, lambda x: x["r250"] >= 0.5),           # 1年後にさらに+50%
                         ctl_n=len(cc), ctl_r250=med(cc), ctl_up=pct(cc, lambda r: r >= 0)))
    return rows


def by_period(lo, hi):
    return summarize([x for x in events if lo <= x["d"][:4] <= hi], [x for x in control if lo <= x[0] <= hi])


PERIODS = [("全期間", "2001", "2025"), ("2001〜2012", "2001", "2012"), ("2013〜2019", "2013", "2019"), ("2020〜2025", "2020", "2025")]
out = dict(last_event=LAST_EV, data_last=A.ALL[-1], n_stocks=len(A.B), periods={})
for name, lo, hi in PERIODS:
    out["periods"][name] = by_period(lo, hi)

# 上昇幅をそろえる(+50〜100% / +100%以上)
out["by_rise"] = {}
for name, lo, hi in [("+50〜100%", 0.5, 1.0), ("+100%以上", 1.0, 99)]:
    out["by_rise"][name] = summarize([x for x in events if lo <= x["rise"] < hi], control)

# 本人の言い方「500億に到達しなかった」で条件を付けると循環になることを示す参考集計
e = [x for x in events if x["band"] in (0, 1, 2) and "r250" in x]
reach = [x for x in e if max(x["cap"] * (1 + x["max250"]), 0) >= 500]
out["reach500"] = dict(n=len(e), reached=len(reach),
                       r250_reached=med([x["r250"] for x in reach]),
                       r250_not=med([x["r250"] for x in e if x not in reach]))

(HERE / "data/result.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf8")
for k, v in out["periods"].items():
    print("==", k)
    for r in v:
        print(r)
for k, v in out["by_rise"].items():
    print("== rise", k)
    for r in v:
        print(r)
print(out["reach500"])

# --- 対照群との差(同じ年・同じ帯の「普通の1年」の中央値を引く)と、月単位のクラスタ・ブートストラップ ---
import random
from collections import defaultdict
cm = defaultdict(list)
for y, bb, r in control:
    cm[(y, bb)].append(r)
cmed = {k: st.median(v) for k, v in cm.items()}
for x in events:
    if "r250" in x:
        x["ex250"] = x["r250"] - cmed[(x["d"][:4], x["band"])]
        x["ex60"] = x["r60"] - cmed[(x["d"][:4], x["band"])] * 60 / 250


def boot(evs, key, n=2000, seed=1):
    """同じ月のイベントはまとめて引く(相場全体の動きで同時に上下するため、1件ずつ引くと幅が狭く出すぎる)"""
    g = defaultdict(list)
    for x in evs:
        g[x["d"][:7]].append(x[key])
    ms = list(g.values())
    rnd = random.Random(seed)
    vals = []
    for _ in range(n):
        s = [v for m in (rnd.choice(ms) for _ in ms) for v in m]
        vals.append(st.median(s))
    vals.sort()
    return round(st.median([v for m in ms for v in m]) * 100, 1), round(vals[int(n * .025)] * 100, 1), round(vals[int(n * .975)] * 100, 1)


out["excess"] = {}
for name, lo, hi in PERIODS:
    rows = []
    for i, bn in enumerate(BL):
        e = [x for x in events if x["band"] == i and "ex250" in x and lo <= x["d"][:4] <= hi]
        rows.append(dict(band=bn, n=len(e), ex250=boot(e, "ex250"), ex60=boot(e, "ex60"), r60=boot(e, "r60")))
    out["excess"][name] = rows
    print("== excess", name)
    for r in rows:
        print(r)
(HERE / "data/result.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf8")
(HERE / "data/events.json").write_text(json.dumps(events, ensure_ascii=False), encoding="utf8")
