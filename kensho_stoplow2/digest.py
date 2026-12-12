"""直近3年の各事象について、前後の適時開示と株探ニュースの見出しを並べた確認用テキストを作る"""
import json, datetime as dt, pathlib, sys
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
HERE = pathlib.Path(__file__).parent
nm = dict(pd.read_excel(HERE.parent / "cache_jpx" / "data_j_latest.xls", dtype=str)[["コード", "銘柄名"]].values)
td = json.loads((HERE / "tdnet_recent.json").read_text(encoding="utf-8"))
kn = {}
p = HERE / "news_recent.json"
if p.exists():
    for r in json.loads(p.read_text(encoding="utf-8")):
        kn[(r["code"], r["d1"])] = r["items"]
ru = json.loads((HERE / "runup.json").read_text())
ev = sorted([e for e in json.loads((HERE / "events.json").read_text()) if e["d1"] >= "2023-12-12"], key=lambda e: e["d1"])
for k, e in enumerate(ev, 1):
    d1 = dt.date.fromisoformat(e["d1"])
    lo = str(d1 - dt.timedelta(days=10))
    hi = e["d2"] + " 15:00"
    print(f"#{k} {e['code']} {nm.get(e['code'], '')} {e['d1']}→{e['d2']} {e['run']}連 翌日{e.get('cc', 0):+.1f}% 直前20日{ru[e['code']+'_'+e['d1']]['r20']:+.0f}% 60日{ru[e['code']+'_'+e['d1']]['r60']:+.0f}%")
    for x in [x for x in td.get(e["code"], []) if lo <= x[0] <= hi][-7:]:
        print("   開示", x[0][:16], x[1][:80])
    for x in [x for x in kn.get((e["code"], e["d1"]), []) if x[1] != "開示"][:6]:
        print("   株探", x[0], x[2][:80])
