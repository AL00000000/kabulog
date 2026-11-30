# 時価総額500億円以上の銘柄に限った暦年ごとの騰落率ランキング。
# 時価総額 = 分割調整済み終値 × その日時点の発行済株式数(Yahoo、多くは2023年3月期末より前は取れる最古の値)。配当は含まない。
import ast, bisect, json, math, statistics as st, sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).parent
KS = HERE.parent / "kensho_size/data"
SRC = (HERE.parent / "fetch_period.py").read_text(encoding="utf8")
ns = {"math": math}
for node in ast.parse(SRC).body:
    if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in ("JUMP", "FACTORS", "SPIKE_DAYS"):
        exec(compile(ast.Module([node], []), "x", "exec"), ns)
    if isinstance(node, ast.FunctionDef) and node.name in ("_factor", "fix_jumps"):
        exec(compile(ast.Module([node], []), "x", "exec"), ns)
fix_jumps = ns["fix_jumps"]

U = json.loads((KS / "universe.json").read_text(encoding="utf8"))
SH = json.loads((KS / "shares.json").read_text(encoding="utf8"))
SH.update({c: v for c, v in json.loads((HERE / "data/shares_now.json").read_text(encoding="utf8")).items() if v})
TH = 500  # 億円
B = {}
for c in U:
    f = HERE / "data/bars" / f"{c}.json"
    if f.exists() and SH.get(c):
        b = json.loads(f.read_text(encoding="utf8"))
        if b:
            B[c] = [(x[0], x[4]) for x in fix_jumps(b)]
NOW = "2026-11-30"  # 株探の株式数を取り直した日
FIX = []


def share_series(c):
    """Yahooの発行済株式数(分割調整済み、2021年頃〜)+株探の現在値。Yahoo側が直近の分割に
    追いついていない場合(株探との比が整数比)はYahoo側を比率で直す。"""
    f = HERE / "data/shares_hist" / f"{c}.json"
    y = [tuple(x) for x in json.loads(f.read_text(encoding="utf8"))] if f.exists() else []
    y = [x for x in y if x[1] > 0 and x[0] < NOW]
    if y:
        r = SH[c] / y[-1][1]
        if r > 1.8 or r < 0.55:
            fac = min(ns["FACTORS"], key=lambda q: abs(math.log(max(r, 1 / r) / q)))
            if abs(math.log(max(r, 1 / r) / fac)) < 0.12:
                fac = fac if r > 1 else 1 / fac
                FIX.append((c, round(r, 2), fac))
                y = [(d, v * fac) for d, v in y]
    return y + [(NOW, SH[c])]


def shares_at(ser, d):
    i = bisect.bisect_right(ser, (d, float("inf"))) - 1
    return ser[max(i, 0)][1]


ALL = sorted({x[0] for b in B.values() for x in b})
IDX = {d: i for i, d in enumerate(ALL)}
LAST = ALL[-1]
S = {c: share_series(c) for c in B}
print("split-fixed", len(FIX), FIX[:30])
YEARS = list(range(2002, int(LAST[:4]) + 1))


def last_trading(y):
    return ALL[bisect.bisect_right(ALL, f"{y}-12-31") - 1]


def year_rows(y):
    d0, d1 = last_trading(y - 1), last_trading(y) if y < int(LAST[:4]) else LAST
    i0 = IDX[d0]
    out, raw = [], []
    for c, b in B.items():
        ds = [x[0] for x in b]
        j1 = bisect.bisect_right(ds, d1) - 1
        if j1 < 0 or IDX[b[j1][0]] < IDX[d1] - 5:  # 年末に売買なし(停止・データ欠け)
            continue
        j0 = bisect.bisect_right(ds, d0) - 1
        ser = S[c]
        # 時価総額で絞らない場合の起点(前年末の終値、年内上場なら上場日の終値)
        jr = j0 if j0 >= 0 and IDX[b[j0][0]] >= i0 - 5 else j0 + 1
        if jr < j1:
            raw.append(dict(c=c, name=U[c]["name"], mkt=U[c]["mkt"], sd=b[jr][0], ret=round((b[j1][1] / b[jr][1] - 1) * 100, 1),
                            cap0=round(b[jr][1] * shares_at(ser, b[jr][0]) / 1e8),
                            capmax=round(max(b[j][1] * shares_at(ser, b[j][0]) / 1e8 for j in range(jr, j1 + 1)))))
        y0 = (b[jr][0], round(b[jr][1] * shares_at(ser, b[jr][0]) / 1e8), round((b[j1][1] / b[jr][1] - 1) * 100, 1)) if jr < j1 else None
        start = None
        if j0 >= 0 and IDX[b[j0][0]] >= i0 - 5 and b[j0][1] * shares_at(ser, b[j0][0]) / 1e8 >= TH:
            start = (b[j0][0], b[j0][1], "年初")
            mode = "start"
        else:
            for j in range(max(j0 + 1, 0), j1):
                if b[j][1] * shares_at(ser, b[j][0]) / 1e8 >= TH:
                    start = (b[j][0], b[j][1], ("上場日" if j == 0 else "上場後に到達") if j0 < 0 else "途中で到達")
                    mode = "cross"
                    break
        if not start:
            continue
        e = b[j1][1]
        out.append(dict(c=c, name=U[c]["name"], mkt=U[c]["mkt"], mode=mode, how=start[2], sd=start[0], ed=b[j1][0],
                        ret=round((e / start[1] - 1) * 100, 1), cap0=round(start[1] * shares_at(ser, start[0]) / 1e8), cap1=round(e * shares_at(ser, b[j1][0]) / 1e8),
                        y0=y0 if mode == "cross" else None,
                        now=round((b[-1][1] / e - 1) * 100, 1) if IDX[b[-1][0]] >= IDX[LAST] - 5 and b[j1][0] < b[-1][0] else None))
    out.sort(key=lambda r: -r["ret"])
    raw.sort(key=lambda r: -r["ret"])
    inc = {r["c"]: r["mode"] for r in out}
    for r in raw[:50]:
        r["in"] = inc.get(r["c"])  # None=時価総額で除外 / start / cross
    return d0, d1, out, raw[:50], len(raw)


def summ(rs):
    r = [x["ret"] for x in rs]
    return dict(n=len(r), med=round(st.median(r), 1) if r else None, mean=round(st.mean(r), 1) if r else None,
                up=round(sum(x > 0 for x in r) / len(r) * 100) if r else None)


if __name__ == "__main__":
    res = []
    for y in YEARS:
        d0, d1, rs, raw30, nraw = year_rows(y)
        st_ = [r for r in rs if r["mode"] == "start"]
        res.append(dict(year=y, d0=d0, d1=d1, all=summ(rs), start=summ(st_), rows=rs, raw30=raw30, nraw=nraw))
        print(y, d0, d1, len(rs), len(st_), [(r["name"], r["ret"], r["how"]) for r in rs[:3]], "excl", sum(r["in"] is None for r in raw30[:30]), sum(r["in"] != "start" for r in raw30[:30]))
    caps = [b[-1][1] * SH[c] / 1e8 for c, b in B.items() if IDX[b[-1][0]] >= IDX[LAST] - 5]
    cur = dict(n=len(caps), ge=sum(x >= TH for x in caps), lt=sum(x < TH for x in caps), nodata=len(U) - len(B))
    print("current", cur)
    (HERE / "data/result.json").write_text(json.dumps(dict(last=LAST, n_stocks=len(B), cur=cur, years=res), ensure_ascii=False), encoding="utf8")
