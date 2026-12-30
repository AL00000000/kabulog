"""にじなな（タカラトミー「NIJISANJI 7 Colors Card Game」・ANYCOLOR 5032）の落札価格を、
Yahoo!オークションの落札相場（フリマ成約を含む）から集めて、商品ごとの中央値を出す。

使い方（定期タスク「にじなな落札価格」が使う。手順は niji7/README.md）:
  py niji7/fetch.py                 # 取得して判定し、work_niji7/latest.json と画面に一覧を出す（公開データは触らない）
  py niji7/fetch.py --override ID=除外:理由   # Claude が見直した判定を work_niji7/overrides.json に足す（ID=product も可）
  py niji7/fetch.py --commit rep.json  # latest.json（と overrides）で確定し、docs/data_niji7 に1行足す。rep.json は評判の要点

判定のルール（本人の指定・2026-12-30。Claude Duet 側とそろえる）:
  - 直近24時間に終わった成約だけ。出品中の価格・ショップ価格・メルカリは混ぜない
  - 「未開封」と書いていないだけの品は未開封とみなす
  - 外す: シングル、開封済み、プロモなし、デッキのみ、BOXとバラの混在、中身不明
  - 重複は商品名・価格・終了日時で除く
  - 商品ごとに中央値。3件未満は少ないと分かるようにする
以下はAIが決めた細目（本人の指定ではない）:
  - 「2BOX」「3箱」など複数BOXは、1箱あたりの価格に割って1BOXに数える
  - 「1BOX分12パック」のようにBOXに入っていないパックは「バラ」として外す
  - 「テープカット」（カット無しを除く）は箱を開けた品として外す。「訳あり」「ジャンク」も外す
  - 同じキャラのスターターの複数個は1個あたりに割る。4種そろっていない組み合わせは外す
"""
import json
import re
import statistics
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work_niji7"
DATA = ROOT / "docs" / "data_niji7"
JST = timezone(timedelta(hours=9))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}

QUERIES = [
    "虹の幕開け box", "にじさんじ 7colors box", "7colors box -虹の幕開け", "にじなな box -7colors",
    "スターターデッキ 笹木咲", "スターターデッキ 加賀美ハヤト", "スターターデッキ 月ノ美兎", "スターターデッキ 葛葉",
    "にじなな スターター", "にじさんじ スターターデッキ", "nijisanji スターター -にじさんじ",
]
# 商品キー: (表示名, 定価・税込)
PRODUCTS = {
    "sasaki": ("笹木咲", 1650), "kagami": ("加賀美ハヤト", 1650), "mito": ("月ノ美兎", 1650), "kuzuha": ("葛葉", 1650),
    "set4": ("スターター4種セット", 6600), "box": ("ブースター1BOX", 5280), "carton": ("カートン", 63360),
}
CHARS = {"sasaki": ["笹木"], "kagami": ["加賀美"], "mito": ["月ノ美兎", "月の美兎", "美兎"], "kuzuha": ["葛葉"]}
SERIES = ["にじさんじ", "nijisanji", "にじなな", "7colors", "7 colors", "虹の幕開け", "colors ignition", "7カラーズ"]
KANJI_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def norm(s):
    return unicodedata.normalize("NFKC", s).lower()


def get(url):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read().decode("utf-8", errors="ignore")
        except Exception:
            time.sleep(5 * (i + 1))
    return ""


def search(q, since):
    """落札相場を終了日時の新しい順に読み、since より前に来たら止める。"""
    out = []
    for page in range(5):
        url = ("https://auctions.yahoo.co.jp/closedsearch/closedsearch?" +
               urllib.parse.urlencode({"p": q, "n": 100, "b": 1 + 100 * page, "s1": "end", "o1": "d"}))
        h = get(url)
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
        if not m:
            raise RuntimeError(f"落札相場のページを読めない: {q}")
        listing = json.loads(m.group(1))["props"]["pageProps"]["initialState"]["search"]["items"]["listing"]
        items = listing.get("items") or []
        out += items
        time.sleep(2)
        if not items or len(items) < 100 or datetime.fromisoformat(items[-1]["endTime"]) < since:
            break
    return out


def count_of(t, unit_pat):
    """「3BOX」「BOX 3個」「3箱」「box×2」「【4BOXセット】」などから個数を読む。無ければ1。"""
    for k, v in KANJI_NUM.items():
        t = t.replace(k + "箱", f"{v}箱")
    pats = [rf"(\d+)\s*(?:{unit_pat})", rf"(?:{unit_pat})\s*[x×*]\s*(\d+)", rf"(?:{unit_pat})\s*(\d+)\s*(?:個|点|つ|セット)"]
    nums = []
    for p in pats:
        nums += [int(x) for x in re.findall(p, t)]
    nums = [n for n in nums if 0 < n <= 50]
    return max(nums) if nums else 1


def classify(title):
    """(商品キー or None, 個数, 外す理由 or None, 要確認の理由 or None)"""
    t = norm(title)
    if not any(s in t for s in SERIES):
        return None, 1, "別の商品（にじななの名前が無い）", None
    t2 = t.replace("未開封", "").replace("虹の幕開け", "").replace("幕開け", "")
    rules = [
        (r"シングル|psa|bgs|鑑定|\bsr\b|\bur\b|\bsec\b|パラレル|サイン|プロモ\s*\d+\s*枚", "シングル"),
        (r"開封|テープカット(?!\s*(?:無|なし))|開け", "開封済み"),
        (r"プロモ\s*(?:カード|パック)?\s*(?:なし|無し|無|欠品|抜き)|特典\s*(?:なし|無し|無)", "プロモなし"),
        (r"デッキのみ|カードのみ|デッキ\s*(?:だけ)", "デッキのみ"),
        (r"中身不明|サーチ|ジャンク|訳あり|わけあり|抜き取り|欠品", "中身不明・訳あり"),
        (r"まとめ|\d+\s*枚以上|デッキパーツ|パーツ", "まとめ売り（中身が混在）"),
        (r"空箱|空き箱|スリーブ|プレイマット|ストレージ|ローダー|ファイル|ポスター|アクスタ|缶バッジ|ぬいぐるみ|シール|サプライ", "別の商品（グッズ・サプライ）"),
    ]
    for pat, why in rules:
        if re.search(pat, t2):
            return None, 1, why, None
    is_box = bool(re.search(r"box|ボックス|箱|カートン", t))
    is_st = bool(re.search(r"スターター|starter|構築済", t))
    if is_box and is_st:
        return None, 1, "BOXとスターターの混在", None
    if is_box:
        if re.search(r"バラ|[+＋&]\s*\d*\s*パック|\d+\s*パック\s*(?:セット|付|おまけ)|box\s*\d+\s*個?\s*[+＋]|パック\s*\d+\s*(?:個|枚)", t) and not re.search(r"\d+\s*パック入", t):
            # 「4BOX 6パックセット」「1BOX+11パック」= 混在。「1BOX分12パック」は下で
            if re.search(r"(?:1\s*box|box)\s*分", t):
                return None, 1, "バラのパック（BOXに入っていない）", None
            return None, 1, "BOXとバラの混在", None
        if re.search(r"box\s*分|ボックス\s*分", t):
            return None, 1, "バラのパック（BOXに入っていない）", None
        if "カートン" in t:
            n = count_of(t, "カートン")
            if re.search(r"\(?\s*12\s*(?:box|箱)", t) or n >= 1:
                return "carton", n, None, None
        n = count_of(t, "box|ボックス|箱")
        if n == 12:
            return "carton", 1, None, None
        if n == 24:
            return "carton", 2, None, None
        review = "おまけ付き" if "おまけ" in t else None
        return "box", n, None, review
    if is_st and re.search(r"ブースター|\d+\s*パック(?!入)", t):
        return None, 1, "スターターとパックの混在", None
    if is_st:
        chars =[k for k, ws in CHARS.items() if any(w in t for w in ws)]
        if len(chars) == 4 or re.search(r"4\s*種|全\s*種|コンプ|全4|4\s*個\s*セット|4\s*点\s*セット", t):
            n = count_of(t, "セット") if re.search(r"\d+\s*セット", t) and not re.search(r"4\s*(?:種|個|点)\s*セット", t) else 1
            return "set4", n, None, None
        if len(chars) == 1:
            n = count_of(t, "個|点|つ|デッキ")
            return chars[0], n, None, ("おまけ付き" if "おまけ" in t else None)
        if len(chars) == 0:
            return None, 1, None, "スターターだがキャラ名が無い"
        return None, 1, "4種そろっていない組み合わせ", None
    if re.search(r"パック", t):
        return None, 1, "バラのパック", None
    return None, 1, None, "BOXかスターターか分からない"


def load_overrides():
    p = WORK / "overrides.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def build(now=None):
    now = now or datetime.now(JST)
    since = now - timedelta(hours=24)
    seen, keys, rows = set(), set(), []
    for q in QUERIES:
        for it in search(q, since):
            end = datetime.fromisoformat(it["endTime"])
            if not (since <= end <= now) or it.get("isShoppingItem"):
                continue
            aid = it["auctionId"]
            key = (norm(it["title"]).replace(" ", ""), it["price"], it["endTime"])
            if aid in seen or key in keys:
                continue
            seen.add(aid)
            keys.add(key)
            prod, n, excl, review = classify(it["title"])
            rows.append({"id": aid, "title": it["title"], "price": it["price"], "end": it["endTime"],
                         "flea": bool(it.get("isFleamarketItem")), "bids": it.get("bidCount"),
                         "product": prod, "n": n, "exclude": excl, "review": review, "query": q})
    rows.sort(key=lambda r: r["end"], reverse=True)
    return {"at": now.isoformat(timespec="minutes"), "since": since.isoformat(timespec="minutes"), "items": rows}


def apply_overrides(data):
    ov = load_overrides()
    for r in data["items"]:
        o = ov.get(r["id"])
        if not o:
            continue
        if o.startswith("除外"):
            r.update(product=None, exclude=o.split(":", 1)[1] if ":" in o else "目で見て外した", review=None)
        else:
            prod, _, n = o.partition("*")
            r.update(product=prod, n=int(n or 1), exclude=None, review=None)
    return data


def summarize(data):
    cells = {}
    for k, (name, teika) in PRODUCTS.items():
        unit = [r["price"] / r["n"] for r in data["items"] if r["product"] == k and not r["exclude"]]
        if unit:
            med = statistics.median(unit)
            cells[k] = {"median": round(med), "n": len(unit), "diff": round((med / teika - 1) * 100, 1)}
        else:
            cells[k] = {"median": None, "n": 0, "diff": None}
    d = cells["box"]["diff"]
    trend = None if d is None else ("定価より高い傾向" if d >= 5 else "定価割れの傾向" if d <= -5 else "ほぼ定価並み")
    return cells, trend


def show(data):
    cells, trend = summarize(data)
    print(f"期間: {data['since']} 〜 {data['at']}  取得 {len(data['items'])}件（重複除去後）")
    for k, (name, teika) in PRODUCTS.items():
        c = cells[k]
        s = f"{c['diff']:+.1f}%（中央値{c['median']:,}円・{c['n']}件）" if c["n"] else "0件"
        print(f"  {name}: {s}{' ※3件未満' if 0 < c['n'] < 3 else ''}")
    print(f"  1BOXの判定: {trend or '成約なし'}")
    print("\n[数えた品]")
    for r in data["items"]:
        if r["product"] and not r["exclude"]:
            flag = f"  ★要確認:{r['review']}" if r["review"] else ""
            print(f"  {r['id']} {r['end'][5:16]} {r['price']:>7,}円 {PRODUCTS[r['product']][0]}×{r['n']}  {r['title'][:60]}{flag}")
    print("\n[要確認（数えていない）]")
    for r in data["items"]:
        if not r["product"] and not r["exclude"]:
            print(f"  {r['id']} {r['end'][5:16]} {r['price']:>7,}円 {r['review']}  {r['title'][:70]}")
    print("\n[外した品]")
    for r in data["items"]:
        if r["exclude"]:
            print(f"  {r['id']} {r['end'][5:16]} {r['price']:>7,}円 {r['exclude']}  {r['title'][:60]}")


def commit(rep_path):
    """latest.json と overrides で確定し、docs/data_niji7/log.json の先頭に1行足す。"""
    sys.path.insert(0, str(ROOT / "bs_check"))
    import market
    data = apply_overrides(json.loads((WORK / "latest.json").read_text(encoding="utf-8")))
    cells, trend = summarize(data)
    rep = json.loads(Path(rep_path).read_text(encoding="utf-8"))
    run_id = data["at"][:16].replace("-", "").replace("T", "-").replace(":", "")
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "runs").mkdir(exist_ok=True)
    keep = ["id", "title", "price", "end", "flea", "product", "n", "exclude"]
    (DATA / "runs" / f"{run_id}.json").write_text(json.dumps(
        {"at": data["at"], "since": data["since"], "items": [{k: r[k] for k in keep} for r in data["items"]]},
        ensure_ascii=False, indent=0), encoding="utf-8")
    logp = DATA / "log.json"
    log = json.loads(logp.read_text(encoding="utf-8")) if logp.exists() else {"rows": []}
    row = {"id": run_id, "at": data["at"], "since": data["since"], "cells": cells, "box_trend": trend,
           "total": sum(c["n"] for c in cells.values()),
           "excluded": sum(1 for r in data["items"] if r["exclude"] or not r["product"]),
           "rep": rep.get("rep", []), "rep_summary": rep.get("summary", "")}
    log["rows"] = [r for r in log["rows"] if r["id"] != run_id]
    log["rows"].insert(0, row)
    mcap, turnover = market.mcap_turnover("5032")
    log["stock"] = {"code": "5032", "name": "ANYCOLOR", "mcap_oku": mcap, "turnover_oku_20d": turnover,
                    "as_of": data["at"][:10]}
    log["teika"] = {k: v[1] for k, v in PRODUCTS.items()}
    log["updated"] = datetime.now(JST).isoformat(timespec="minutes")
    logp.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    (WORK / "overrides.json").unlink(missing_ok=True)
    print(f"足した: {run_id}  合計{row['total']}件  1BOX: {trend}")


def main():
    WORK.mkdir(exist_ok=True)
    args = sys.argv[1:]
    if args[:1] == ["--commit"]:
        return commit(args[1])
    if args[:1] == ["--override"]:
        ov = load_overrides()
        for a in args[1:]:
            k, _, v = a.partition("=")
            ov[k] = v
        (WORK / "overrides.json").write_text(json.dumps(ov, ensure_ascii=False, indent=1), encoding="utf-8")
        data = apply_overrides(json.loads((WORK / "latest.json").read_text(encoding="utf-8")))
        return show(data)
    data = build()
    (WORK / "latest.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    (WORK / "overrides.json").unlink(missing_ok=True)
    show(data)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
