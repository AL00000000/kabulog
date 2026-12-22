"""平日 11:00: 前営業日の大引け以降〜当日11:00までに決算短信を出した銘柄のうち、11:00時点の株価が
前営業日の終値から+10%以上、20営業日平均売買代金30億円以上の銘柄を「暫定」で出す。

1. 株探の開示一覧(決算)から、前営業日の大引け以降〜当日の判定時刻までに出た決算短信を集める
2. 株探の1分足で判定時刻(既定11:00)までの最後の足の終値を見る(前営業日の終値は株探の日足)
3. 当たった銘柄は IRBANK の開示を取り直し、決算と同じ日の資料を local/materials/ に集める(collect_materials と同じ)
4. docs/data_kessanjump/live.json と live_latest.txt / live_latest.json を書く
   きっかけ(why)は、この後のアプリの定時タスク(Claude)が資料を読んで cache/materials.json に入れ、
   why_tool.py merge --live で live_latest.txt に書き足す。16:30 の daily.py の確定版が出たらページでは暫定を隠す

使い方: python live.py [--date YYYY-MM-DD] [--at HH:MM]   (--date で過去日を試す・株探の1分足は5営業日分だけ)
"""
import datetime as dt
import json
import unicodedata
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import requests

import build
import collect_materials as cm
import daily
import fetch_ir

OUTD = daily.OUTD
JST = daily.JST
H = daily.H
PAGE = daily.PAGE


def minute_price(code: str, day: str, at: str):
    """株探の1分足で day の at 以前の最後の足の (終値, 時刻)。無ければ None"""
    for k in range(3):
        try:
            r = requests.get(f"https://kabutan.jp/stock/read?c={code}&m=4&k=1", headers=H, timeout=30)
            if r.status_code == 200:
                break
        except requests.RequestException:
            pass
        time.sleep(3 * (k + 1))
    else:
        return None
    dd = day.replace("-", ".")
    for line in r.text.splitlines()[1:]:          # 新しい足が先頭
        f = line.split(",")
        if len(f) < 7 or "/" not in f[0] or f[6] != dd:
            continue
        hm = f[0].split("/")[1]
        if hm <= at and f[4]:
            return int(f[4]) / 10, hm
    return None


def prev_close_and_val(code: str, pday: str):
    """株探の日足から (前営業日の終値, 前営業日までの20営業日の平均売買代金 億円)。分割未調整だが同じ取得元どうしで比べる"""
    kb = daily.kabutan_daily(code)
    if not kb:
        return None
    kb = [b for b in kb if b[0] <= pday]
    if not kb or kb[-1][0] != pday:
        return None
    last20 = kb[-20:]
    val = sum(b[4] * b[5] for b in last20) / len(last20) / 1e8
    return kb[-1][4], val


def main():
    hol = daily.holidays()
    args = sys.argv
    day = dt.date.fromisoformat(args[args.index("--date") + 1]) if "--date" in args else dt.datetime.now(JST).date()
    at = args[args.index("--at") + 1] if "--at" in args else "11:00"
    if not daily.is_bday(day, hol):
        print("休場日", day)
        return 0
    pday = daily.prev_bday(day, hol)
    ds, ps = day.isoformat(), pday.isoformat()
    err = None
    try:
        lst = daily.kabutan_list(pday) + daily.kabutan_list(day)
    except Exception as e:  # noqa: BLE001
        write(ds, at, None, [], str(e))
        return 1
    cand = {}
    for code, name, when, title in lst:
        wd, hm = when[:10], when[11:16]
        if (wd == ps and hm >= build.close_time(wd)) or (wd == ds and hm <= at):
            cand.setdefault(code, (name, when, title))
    print("候補", len(cand))

    # 1分足は株探に1銘柄ずつ。間隔を空けつつ2本並行
    def work(code):
        p = minute_price(code, ds, at)
        time.sleep(1.5)
        return code, p
    prices = {}
    with ThreadPoolExecutor(2) as ex:
        for code, p in ex.map(work, sorted(cand)):
            if p:
                prices[code] = p
    if cand and not prices:
        err = "株探の1分足が取れない"
    hits, as_of = [], None
    for code, (price, hm) in sorted(prices.items()):
        pv = prev_close_and_val(code, ps)
        time.sleep(1.5)
        if not pv:
            continue
        prev, val = pv
        r1 = (price / prev - 1) * 100
        as_of = max(as_of or hm, hm)
        print(f"  {code} {r1:+.1f}% {hm} 売買代金{val:.0f}億円")
        if r1 >= build.R1 * 100 - 1e-9 and val * 1e8 >= build.VAL:
            name, when, title = cand[code]
            hits.append(dict(code=code, name=unicodedata.normalize("NFKC", name), ann=when, title=title, react=ds, prev=prev, price=price,
                             time=hm, r1=round(r1, 1), val=round(val, 1), mcap=build.mcap(price, code)))
    # 当たった銘柄の資料を集める
    mp = cm.CACHE / "materials.json"
    mats = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
    for h in hits:
        rows = fetch_ir.fetch(h["code"])
        if rows is not None:
            (cm.CACHE / "ir" / f"{h['code']}.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        time.sleep(3)
        try:
            info = cm.collect(h)
        except Exception as e:  # noqa: BLE001
            print("資料の取得に失敗", h["code"], e)
            continue
        m = mats.setdefault(f"{h['code']}|{ds}", {})
        m["docs"] = [[t[:40], u] for t, u in info["docs"] if not build.is_tanshin(t)]
        m["logmi"] = [[f"{hd}開催", u] for t, u, hd in info["logmi"]]
        h["n_docs"] = len(info["docs"])
    mp.write_text(json.dumps(mats, ensure_ascii=False, indent=1), encoding="utf-8")
    write(ds, at, as_of, hits, err)
    return 0


def text_of(js: dict, mats: dict | None = None) -> str:
    d = dt.date.fromisoformat(js["date"])
    head = f"【決算で+10%・暫定】{d.month}/{d.day} {js['as_of'] or js['at']}時点"
    if js.get("error"):
        return f"{head}：取得に失敗しました（{js['error']}）\n{PAGE}"
    if not js["hits"]:
        return f"{head}：該当なし\n定義：前営業日の大引け以降の決算で、{js['at']}時点の株価が前営業日の終値から+10%以上（20営業日平均売買代金30億円以上）\n{PAGE}"
    lines = [f"{head}：{len(js['hits'])}銘柄"]
    for h in sorted(js["hits"], key=lambda r: -r["r1"]):
        a = h["ann"]
        lines.append(f"・{h['code']} {h['name']}　{h['r1']:+.1f}%（{daily.fmt_yen(h['prev'])}→{daily.fmt_yen(h['price'])} {h['time']}）"
                     f"・発表 {int(a[5:7])}/{int(a[8:10])} {a[11:16]}・{h['title']}・時価総額 {build.fmt_oku(h.get('mcap'))}・20日平均売買代金 {h['val']:.1f}億円")
        w = (mats or {}).get(f"{h['code']}|{js['date']}", {})
        if w.get("why"):
            lines.append(f"　きっかけ（暫定・確度{w.get('conf') or '?'}）：{w.get('good') or w['why']}")
    lines.append(f"定義：前営業日の大引け以降の決算で、{js['at']}時点の株価が前営業日の終値から+10%以上（20営業日平均売買代金30億円以上）")
    lines.append("※場中の暫定。株価は株探の1分足。きっかけは決算の資料をClaudeが前回の資料と読み比べたもの（推測を含む）。16:30に終値で確定します")
    lines.append(PAGE)
    return "\n".join(lines)


def write(ds, at, as_of, hits, err):
    js = dict(date=ds, at=at, as_of=as_of, generated=dt.datetime.now(JST).strftime("%Y-%m-%d %H:%M"), error=err, hits=hits)
    OUTD.mkdir(parents=True, exist_ok=True)
    (OUTD / "live.json").write_text(json.dumps(js, ensure_ascii=False, indent=1), encoding="utf-8")
    text = text_of(js)
    (OUTD / "live_latest.txt").write_text(text + "\n", encoding="utf-8")
    (OUTD / "live_latest.json").write_text(json.dumps(dict(js, text=text, page=PAGE, why_done=False), ensure_ascii=False, indent=1), encoding="utf-8")
    print(text)
    if hits:
        build.mark_new([f"{h['code']}:{ds}" for h in hits])   # 暫定で見つかった時点でNEWにする(本人の指示 2026-12-22)


if __name__ == "__main__":
    sys.exit(main())
