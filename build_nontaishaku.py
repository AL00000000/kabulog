"""非貸借銘柄の急騰に「！」を付ける（本人の指示 2026-12-26）。

本人の言葉（原文ママ）：「年初来騰落率ランキングと、1月から7月1日になるまでは、前の7月からの騰落率ランキングを対象にして…
プラス 200% 以上の銘柄の中に非貸借銘柄が入ってきたら、それはびっくりマークをつけるようにして、かつ、初めてそれがついたときは、
new のところに一回表示されるようにしてほしい。」
AskUserQuestion の回答：「！」は全タブの●の横。起点は 1/1〜6/30＝前年6月末の終値から、7/1〜12/31＝前年の大納会の終値から（年初来）。

判定:
- 母集団 = 期間騰落率タブ（docs/data_period/prices.json）の銘柄。株価も同じもの（過去ぶんは docs/data_long/period.json）
- 起点の日に株価が無い銘柄（起点より後に上場など）は数えない（期間騰落率タブと同じ扱い）
- 貸借かどうかは JPX「制度信用・貸借選定銘柄一覧」（月1回更新）。一覧で「貸借銘柄」でなければ非貸借
  （制度信用銘柄・非制度信用銘柄・一覧に無い新規上場など）
- +200%以上に見えた銘柄は、Yahoo の日足（分割・併合だけ調整）で起点と最新を取り直して確かめる。
  期間騰落率の株価は過去ぶんと直近ぶんをつないでいるので、分割の調整がずれると倍率が化けることがあるため

出力: docs/data_alert/nontaishaku.json
  stocks   … いま「！」が付く銘柄
  seen     … これまでに一度でも「！」が付いた銘柄と最初の日（NEWは、ここに無い銘柄が増えた日だけ new_at が進む）
"""
import io
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT = BASE / "docs" / "data_alert" / "nontaishaku.json"
CACHE = BASE / "cache_period"
JPX_PAGE = "https://www.jpx.co.jp/listing/others/margin/index.html"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"}
THRESH = 2.0   # +200%（3倍）


def kabutan_mcap(code):
    """株探の個別ページから時価総額(億円)。取れなければ None。株探は3秒あけて取る"""
    try:
        h = get(f"https://kabutan.jp/stock/?code={code}", 30).decode("utf-8", "ignore")
        m = re.search(r"時価総額</t[hd]>\s*<td[^>]*>([\d,.]+)<span>(兆)?", h) or re.search(r"時価総額\D{0,80}?([\d,.]+)\s*(?:<[^>]+>\s*)*(兆|億)", h)
        if not m:
            return None
        v = float(m.group(1).replace(",", ""))
        return round(v * 10000 if (m.lastindex or 0) >= 2 and m.group(2) == "兆" else v, 1)
    except Exception as e:                                  # noqa: BLE001
        print("  ! 株探", code, e)
        return None
    finally:
        time.sleep(3)


def get(url, timeout=60):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def margin_list():
    """{code: 信用区分} と 一覧の日付。xlsx は cache_period/ に置く（公開しない）"""
    import openpyxl
    CACHE.mkdir(exist_ok=True)
    page = get(JPX_PAGE).decode("utf-8", "replace")
    m = re.search(r'href="([^"]+_list\.xlsx)"', page)
    if not m:
        raise SystemExit("JPXの一覧のxlsxが見つからない")
    name = m.group(1).rsplit("/", 1)[-1]
    f = CACHE / ("jpx_margin_" + name)
    if not f.exists():
        f.write_bytes(get("https://www.jpx.co.jp" + m.group(1)))
    wb = openpyxl.load_workbook(io.BytesIO(f.read_bytes()), read_only=True)
    rows = list(wb.worksheets[0].iter_rows(values_only=True))
    asof = str(rows[0][0] or "")
    out = {}
    for r in rows:
        if r and r[0] and re.fullmatch(r"[0-9][0-9A-Z]{3}", str(r[0]).strip()) and len(r) > 3:
            out[str(r[0]).strip()] = str(r[3] or "").strip()
    if len(out) < 3000:
        raise SystemExit(f"JPXの一覧が少なすぎる({len(out)}件)")
    return out, asof


def yahoo_ratio(code, base_day, last_day):
    """Yahooの日足(close=分割・併合だけ調整)で 起点日以前の最後の終値 と 最新日以前の最後の終値"""
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{code}.T?range=2y&interval=1d"
    j = json.loads(get(url, 30))
    r0 = j["chart"]["result"][0]
    ts = r0.get("timestamp") or []
    cl = r0["indicators"]["quote"][0].get("close") or []
    bars = [(datetime.fromtimestamp(t, timezone(timedelta(hours=9))).date().isoformat(), c) for t, c in zip(ts, cl) if c]
    b = [c for d, c in bars if d <= base_day]
    e = [c for d, c in bars if d <= last_day]
    if not b or not e:
        return None
    return e[-1] / b[-1], b[-1], e[-1]


def main():
    pr = json.loads((BASE / "docs" / "data_period" / "prices.json").read_text(encoding="utf-8"))
    lg = json.loads((BASE / "docs" / "data_long" / "period.json").read_text(encoding="utf-8"))
    pidx = json.loads((BASE / "docs" / "data_period" / "index.json").read_text(encoding="utf-8"))
    dates = lg["dates"] + pr["dates"]
    last_day = pr["dates"][-1]
    y, mth = int(last_day[:4]), int(last_day[5:7])
    cut = f"{y - 1}-07-01" if mth < 7 else f"{y}-01-01"
    base_day = max(d for d in dates if d < cut)
    bi = dates.index(base_day)
    nl = len(lg["dates"])
    kind = "前年6月末から" if mth < 7 else "年初来"

    margin, list_asof = margin_list()
    cands = []
    for code, s in pr["stocks"].items():
        if margin.get(code) == "貸借銘柄":
            continue
        last = s["c"][-1] if s["c"] else None
        base = (lg["stocks"].get(code) or [None] * nl)[bi] if bi < nl else s["c"][bi - nl]
        if not last or not base:
            continue
        if last / base - 1 >= THRESH:
            cands.append((code, s, base, last))
    print(f"起点 {base_day}（{kind}）〜 {last_day}・非貸借で+200%以上に見える {len(cands)}銘柄")

    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    seen = dict(old.get("seen") or {})
    stocks = {}
    for code, s, base, last in cands:
        try:
            chk = yahoo_ratio(code, base_day, last_day)
        except Exception as e:
            print("  ! Yahoo", code, e)
            chk = None
        time.sleep(0.5)
        ratio = last / base
        if chk:
            if abs(chk[0] / ratio - 1) > 0.1:
                print(f"  {code} {s.get('n')}: 期間騰落率の株価では {ratio:.2f}倍、Yahooでは {chk[0]:.2f}倍 → Yahooを使う")
            ratio, base, last = chk
        if ratio - 1 < THRESH:
            continue
        stocks[code] = {"n": s.get("n", ""), "m": s.get("m", ""), "r": round((ratio - 1) * 100, 1),
                        "base": round(base, 1), "last": round(last, 1),
                        "kubun": margin.get(code) or "一覧に無い（新規上場など）",
                        "tv": round(s["tv"] / 100, 1) if s.get("tv") is not None else None,   # 20日平均売買代金(億円)
                        "mc": kabutan_mcap(code)}                                            # 時価総額(億円)
        seen.setdefault(code, last_day)
        stocks[code]["first"] = seen[code]
        print(f"  ！ {code} {s.get('n')} +{stocks[code]['r']}% {stocks[code]['kubun']}")

    new_codes = [c for c in stocks if c not in (old.get("seen") or {})]
    out = {"updated": last_day, "period_updated": pidx.get("updated") or last_day,
           "base": base_day, "kind": kind, "asof": last_day, "list_asof": list_asof,
           "new_at": last_day if new_codes else old.get("new_at", ""),
           # NEWのきっかけ(期間騰落率タブの上に出す・本人の指示 2026-12-30)。新しく付いた日の銘柄をそのまま残す
           "new_items": [{"code": c, **stocks[c]} for c in new_codes] if new_codes else old.get("new_items", []),
           "stocks": stocks, "seen": seen}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {OUT}  いま{len(stocks)}銘柄・新しく付いた {new_codes}")


if __name__ == "__main__":
    sys.exit(main())
