# -*- coding: utf-8 -*-
"""テーマ指数用に、銘柄ごとの事業構成比(売上%)と海外売上比率を取る。

取得元は Yahoo!ファイナンスの企業情報ページの【連結事業】(四季報の事業構成)。
原文は cache_theme/profile.json (git管理外) にだけ置き、公開側には計算後の比率だけを出す。
引数: 銘柄コード…(省略時は theme_index.csv の全銘柄)。--max-age 日数(既定80)より新しければ取り直さない。
--limit N: 古い順に N 銘柄だけ取り、エラーが出たらその日はやめる(毎営業日の定時実行用。約2か月で一巡)。
"""
import argparse, csv, html, json, re, sys, time, unicodedata, urllib.request
from datetime import date
from pathlib import Path

BASE = Path(__file__).parent
CACHE = BASE / "cache_theme" / "profile.json"
CSV = BASE / "theme_index.csv"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")


def fetch(code):
    req = urllib.request.Request(f"https://finance.yahoo.co.jp/quote/{code}.T/profile", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        t = r.read().decode("utf-8", "replace")
    t = re.sub(r"(?s)<(script|style).*?</\1>", " ", t)
    t = unicodedata.normalize("NFKC", html.unescape(re.sub(r"<[^>]+>", " ", t)))
    t = re.sub(r"\s+", " ", t)
    f = re.search(r"【特色】\s*(.*?)\s*(?:連結事業|単独事業|企業情報)", t)
    b = re.search(r"【(?:連結|単独)事業】\s*(.*?)\s*企業情報", t)
    return {"d": date.today().isoformat(), "f": f.group(1) if f else "", "b": b.group(1) if b else ""}


def parse(b):
    """'SPE80(25)、GA9(6)【海外】86(2026.3)' → ([(名前, 80), ...], 海外%, 決算期)"""
    fy = re.search(r"\((\d{4}\.\d{1,2})\)", b)
    ov = re.search(r"【海外】\s*(\d+)", b)
    body = re.split(r"【(?:海外|輸出)】|\(\d{4}\.\d{1,2}\)", b)[0]
    seg = [(m.group(1).strip(), int(m.group(2)))
           for m in re.finditer(r"([^、,]+?)\s*(\d+)\s*(?:\(-?\d+\))?\s*(?:、|,|$)", body)]
    return seg, int(ov.group(1)) if ov else None, fy.group(1) if fy else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("codes", nargs="*")
    ap.add_argument("--max-age", type=int, default=80)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    codes = a.codes or sorted({r["コード"] for r in csv.DictReader(CSV.open(encoding="utf-8-sig"))
                              if r["区分"] != "*" or r["国内"] == "1"})      # 会社全体=100 の銘柄は取る必要がない
    c = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    CACHE.parent.mkdir(exist_ok=True)
    if a.limit:
        old = [x for x in codes if x not in c or (date.today() - date.fromisoformat(c[x]["d"])).days >= a.max_age]
        codes = sorted(old, key=lambda x: c.get(x, {}).get("d", ""))[:a.limit]
    ng, rest = [], 0
    for code in dict.fromkeys(codes):
        r = c.get(code)
        if r and r["b"] and (date.today() - date.fromisoformat(r["d"])).days < a.max_age:
            continue
        try:
            n = fetch(code)
            if n["b"] or not r:
                c[code] = n
            if not n["b"]:
                ng.append(code)
            rest = 0
        except Exception as e:                              # noqa: BLE001
            # 連続で取ると約100件で500を返し始める(2026-12-22に実測)。長く休み、続くなら打ち切る
            ng.append(f"{code}:{e}")
            if a.limit:
                break
            rest += 1
            if rest >= 4:
                print("エラーが続くので打ち切り", flush=True)
                break
            time.sleep(900)
        CACHE.write_text(json.dumps(c, ensure_ascii=False, indent=0), encoding="utf-8")
        time.sleep(8)
    print(f"profile {len(c)}銘柄 / 事業構成が取れなかった銘柄 {len(ng)}: {ng}")


if __name__ == "__main__":
    main()
