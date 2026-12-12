"""直近3年の2連続以上ストップ安の前後10日の適時開示(TDnet)を、やのしん TDnet WebAPI から集める。
出力: tdnet_recent.json  {code: [[日時, 見出し, URL], ...]} (2023-11以降の全開示)"""
import json, time, pathlib, urllib.request

HERE = pathlib.Path(__file__).parent
ev = [e for e in json.loads((HERE / "events.json").read_text()) if e["d1"] >= "2023-12-12"]
out = {}
for c in sorted({e["code"] for e in ev}):
    for i in range(3):
        try:
            with urllib.request.urlopen(f"https://webapi.yanoshin.jp/webapi/tdnet/list/{c}.json?limit=600", timeout=60) as r:
                j = json.load(r)
            break
        except Exception:
            time.sleep(5)
    else:
        print("fail", c)
        continue
    out[c] = [[x["Tdnet"]["pubdate"], x["Tdnet"]["title"], x["Tdnet"].get("document_url", "")]
              for x in j.get("items", []) if x["Tdnet"]["pubdate"] >= "2023-11-01"]
    print(c, len(out[c]), flush=True)
    time.sleep(0.5)
(HERE / "tdnet_recent.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
print("done")
