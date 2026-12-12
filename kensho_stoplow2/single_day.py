"""ストップ安・ストップ高になった「1日目」(前日はストップでない日)の、翌日とその後の値動き。

- 起点は1日目の実質終値(売買不成立なら気配値段)
- 翌日: 1営業日後の終値 / その後: 40・120・245営業日後(約2か月・半年・1年)の終値
- 比較対象: 同じ期間の全銘柄・全営業日の同じ日数の騰落率(5日おきに抽出)
出力: single_events.json, single_summary.json
"""
import json, pathlib, statistics as S, collections, random
import analyze as a

HERE = pathlib.Path(__file__).parent
H = {"next": 1, "m2": 40, "m6": 120, "y1": 245}


BAD = {}


def bad_prefix(rows):
    """値幅制限のもとでは起きない1日の動き(2.5倍超・0.4倍未満)= 分割の調整漏れなどのデータ不良の累積数"""
    p = [0]
    for j in range(1, len(rows)):
        r = rows[j][4] / rows[j - 1][4] if rows[j - 1][4] else 1
        p.append(p[-1] + (1 if r > 2.5 or r < 0.4 else 0))
    return p


def fwd(rows, ref, i, k):
    """i日目の実質終値から k 営業日後の終値までの騰落率(%)。途中にデータ不良があれば None"""
    j = i + k
    if j >= len(rows):
        return None
    bp = BAD.get(id(rows))
    if bp is not None and bp[j] - bp[i] > 0:
        return None
    fi = rows[i][6]
    # j日目が売買不成立なら ref(気配値段)を使う
    pj = ref[j] * (fi / rows[j][6]) if rows[j][5] == 0 and ref[j] else rows[j][4] * fi
    return (pj / ref[i] - 1) * 100


def main():
    codes = sorted(p.stem for p in a.CACHE.glob("*.json"))
    cal = a.calendar(codes)
    events = {"low": [], "high": []}
    base = collections.defaultdict(list)  # (期間, 指標) -> 比較対象の騰落率
    rnd = random.Random(0)
    for code in codes:
        rows = a.load(code)
        if rows:
            rows = [r for r in rows if r[0] in cal]
        if not rows or len(rows) < 3:
            continue
        BAD.clear()
        BAD[id(rows)] = bad_prefix(rows)
        for key, sign in (("low", -1), ("high", 1)):
            st, ref = a.classify(rows, sign)
            n = len(rows)
            for i in range(1, n):
                if not st[i] or st[i - 1]:
                    continue
                run = 1
                while i + run < n and st[i + run]:
                    run += 1
                ev = {"code": code, "d": str(rows[i][0]), "s": st[i], "run": run, "price": round(ref[i], 1)}
                for h, k in H.items():
                    ev[h] = fwd(rows, ref, i, k)
                if i + 1 < n and rows[i + 1][5] > 0 and rows[i + 1][1]:
                    ev["open"] = (rows[i + 1][1] * rows[i][6] / ref[i] - 1) * 100
                events[key].append(ev)
        # 比較対象: 5日おきに全日を抽出(起点はその日の終値)
        plain = [r[4] * r[6] for r in rows]
        for i in range(1 + rnd.randrange(5), len(rows), 5):
            if rows[i][5] == 0:
                continue
            per = "2024+" if str(rows[i][0]) >= "2024" else "all"
            for h, k in H.items():
                x = fwd(rows, plain, i, k)
                if x is not None:
                    base[("all", h)].append(x)
                    if per == "2024+":
                        base[("2024+", h)].append(x)
    (HERE / "single_events.json").write_text(json.dumps(events))
    summ = {f"{p}|{h}": {"n": len(v), "med": S.median(v), "mean": S.mean(v),
                         "up": sum(x > 0 for x in v) / len(v)} for (p, h), v in base.items() if v}
    (HERE / "single_base.json").write_text(json.dumps(summ, indent=1))
    print({k: len(v) for k, v in events.items()})


if __name__ == "__main__":
    main()
