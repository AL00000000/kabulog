import json, pathlib, statistics as S, collections, glob, os, sys

sys.stdout.reconfigure(encoding="utf-8")
HERE = pathlib.Path(__file__).parent
ev = json.loads((HERE / "single_events.json").read_text())
base = json.loads((HERE / "single_base.json").read_text())


def st(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    xs.sort()
    k = len(xs) // 10
    return {"n": len(xs), "med": S.median(xs), "mean": S.mean(xs), "up": sum(x > 0 for x in xs) / len(xs),
            "trim": S.mean(xs[k:len(xs) - k]) if len(xs) >= 10 else None,
            "q25": xs[len(xs) // 4], "q75": xs[len(xs) * 3 // 4]}


def show(label, s):
    if not s:
        print(f"  {label}: n=0"); return
    print(f"  {label}: n={s['n']:6d} 中央値 {s['med']:+7.2f}% 平均 {s['mean']:+7.2f}% 上昇 {s['up']:.0%} "
          f"上下10%除く平均 {s['trim'] if s['trim'] is None else round(s['trim'], 2)} 25-75% [{s['q25']:+.1f}, {s['q75']:+.1f}]")


# --- 検証: Stop-takayasu(株探のストップ高・安一覧の日次保存)と照合。1日目同士で比べる ---
src = r"C:\Users\yt\OneDrive\ドキュメント\VSCodeFolder\Stop-takayasu\docs\data"
have = {p.stem for p in (HERE / "cache").glob("*.json")}
for key, grp in (("low", "stop_low"), ("high", "stop_high")):
    mine_all = collections.defaultdict(set)
    for e in ev[key]:
        mine_all[e["d"]].add(e["code"])
    prev = None
    tp = fn = fp = 0
    miss = []
    for f in sorted(glob.glob(os.path.join(src, "2026-*.json"))):
        x = json.load(open(f, encoding="utf-8"))
        d = x["date"]
        truth = {s["code"] for s in x["stocks"] if s["group"] == grp and s["status"] in ("S", "ｹ")} & have
        if prev is not None and d <= "2026-11-30":
            first = truth - prev
            mine = mine_all.get(d, set())
            tp += len(first & mine); fn += len(first - mine); fp += len(mine - truth)
            miss += [(d, c) for c in first - mine][:3]
        prev = truth
    print(f"[検証 {key}] 1日目: 一致 {tp} 見逃し {fn} 余分 {fp}  見逃し例 {miss[:6]}")
cnt = {k: collections.Counter(e["d"] for e in v) for k, v in ev.items()}
for key, name in (("low", "ストップ安"), ("high", "ストップ高")):
    print(f"\n===== {name}になった1日目(前日はストップでない) =====")
    E = ev[key]
    for per, f in (("全期間", lambda e: True), ("2024年以降", lambda e: e["d"] >= "2024")):
        sub = [e for e in E if f(e)]
        print(f"[{per}] 件数 {len(sub)}")
        show("翌日 終値", st([e["next"] for e in sub]))
        show("翌日 始値", st([e.get("open") for e in sub if e["next"] is not None]))
        show("翌日 終値・1日だけで止まった(結果論)", st([e["next"] for e in sub if e["run"] == 1]))
        big = {d for d, k in cnt[key].items() if k >= 20}
        show("翌日 終値・同日20件以上の日を除く", st([e["next"] for e in sub if e["d"] not in big]))
        if key == "high":
            for h, lab in (("m2", "2か月後(40営業日)"), ("m6", "半年後(120営業日)"), ("y1", "1年後(245営業日)")):
                show(lab, st([e[h] for e in sub]))
        pk = "2024+" if per != "全期間" else "all"
        for h in ("next", "m2", "m6", "y1"):
            b = base.get(f"{pk}|{h}")
            if b:
                print(f"    比較対象(全銘柄・全日) {h}: 中央値 {b['med']:+.2f}% 平均 {b['mean']:+.2f}% 上昇 {b['up']:.0%} n={b['n']}")
    print("  年別件数", sorted(collections.Counter(e["d"][:4] for e in E).items()))
    print("  同日集中", cnt[key].most_common(5))
