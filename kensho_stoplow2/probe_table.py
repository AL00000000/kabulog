"""時代別に「終値=安値で大きく下げた日」の下げ幅を価格帯別に数え、当時の制限値幅を実データから推定する"""
import collections, pathlib, sys
import analyze as a

codes = sorted(p.stem for p in a.CACHE.glob("*.json"))
cal = a.calendar(codes)
eras = [("2000", "2006"), ("2007", "2011"), ("2012", "2016"), ("2017", "2026")]
cnt = {e: collections.defaultdict(collections.Counter) for e in eras}
match = {e: [0, 0] for e in eras}
for code in codes:
    rows = a.load(code)
    if not rows:
        continue
    rows = [r for r in rows if r[0] in cal]
    for i in range(1, len(rows)):
        d, o, h, l, c, v, f = rows[i]
        if v == 0 or rows[i - 1][5] == 0:
            continue
        pc = rows[i - 1][4] * f
        rc, rl = c * f, l * f
        if pc <= 0 or abs(rc - rl) > a.tol(pc) or rc > pc * 0.88:
            continue
        y = str(d.year)
        e = next(x for x in eras if x[0] <= y <= x[1])
        lim = a.limit(pc)
        drop = round(pc - rc)
        bracket = next((b for b, w in a.TABLE if pc < b), 10**9)
        cnt[e][bracket][drop] += 1
        match[e][1] += 1
        if abs(drop - lim) <= a.tol(pc):
            match[e][0] += 1
for e in eras:
    m, t = match[e]
    print(e, f"終値=安値かつ-12%超の日 {t}件、現行表と一致 {m}件 ({m / max(t,1):.0%})")
    for b in sorted(cnt[e]):
        if b > 20000:
            continue
        top = cnt[e][b].most_common(4)
        print("   ", b, "未満: 現行", a.limit(b - 1), "/ 多い下げ幅", top)
