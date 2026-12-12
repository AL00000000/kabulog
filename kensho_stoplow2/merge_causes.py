"""causes_self.tsv(開示・株探ニュースから Claude が判定)と causes_agent.tsv(ウェブ調査)を統合して causes.json を作る。
番号は直近3年(2023-12-12以降)の事象を1日目の日付順に並べた連番(digest.py と同じ)。"""
import csv, json, pathlib, statistics as S, collections, sys
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
HERE = pathlib.Path(__file__).parent
nm = dict(pd.read_excel(HERE.parent / "cache_jpx" / "data_j_latest.xls", dtype=str)[["コード", "銘柄名"]].values)
ru = json.loads((HERE / "runup.json").read_text())
ev = sorted([e for e in json.loads((HERE / "events.json").read_text()) if e["d1"] >= "2023-12-12"], key=lambda e: e["d1"])
c = {}
for f in ("causes_self.tsv", "causes_agent.tsv"):  # agent が後勝ち
    for r in csv.DictReader(open(HERE / f, encoding="utf-8"), delimiter="\t"):
        c[int(r["no"])] = r
out = []
for k, e in enumerate(ev, 1):
    r = c.get(k)
    if not r:
        print("missing", k, e["code"], e["d1"])
        continue
    out.append({"no": k, "code": e["code"], "name": nm.get(e["code"], ""), "d1": e["d1"], "d2": e["d2"],
                "run": e["run"], "next": round(e["cc"], 2) if "cc" in e else None,
                "r20": ru[f'{e["code"]}_{e["d1"]}']["r20"],
                "cat": r["cat"], "cause": r["cause"], "basis": r["basis"], "conf": r["conf"], "url": r.get("url", "")})
(HERE / "causes.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
g = collections.defaultdict(list)
for o in out:
    g[o["cat"]].append(o["next"])
print(len(out), "events")
for cat, xs in sorted(g.items(), key=lambda x: -len(x[1])):
    print(f"{cat}\t{len(xs)}\t中央値 {S.median(xs):+.1f}%\t平均 {S.mean(xs):+.1f}%")
