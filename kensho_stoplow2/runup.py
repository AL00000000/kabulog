"""直近3年の各事象について、1日目の前日終値までの20営業日・60営業日の騰落率を出す(急騰後の反落かどうかの判定材料)"""
import json, pathlib, datetime as dt
import analyze as a

HERE = pathlib.Path(__file__).parent
ev = [e for e in json.loads((HERE / "events.json").read_text()) if e["d1"] >= "2023-12-12"]
codes = sorted(p.stem for p in a.CACHE.glob("*.json"))
cal = a.calendar(codes)
out = {}
for e in ev:
    rows = [r for r in a.load(e["code"]) if r[0] in cal]
    idx = next(i for i, r in enumerate(rows) if str(r[0]) == e["d1"])
    pc = rows[idx - 1][4]
    r20 = (pc / rows[max(0, idx - 21)][4] - 1) * 100
    r60 = (pc / rows[max(0, idx - 61)][4] - 1) * 100
    out[f'{e["code"]}_{e["d1"]}'] = {"r20": round(r20, 1), "r60": round(r60, 1), "bars_before": idx}
(HERE / "runup.json").write_text(json.dumps(out, indent=0))
print(len(out))
