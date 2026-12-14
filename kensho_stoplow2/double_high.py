"""2連続ストップ高の「2日目」(3連続以上でも1件)の翌日の値動き。出力: double_high.json
数え方は analyze.py の2連続ストップ安と同じ。起点は2日目の実質終値(売買不成立なら気配値段)。
途中にデータ不良(1日2.5倍超・0.4倍未満)を含むものは single_day.py と同じ基準で除く。"""
import json, pathlib
import analyze as a
import single_day as sd

HERE = pathlib.Path(__file__).parent


def main():
    codes = sorted(p.stem for p in a.CACHE.glob("*.json"))
    cal = a.calendar(codes)
    out, bad, pending = [], 0, 0
    for code in codes:
        rows = a.load(code)
        if rows:
            rows = [r for r in rows if r[0] in cal]
        if not rows or len(rows) < 3:
            continue
        sd.BAD.clear()
        bp = sd.bad_prefix(rows)
        st, ref = a.classify(rows, 1)
        n = len(rows)
        for i in range(2, n):
            if not (st[i] and st[i - 1]) or st[i - 2]:
                continue
            if i + 1 >= n:
                pending += 1
                continue
            if bp[i + 1] - bp[i - 2] > 0:
                bad += 1
                continue
            run = 2
            while i + run - 1 < n and st[i + run - 1]:
                run += 1
            nx, f = rows[i + 1], rows[i][6]
            ev = {"code": code, "d1": str(rows[i - 1][0]), "d2": str(rows[i][0]), "d3": str(nx[0]),
                  "s1": st[i - 1], "s2": st[i], "s3": st[i + 1], "run": run, "price2": round(ref[i], 1),
                  "cc": sd.fwd(rows, ref, i, 1)}
            if nx[5] > 0 and nx[1]:
                for k, j in (("oc", 1), ("hc", 2), ("lc", 3)):
                    ev[k] = (nx[j] * f / ref[i] - 1) * 100
            out.append(ev)
    (HERE / "double_high.json").write_text(json.dumps(out, indent=0))
    print("events", len(out), "bad", bad, "pending", pending)


if __name__ == "__main__":
    main()
