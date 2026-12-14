"""仮説: 2連続ストップ高の翌日は始値がその日の高値に、2連続ストップ安の翌日は始値がその日の安値になりやすいか。
比較対象は全銘柄の通常の日(5日おきに抽出)と、それを事象と同じ値幅(高値/安値-1)の分布に重みづけしたもの。
1日中同じ値段(高値=安値)の日は始値が高値でも安値でもあるので、主集計から外して件数だけ出す。
出力: open_extreme.json"""
import bisect, collections, json, pathlib, random, statistics as S
import analyze as a

HERE = pathlib.Path(__file__).parent
EDGES = [1, 2, 3, 5, 7, 10, 13, 16, 20, 25, 30, 40]  # 値幅(%)の区切り
EPS = 1e-4


def feat(o, h, l, c):
    """始値を基準にした (高値まで%, 安値まで%, 値幅の中での位置 0=安値 1=高値, 値幅%, 終値まで%)"""
    if h / l - 1 < EPS:
        return None
    return ((h / o - 1) * 100, (l / o - 1) * 100, (o - l) / (h - l), (h / l - 1) * 100, (c / o - 1) * 100)


def wmedian(p):
    p = sorted(p)
    t, acc = sum(w for _, w in p), 0
    for x, w in p:
        acc += w
        if acc >= t / 2:
            return x


def stat(fs, ws=None):
    ws = ws or [1] * len(fs)
    t = sum(ws)
    share = lambda f: sum(w for x, w in zip(fs, ws) if f(x)) / t
    avg = lambda i: sum(x[i] * w for x, w in zip(fs, ws)) / t
    med = lambda i: wmedian([(x[i], w) for x, w in zip(fs, ws)])
    return {"n": len(fs), "eq_high": share(lambda x: x[0] < EPS * 100), "eq_low": share(lambda x: x[1] > -EPS * 100),
            "near_high": share(lambda x: x[0] <= 1), "near_low": share(lambda x: x[1] >= -1),
            "up_med": med(0), "up_mean": avg(0), "dn_med": med(1), "dn_mean": avg(1),
            "pos_med": med(2), "pos_mean": avg(2), "range_med": med(3)}


def main():
    codes = sorted(p.stem for p in a.CACHE.glob("*.json"))
    cal = a.calendar(codes)
    rnd = random.Random(0)
    want = {}
    for key, f in (("high", "double_high.json"), ("low", "events.json")):
        for e in json.loads((HERE / f).read_text()):
            if e.get("d3") or key == "low" and e.get("d3"):
                want.setdefault(e["code"], {})[(key, e["d3"])] = e
    rec = {"high": [], "low": []}
    base = collections.defaultdict(list)
    skip = collections.Counter()
    for code in codes:
        rows = a.load(code)
        if not rows:
            continue
        rows = [r for r in rows if r[0] in cal]
        by = {str(r[0]): r for r in rows}
        for (key, d3), e in want.get(code, {}).items():
            r = by[d3]
            if r[5] <= 0 or not r[1]:
                skip[key, "売買不成立"] += 1
                continue
            o, h, l, c = r[1:5]
            if o > h * 1.0005 or o < l * 0.9995:
                skip[key, "四本値の矛盾"] += 1
                continue
            f = feat(o, h, l, c)
            rec[key].append({"code": code, "d2": e["d2"], "d3": d3, "f": f, "oc": e.get("oc"), "flat": f is None,
                             "ohlc": [round(x * r[6], 2) for x in (o, h, l, c)]})
        for i in range(rnd.randrange(5), len(rows), 5):
            r = rows[i]
            if r[5] <= 0 or not r[1] or not r[3] or r[1] > r[2] * 1.0005 or r[1] < r[3] * 0.9995:
                continue
            f = feat(*r[1:5])
            for p in ("all", "2024+") if str(r[0]) >= "2024" else ("all",):
                base[p, "flat" if f is None else "ok"].append(f)
    out = {"skip": {f"{k[0]}|{k[1]}": v for k, v in skip.items()}}
    b = lambda f: bisect.bisect(EDGES, f[3])
    for p in ("all", "2024+"):
        B = base[p, "ok"]
        out[f"{p}|base"] = stat(B)
        bc = collections.Counter(map(b, B))
        for key in ("high", "low"):
            E = [e for e in rec[key] if p == "all" or e["d2"] >= "2024"]
            F = [e["f"] for e in E if not e["flat"]]
            s = stat(F)
            s["flat"] = len(E) - len(F)
            out[f"{p}|{key}"] = s
            ec = collections.Counter(map(b, F))
            w = {k: ec[k] / bc[k] for k in bc}
            out[f"{p}|{key}|matched"] = stat(B, [w[b(x)] for x in B])
            for nm, t in (("gapup", lambda x: x > EPS), ("gapdn", lambda x: x < -EPS), ("flatopen", lambda x: abs(x) <= EPS)):
                G = [e["f"] for e in E if not e["flat"] and t(e["oc"])]
                if G:
                    out[f"{p}|{key}|{nm}"] = stat(G)
    (HERE / "open_extreme.json").write_text(json.dumps(out, indent=1))
    (HERE / "open_extreme_events.json").write_text(json.dumps(rec))
    for k, v in out.items():
        print(k, {x: round(y, 3) for x, y in v.items()})


if __name__ == "__main__":
    main()
