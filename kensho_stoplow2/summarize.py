import json, pathlib, statistics as S, collections

here = pathlib.Path(__file__).parent
ev = json.loads((here / "events.json").read_text())


def stat(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return "n=0"
    up = sum(x > 0 for x in xs); dn = sum(x < 0 for x in xs)
    return (f"n={len(xs):4d}  中央値 {S.median(xs):+7.2f}%  平均 {S.mean(xs):+7.2f}%  "
            f"上昇{up} 下落{dn} 変わらず{len(xs)-up-dn}")


has = [e for e in ev if "cc" in e]
print("事象数", len(ev), "翌日データあり", len(has), "翌日データなし(上場廃止・直近)", len(ev) - len(has))
print("期間", min(e["d2"] for e in ev), "〜", max(e["d2"] for e in ev))
print()
print("【翌日 終値 vs 2日目終値(前日比)】", stat([e["cc"] for e in has]))
print("【翌日 始値 vs 2日目終値】      ", stat([e.get("oc") for e in has]))
print("【翌日 高値 vs 2日目終値】      ", stat([e.get("hc") for e in has]))
print("【翌日 安値 vs 2日目終値】      ", stat([e.get("lc") for e in has]))
print()
print("翌日も売買不成立", sum(1 for e in has if e.get("notrade3")))
print("翌日もストップ安(3連続以上)", sum(1 for e in has if e.get("s3")))
print("2日目の状態", collections.Counter(e["s1"] + e["s2"] for e in ev))
print()
print("年代別(前日比)")
for a, b in [("2000", "2005"), ("2006", "2010"), ("2011", "2015"), ("2016", "2020"), ("2021", "2027")]:
    print(f"  {a}-{b[:4]}", stat([e["cc"] for e in has if a <= e["d2"][:4] <= b]))
print("株価帯別(2日目の株価)")
for lo, hi in [(0, 300), (300, 1000), (1000, 3000), (3000, 1e12)]:
    print(f"  {lo}-{hi}", stat([e["cc"] for e in has if lo <= e["price2"] < hi]))
print("約定ありの2連続(SS)のみ", stat([e["cc"] for e in has if e["s1"] + e["s2"] == "SS"]))
xs = sorted(e["cc"] for e in has)
k = len(xs) // 10
print("上下10%を除いた平均", f"{S.mean(xs[k:len(xs)-k]):+.2f}%")
print("分位点", [round(xs[int(len(xs) * q)], 2) for q in (0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95)])
print("年別件数", sorted(collections.Counter(e["d2"][:4] for e in ev).items()))
