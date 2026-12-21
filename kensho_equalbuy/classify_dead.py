# 上場廃止銘柄を「TOB(株価がTOB価格に張り付いて終わる)」と「それ以外」に分ける(仮の答え用)
# 判定: ①2024年以降のTOB一覧(kensho_tob/targets.json)にある ②最後の20営業日の終値が最終値±1.5%に収まる(張り付き)
import json, re, sys
from pathlib import Path
H = Path(__file__).parent
sys.path.insert(0, str(H))
C = json.load(open(H / "data/codes.json", encoding="utf8"))
T = {t["code"]: t for t in json.load(open(H.parent / "kensho_tob/targets.json", encoding="utf8"))}
def rows(c):
    f = H / "data/irbank" / c / "2026-12-18.html"
    if not f.exists() or f.stat().st_size == 0: return None
    t = re.sub(r"<script.*?</script>", " ", f.read_text("utf8"), flags=re.S); out = []; year = None
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, flags=re.S):
        cs = [re.sub(r"\s+", "", re.sub("<[^>]+>", "", x)) for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, flags=re.S)]
        if cs and re.fullmatch(r"20\d\d", cs[0]): year = cs[0]; continue
        if len(cs) >= 8 and year and re.fullmatch(r"\d\d/\d\d", cs[0]):
            try: out.append((f"{year}-{cs[0][:2]}-{cs[0][3:]}", float(cs[4].replace(",", ""))))
            except ValueError: pass
    return sorted(out)
res = {}
for c in C:
    y = json.load(open(H / f"data/yahoo/{c}.json"))["bars"]
    if y and y[-1][0] >= "2026-12-18": continue
    r = rows(c)
    if not r: res[c] = {"kind": "データ無し"}; continue
    last = r[-1]; tail = [p for d, p in r[-20:]]
    pinned = all(abs(p / last[1] - 1) <= 0.015 for p in tail) and len(tail) >= 10
    kind = "TOB" if (c in T or pinned) else "その他"
    res[c] = {"kind": kind, "last_date": last[0], "last": last[1], "in_tob_list": c in T, "pinned": pinned, "name": C[c]["name"]}
json.dump(res, open(H / "data/dead_kind.json", "w", encoding="utf8"), ensure_ascii=False, indent=0)
from collections import Counter
print(Counter(v["kind"] for v in res.values()))
print(Counter((v.get("in_tob_list"), v.get("pinned")) for v in res.values() if v["kind"] != "データ無し"))
