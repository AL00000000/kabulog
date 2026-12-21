# 2020-12 / 2023-01 / 2025-01 / 最新 の東証一覧から内国株(PRO Market除く)のコードを和集合で集める
import json, pandas as pd
from pathlib import Path
R = Path(__file__).resolve().parent.parent
FILES = ["pbr_growth/jpx_hist/data_j_20201220.xls", "pbr_growth/jpx_hist/data_j_20230106.xls",
         "pbr_growth/jpx_hist/data_j_20250109.xls", "cache_jpx/data_j_latest.xls"]
out = {}
for f in FILES:
    d = pd.read_excel(R / f)
    for r in d.to_dict("records"):
        m = str(r["市場・商品区分"])
        if "内国" not in m or "PRO" in m: continue
        c = str(r["コード"]).strip()
        out.setdefault(c, {"name": str(r["銘柄名"]).strip(), "in": []})["in"].append(f[-12:-4])
json.dump(out, open(Path(__file__).parent / "data/codes.json", "w", encoding="utf8"), ensure_ascii=False)
print(len(out))
