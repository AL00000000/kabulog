"""2営業日連続で「引けストップ安」になった銘柄の、翌営業日の値動きを集計する。

- 株価は Yahoo Finance の日足(分割・併合のみ遡って調整済み、配当は未調整)。
  分割履歴から未調整株価を復元し、前日終値(当日の単位に換算)を基準値段とみなして
  現行の東証制限値幅表でストップ安値段を計算し、終値がそれに一致する日をストップ安とする。
- 売買不成立(出来高0)の日は Yahoo では前日終値の横ばいになる。
  翌日の値動きが「前日のストップ安気配値段」を基準にするとストップ安に一致する場合に限り、
  その出来高0の日をストップ安気配(売買不成立)とみなす。
"""
import json, pathlib, statistics, datetime as dt, sys, collections

CACHE = pathlib.Path(__file__).parent / "cache"
JST = dt.timezone(dt.timedelta(hours=9))

TABLE = [(100, 30), (200, 50), (500, 80), (700, 100), (1000, 150), (1500, 300), (2000, 400),
         (3000, 500), (5000, 700), (7000, 1000), (10000, 1500), (15000, 3000), (20000, 4000),
         (30000, 5000), (50000, 7000), (70000, 10000), (100000, 15000), (150000, 30000),
         (200000, 40000), (300000, 50000), (500000, 70000), (700000, 100000), (1000000, 150000),
         (1500000, 300000), (2000000, 400000), (3000000, 500000), (5000000, 700000),
         (7000000, 1000000), (10000000, 1500000), (15000000, 3000000), (20000000, 4000000),
         (30000000, 5000000), (50000000, 7000000)]


# 2009-12以前の値幅表(arrowhead稼働=2010-01-04で現行表に変わった)。JPXの旧規則は未確認で、
# 「終値=安値かつ大幅下落」の日の下げ幅を価格帯ごとに数えて最頻値から復元したもの
OLD = [(100, 30), (200, 50), (500, 80), (1000, 100), (1500, 200), (2000, 300), (3000, 400),
       (5000, 500), (10000, 1000), (20000, 2000), (30000, 3000), (50000, 4000), (100000, 10000),
       (150000, 20000), (200000, 30000), (300000, 40000), (500000, 50000), (1000000, 100000),
       (1500000, 200000), (2000000, 300000), (3000000, 400000), (5000000, 500000)]
SWITCH = dt.date(2010, 1, 4)
CUR_DATE = [None]


def limit(base):
    if CUR_DATE[0] is not None and CUR_DATE[0] < SWITCH:
        for b, w in OLD:
            if base < b:
                return w
        return 1000000
    for b, w in TABLE:
        if base < b:
            return w
    return 10000000


import math

# 呼値の単位(一般銘柄)。2014年以降の表と以前の表の両方を候補にする
TICKS_NEW = [(3000, 1), (5000, 5), (30000, 10), (50000, 50), (300000, 100), (500000, 500), (3000000, 1000),
             (5000000, 5000), (30000000, 10000), (50000000, 50000)]
TICKS_OLD = [(2000, 1), (3000, 5), (30000, 10), (50000, 50), (300000, 100), (3000000, 1000), (30000000, 10000)]


def _tick(p, table, last):
    for b, t in table:
        if p <= b:
            return t
    return last


def stop_prices(base, sign, m=1):
    """ストップ値段の候補。値幅の端が呼値に乗らないときは外側の呼値に切り上げ(切り下げ)られる"""
    sp = base + sign * limit(base) * m
    out = {sp}
    for t in {_tick(sp, TICKS_NEW, 100000), _tick(sp, TICKS_OLD, 100000)}:
        out.add(math.ceil(sp / t - 1e-9) * t if sign > 0 else math.floor(sp / t + 1e-9) * t)
    return out


def tol(base):
    return max(0.51, base * 0.0004)


def load(code):
    x = json.loads((CACHE / f"{code}.json").read_text())
    if not x.get("t"):
        return None
    splits = []
    for s in x.get("splits", {}).values():
        d = dt.datetime.fromtimestamp(s["date"], JST).date()
        splits.append((d, s["numerator"] / s["denominator"]))
    rows = []
    for i, t in enumerate(x["t"]):
        c = x["c"][i]
        if c is None or x["l"][i] is None:
            continue
        d = dt.datetime.fromtimestamp(t, JST).date()
        rows.append([d, x["o"][i], x["h"][i], x["l"][i], c, x["v"][i] or 0])
    # 同一日付の重複を除く(後勝ち)
    ded = {}
    for r in rows:
        ded[r[0]] = r
    rows = [ded[k] for k in sorted(ded)]
    for r in rows:
        f = 1.0
        for sd, ratio in splits:
            if sd > r[0]:
                f *= ratio
        r.append(f)  # r[6] = 未調整への倍率
    return rows


def classify(rows, sign=-1):
    """各日の状態と「実質終値」(未調整単位)を返す。
    st: 'S'=引けストップ安(約定あり) / 'K'=ストップ安気配のまま売買不成立(推定) / None
    ref: その日の終値。K の日はストップ安気配値段(=翌日の基準値段)
    sign=-1 でストップ安、+1 でストップ高(K はストップ高買い気配のまま売買不成立)
    """
    n = len(rows)
    st = [None] * n
    ref = [None] * n
    ref[0] = rows[0][4] * rows[0][6]

    def only_stop(j):
        """値幅拡大の条件: 売買不成立か、ストップ値段だけで約定した(ストップ配分のみの)日"""
        r = rows[j]
        return st[j] == "K" or (st[j] == "S" and r[2] == r[3] == r[4])

    i = 1
    while i < n:
        d, o, h, l, c, v, f = rows[i]
        CUR_DATE[0] = d
        # 前日の実質終値を当日の単位に換算したものが基準値段
        base = ref[i - 1] * (f / rows[i - 1][6])
        if v > 0:
            rc, rl, rh = c * f, l * f, h * f
            mults = [1]
            if i >= 2 and only_stop(i - 1) and only_stop(i - 2):
                mults = [1, 2, 4]  # 連続ストップ後の値幅拡大(2020-08以降4倍、以前は2倍)
            for m in mults:
                at_edge = rc <= rl + tol(base) if sign < 0 else rc >= rh - tol(base)
                if at_edge and any(abs(rc - sp) <= tol(base) for sp in stop_prices(base, sign, m)):
                    st[i] = "S"
                    break
            ref[i] = rc
            i += 1
            continue
        # 出来高0の日が続く区間 i..k-1 と、その後の最初の約定日 k
        k = i
        while k < n and rows[k][5] == 0:
            k += 1
        chain = []
        q = base
        for j in range(i, k):
            q = q + sign * limit(q)
            chain.append(q)
        ok = False
        if k < n and rows[k][1]:
            ko = rows[k][1] * f  # 寄り値を区間初日(i)の単位に換算
            ok = ko <= chain[-1] + tol(chain[-1]) if sign < 0 else ko >= chain[-1] - tol(chain[-1])
        for idx, j in enumerate(range(i, k)):
            if ok:
                st[j] = "K"
                ref[j] = chain[idx] * (rows[j][6] / f)
            else:
                ref[j] = base * (rows[j][6] / f)
        i = k
    return st, ref

def calendar(codes):
    """Yahoo は祝日も出来高0の横ばい行で埋めるので、全銘柄の出来高から立会日を決める"""
    tot = collections.Counter()
    pos = collections.Counter()
    for code in codes:
        rows = load(code)
        if not rows:
            continue
        for r in rows:
            tot[r[0]] += 1
            if r[5] > 0:
                pos[r[0]] += 1
    cal = {d for d in tot if pos[d] >= 0.3 * tot[d] and pos[d] >= 30}
    drop = sorted(d for d in tot if d not in cal)
    print("trading days", len(cal), "dropped", len(drop), "e.g.", [str(x) for x in drop[-8:]])
    return cal


def main():
    events = []
    val = collections.defaultdict(set)  # 検証用: 日付→ストップ安(S)銘柄
    days_total = 0
    codes = sorted(p.stem for p in CACHE.glob("*.json"))
    cal = calendar(codes)
    for code in codes:
        rows = load(code)
        if rows:
            rows = [r for r in rows if r[0] in cal]
        if not rows or len(rows) < 3:
            continue
        days_total += len(rows)
        st, ref = classify(rows)
        for i, s in enumerate(st):
            if s:
                val[str(rows[i][0])].add((code, s))
        n = len(rows)
        for i in range(1, n):
            if not (st[i] and st[i - 1]) or (i >= 2 and st[i - 2]):
                continue  # 連続の「2日目」だけを事象にする(3連続以上でも1件)
            run = 2
            j = i + 1
            while j < n and st[j]:
                run += 1
                j += 1
            fi = rows[i][6]
            ev = {"code": code, "d1": str(rows[i - 1][0]), "d2": str(rows[i][0]),
                  "s1": st[i - 1], "s2": st[i], "run": run, "price2": round(ref[i], 1)}
            if i + 1 < n:
                nx = rows[i + 1]
                r2 = ref[i]
                ev.update(d3=str(nx[0]), gap_days=(nx[0] - rows[i][0]).days, v3=nx[5], s3=st[i + 1])
                if nx[5] > 0:
                    ev["cc"] = (nx[4] * fi / r2 - 1) * 100
                    ev["oc"] = (nx[1] * fi / r2 - 1) * 100 if nx[1] else None
                    ev["hc"] = (nx[2] * fi / r2 - 1) * 100
                    ev["lc"] = (nx[3] * fi / r2 - 1) * 100
                else:
                    # 3日目も売買不成立: 気配値段の変化だけ分かる(推定できない場合は横ばい扱いになる)
                    ev["cc"] = (ref[i + 1] * (fi / nx[6]) / r2 - 1) * 100
                    ev["notrade3"] = True
            events.append(ev)
    out = pathlib.Path(__file__).parent
    (out / "events.json").write_text(json.dumps(events, ensure_ascii=False, indent=0))
    (out / "detected.json").write_text(json.dumps({str(k): sorted(v) for k, v in val.items()}))
    print("stocks", len(codes), "bars", days_total, "events", len(events))


if __name__ == "__main__":
    main()
