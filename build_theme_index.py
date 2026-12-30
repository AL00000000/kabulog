# -*- coding: utf-8 -*-
"""「テーマ指数」タブのデータ。本人の依頼(2026-12-22)で作った独自のテーマ別指数。

重み = 時価総額 × 売上に占めるテーマの比率。比率は theme_index.csv と cache_theme/profile.json から作る。
  theme_index.csv の列
    テーマ,コード,区分,掛け目,国内,根拠,メモ
    区分   … 【連結事業】の区分名に含まれる語を | でつなぐ(部分一致した区分の売上%を足す)。* は会社全体=100
    掛け目 … 区分のうちテーマに当たる割合。1 以外は必ず根拠を「推定」か「指定」にする(海外株だけは決算発表の数字を直接書いて「開示」でよい)
    国内   … 1 なら (100-海外売上比率)% を掛ける(日本の消費税が効くのは国内売上だけのため)
    根拠   … 開示(区分がほぼテーマそのもの) / 広め(区分にテーマ以外も混ざる) / 推定(AIの推定) / 指定(本人が比率を決めた。区分は *) / 不明(テーマの売上が開示されず見積もれない。区分は * とし、比率を掛けずに載せる)
  テーマの一覧と説明は THEMES。比率 MIN_RATIO% 未満の銘柄は載せない。
海外株は theme_foreign.csv に書く。株価はYahoo Finance、時価総額=株式数×株価×いまの為替。株式数の日付より後の分割は自動で掛ける。
  米国株と欧州株は日本の終値の時点でまだ引けていないので、日本の日付より前の最新の終値を使う(あとから値が変わらない)。
指数の計算そのもの(テーマ比率で加重/単純平均/時価総額加重・上限)は docs/theme.html 側で行う。
入力の株価: docs/data_sector33 と docs/data_groups(毎営業日 17:10 の period-returns が更新)。その後に走らせる。
出力: docs/data_theme/data.json(原文の事業構成は出さず、計算後の比率と使った区分名だけ)
"""
import csv
import json
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fetch_theme_profile import UA, parse

BASE = Path(__file__).parent
DOCS = BASE / "docs"
START = "2025-11-28"
MIN_RATIO = 10
OVERNIGHT = ("USD", "EUR")     # 日本の引けのあとに取引が終わる市場。日本の日付より前の終値を使う
IPO_DAYS = 365
THEMES = [  # (id, 名前, 誰が挙げたか, 説明)
    ("physical", "フィジカルAI", "u", "ロボット本体と、その関節・駆動・目に当たる部品"),
    ("spe", "SPE", "u", "半導体の製造・検査装置と、その専用部品"),
    ("probecard", "プローブカード", "u", "ウエハーのまま半導体を検査する針付き基板。海外株は現地通貨の値動きで、米国株とイタリア株は日本の前日夜の終値"),
    ("saas", "SaaS", "u", "月額課金などで使う業務用クラウドソフト。時価総額100億円以上で、SaaSを含む事業が売上の2割以上ある会社"),
    ("security", "セキュリティ", "u", "サイバーセキュリティ。警備(セコム等)は含めない"),
    ("foodcut", "飲食（減税対象）", "u", "2027年4月に8%→1%になる飲食料品。食品メーカーと食品スーパーの国内売上"),
    ("foodno", "飲食（減税非対象）", "u", "10%のままの外食と酒類の国内売上"),
    ("wafer", "ウエハー", "u", "半導体ウエハーと、その材料・研磨材"),
    ("space", "宇宙", "u", "衛星・ロケット・衛星データ"),
    ("defense", "防衛", "u", "防衛の御三家（三菱重工業・川崎重工業・ＩＨＩ）を同じ重みで平均"),
    ("fusion", "核融合", "u", "核融合の実験炉や開発会社に、部材・装置を納めているか共同開発している会社。核融合だけの売上はどこも開示しておらず、比率は不明"),
    ("rareearth", "レアアース", "u", "希土類の材料・磁石材料・回収と、南鳥島の海底資源開発に関わる会社。レアアースだけの売上はどこも開示しておらず、比率は不明"),
    ("ipo", "IPO", "u", "上場から1年以内の、公募価格つきで上場した銘柄"),
    ("memory", "メモリー", "u", "DRAM・NAND・HDD。海外株は現地通貨の値動きで、米国株は日本の前日夜の終値"),
    ("autodrive", "自動運転", "u", "自動運転のソフト・地図・センサー・配車"),
    ("ent", "エンタメ", "u", "ゲーム・アニメ・映画・音楽・玩具"),
    ("construction", "建設", "u", "ゼネコン・土木・住宅・通信工事"),
    ("bank", "銀行", "u", "時価総額1,500億円以上の銀行と銀行持株会社"),
    ("wire", "電線", "u", "電線・光ファイバー"),
    ("semimat", "半導体材料", "c", "フォトレジスト・研磨材・ガスなど工程で使う材料"),
    ("parts", "電子部品", "c", "MLCC・コンデンサ・水晶・基板"),
    ("power", "電力・データセンター設備", "c", "受変電機器と電気・空調工事"),
    ("reuse", "リユース", "c", "中古品の買い取り・販売"),
]


def load(p, default=None):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def ratio(row, prof):
    """(比率%, 使った区分名)。区分名が合わなければ None。"""
    k = float(row["掛け目"] or 1)
    seg, ov, fy = parse((prof or {}).get("b", ""))
    if row["区分"] == "*":
        base, used = 100, []
    else:
        keys = row["区分"].split("|")
        hit = [(n, v) for n, v in seg if any(x in n for x in keys)]
        if not hit:
            return None, [], ""
        tot = sum(v for _, v in seg) or 100
        base, used = sum(v for _, v in hit) * 100 / max(tot, 100), [n for n, _ in hit]
    dom = (100 - (ov or 0)) / 100 if row["国内"] == "1" else 1
    return round(base * k * dom, 1), used, fy


TURN = {}     # {Yahooの記号: 直近20営業日の平均売買代金(現地通貨)}


def yahoo(sym):
    """({現地の日付: 終値}, [(分割日, 倍率)])。引けていない当日の足は入れない。"""
    req = urllib.request.Request(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=2y&interval=1d&events=split",
                                 headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as f:
        r = json.load(f)["chart"]["result"][0]
    off, reg = r["meta"]["gmtoffset"], r["meta"]["currentTradingPeriod"]["regular"]
    now = datetime.now(timezone.utc).timestamp()
    day = lambda t: datetime.fromtimestamp(int(t) + off, timezone.utc).date().isoformat()
    px = {day(t): c for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"])
          if c and not (t >= reg["start"] and now < reg["end"])}
    q0 = r["indicators"]["quote"][0]
    tv = [c * v for t, c, v in zip(r["timestamp"], q0["close"], q0.get("volume") or []) if c and v and not (t >= reg["start"] and now < reg["end"])][-20:]
    TURN[sym] = sum(tv) / len(tv) if tv else None
    # 日足の最新日だけ終値が空のことがある(2026-12-22 の米国株)。引けていれば meta の値がその日の終値
    mt, mp = r["meta"].get("regularMarketTime"), r["meta"].get("regularMarketPrice")
    if mt and mp and not (mt >= reg["start"] and now < reg["end"]):
        px.setdefault(day(mt), mp)
    return px, [(day(v["date"]), v["numerator"] / v["denominator"]) for v in (r.get("events") or {}).get("splits", {}).values()]


def foreign(dates, old, warn):
    """海外株 {コード: {n, mc(億円), c}}。取れなかった銘柄は前回の値を使う。"""
    out, fx = {}, {}
    for r in csv.DictReader((BASE / "theme_foreign.csv").open(encoding="utf-8-sig")):
        code = r["コード"]
        try:
            px, sp = yahoo(r["Yahoo"])
            if r["通貨"] not in fx:
                q = yahoo("JPY=X" if r["通貨"] == "USD" else r["通貨"] + "JPY=X")[0]
                fx[r["通貨"]] = q[max(q)]
            ks, c, j = sorted(px), [], 0
            for d in dates:
                while j < len(ks) and (ks[j] < d if r["通貨"] in OVERNIGHT else ks[j] <= d):
                    j += 1
                c.append(float(f"{px[ks[j - 1]]:.6g}") if j else None)
            sh = float(r["株式数"])
            for d, k in sp:
                if d > r["株式数の日付"]:
                    sh *= k
            out[code] = {"n": r["名前"], "mc": round(sh * c[-1] * fx[r["通貨"]] / 1e8, 1), "c": c, "cur": r["通貨"],
                         "tv": round(TURN[r["Yahoo"]] * fx[r["通貨"]] / 1e6, 1) if TURN.get(r["Yahoo"]) else None}
        except Exception as e:                              # noqa: BLE001
            o = old.get("stocks", {}).get(code)
            warn.append(f"海外株 {code}: {e!r} → {'前回の値を使用' if o else '載せられない'}")
            if o:
                m = dict(zip(old["dates"], o["c"]))
                out[code] = {**o, "c": [m.get(d) for d in dates]}
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    prof = load(BASE / "cache_theme" / "profile.json", {})
    sec, lsec = load(DOCS / "data_sector33/prices.json"), load(DOCS / "data_long/sector33.json")
    grp, lgrp = load(DOCS / "data_groups/prices.json"), load(DOCS / "data_long/groups.json")
    if sec["dates"] != grp["dates"] or lsec["dates"] != lgrp["dates"]:
        raise SystemExit("sector33 と groups の日付がそろっていない")
    alld = lsec["dates"] + sec["dates"]
    s0 = next(i for i, d in enumerate(alld) if d >= START)
    dates = alld[s0:]
    prev = load(DOCS / "data_theme/data.json", {}) or {}
    old = {(t["id"], m[0]): m for t in prev.get("themes", []) for m in t["m"]}
    warn = []
    stocks = foreign(dates, prev, warn)
    abroad = set(stocks)

    def use(code):
        if code in stocks:
            return True
        for cur, long in ((sec, lsec), (grp, lgrp)):
            v = cur["stocks"].get(code)
            if v and v.get("mc"):
                c = ((long["stocks"].get(code) or [None] * len(long["dates"])) + v["c"])[s0:]
                if any(c):
                    stocks[code] = {"n": v["n"].replace("　", " "), "mc": v["mc"], "tv": v.get("tv"), "c": c}
                    return True
        return False

    by = {}
    for r in csv.DictReader((BASE / "theme_index.csv").open(encoding="utf-8-sig")):
        by.setdefault(r["テーマ"], []).append(r)
    unknown = set(by) - {t[1] for t in THEMES}
    if unknown:
        raise SystemExit(f"THEMES に無いテーマ名: {unknown}")

    themes = []
    for tid, name, who, desc in THEMES:
        ms = []
        if tid == "ipo":
            for r in load(DOCS / "data_kobowari/data.json")["rows"]:
                first = date.fromisoformat(r["date"])
                if first + timedelta(days=IPO_DAYS) >= date.fromisoformat(dates[0]) and r["date"] <= dates[-1] and use(r["code"]):
                    ms.append([r["code"], 100, "開示", "", f"{r['date']} 上場", r["date"], (first + timedelta(days=IPO_DAYS)).isoformat()])
        for r in by.get(name, []):
            code = r["コード"]
            if r["根拠"] not in ("開示", "広め", "推定", "不明", "指定") or (float(r["掛け目"] or 1) != 1 and r["根拠"] not in ("推定", "指定") and code not in abroad):
                raise SystemExit(f"根拠の書き方が決まりと違う: {r}")
            if not use(code):
                warn.append(f"{name} {code}: 株価か時価総額が無い")
                continue
            v, used, fy = ratio(r, prof.get(code))
            if v is None:
                if (tid, code) in old:
                    ms.append(old[(tid, code)])
                    warn.append(f"{name} {code}: 区分「{r['区分']}」が見つからず前回の比率を使用")
                else:
                    warn.append(f"{name} {code}: 区分「{r['区分']}」が見つからない / {(prof.get(code) or {}).get('b')}")
                continue
            if v < MIN_RATIO:
                warn.append(f"{name} {code}: 比率{v}%で対象外")
                continue
            ms.append([code, v, r["根拠"], "・".join(used), r["メモ"]] + ([fy] if fy else []))
        themes.append({"id": tid, "n": name, "by": who, "d": desc, "m": ms})

    out = DOCS / "data_theme"
    out.mkdir(exist_ok=True)
    data = {"updated": dates[-1], "dates": dates, "topix": (lsec["bench"]["0010"]["c"] + sec["bench"]["0010"]["c"])[s0:],
            "themes": themes, "stocks": stocks}
    (out / "data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    (out / "index.json").write_text(json.dumps({"updated": dates[-1]}) + "\n", encoding="utf-8", newline="\n")
    for w in warn:
        print("  !", w)
    print(f"テーマ指数: {len(themes)}テーマ / {len(stocks)}銘柄 / {dates[0]}〜{dates[-1]} / {(out / 'data.json').stat().st_size / 1e6:.2f}MB")
    print("  " + " ".join(f"{t['n']}{len(t['m'])}" for t in themes))


if __name__ == "__main__":
    try:
        main()
    except (Exception, SystemExit) as e:                    # noqa: BLE001
        if "--soft" not in sys.argv:
            raise
        # 定時実行では、ここの失敗で同じタスクの期間騰落率などの公開まで止めない。前回のデータが残る
        print("!! テーマ指数を更新できず前回のまま:", repr(e))
