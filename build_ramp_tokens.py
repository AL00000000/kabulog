"""Ramp AI Index のトークン(AI API)の会社別シェアと単価を取り、docs/data_miru/ramp.json に書く。

取得元: https://ramp.com/data/ai-index (Ramp AI Token Spend Management の集計。米国の Ramp 利用企業)
- ページの HTML に埋め込まれた dataVersion を読み、
  /data/ai-index/token-data/tokenVolumes?version=... (週次・会社別のトークン支出/量の指数)
  /data/ai-index/token-data/tokenPrices?version=...  (日次・100万トークンあたりの実効単価)
  を取る(ページの「Token spend / Token volume / Token prices」のグラフが読んでいるもの)。
- シェアは週ごとに 会社の指数 ÷ 全社の指数の合計。ページの表の「Share of token spend」と一致する
  (2026-12-18週の Anthropic 56.5% / OpenAI 38.8% で確認)。
build_miru.py の最後から呼ばれる(毎朝 9:30)。
"""
import datetime
import json
import re
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

OUT = Path(__file__).parent / "docs" / "data_miru" / "ramp.json"
PAGE = "https://ramp.com/data/ai-index"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"}
MAKERS = ["anthropic", "openai", "google", "xai"]   # これ以外は「その他」にまとめる
LABEL = {"anthropic": "Anthropic", "openai": "OpenAI", "google": "Google", "xai": "xAI", "other": "その他"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8")


def main():
    html = get(PAGE)
    m = re.search(r'dataVersion\\?":\\?"([A-Za-z0-9_-]+)', html)
    if not m:
        raise SystemExit("dataVersion が見つからない(ページの作りが変わった)")
    ver = m.group(1)
    vol = json.loads(get(f"{PAGE}/token-data/tokenVolumes?version={ver}"))
    prices = json.loads(get(f"{PAGE}/token-data/tokenPrices?version={ver}"))

    share = {}
    for metric in ("token_spend", "token_volume"):
        by_week = defaultdict(lambda: defaultdict(float))
        for r in vol:
            if r.get("period_grain") != "weekly" or r.get("dimension_type") != "maker" or r.get("metric_key") != metric:
                continue
            k = r["series_key"].lower()
            by_week[r["period_end"]][k if k in MAKERS else "other"] += float(r["metric_value"] or 0)
        weeks = sorted(w for w in by_week if sum(by_week[w].values()) > 0)
        share[metric] = {"d": weeks, "s": {k: [round(by_week[w].get(k, 0) / sum(by_week[w].values()) * 100, 2) for w in weeks]
                                          for k in MAKERS + ["other"]}}

    pr = defaultdict(dict)
    for r in prices:
        if r.get("token_type") == "all_tokens" and r.get("price_per_million") is not None:
            pr[r["series_key"]][r["usage_date"]] = round(float(r["price_per_million"]), 4)
    days = sorted(set().union(*[set(v) for v in pr.values()])) if pr else []
    price = {"d": days, "s": {k: [pr[k].get(d) for d in days] for k in ("blend", "openai", "anthropic") if k in pr}}

    if not share["token_spend"]["d"]:
        raise SystemExit("週次データが空")
    out = {"updated": share["token_spend"]["d"][-1], "price_updated": days[-1] if days else None,
           "fetched": datetime.datetime.now().isoformat(timespec="seconds"), "version": ver,
           "labels": LABEL, "share": share, "price": price}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    last = {k: share["token_spend"]["s"][k][-1] for k in MAKERS}
    print(f"data_miru/ramp.json: {len(share['token_spend']['d'])}週・最新 {out['updated']} 支出シェア {last}", flush=True)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
