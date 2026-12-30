# -*- coding: utf-8 -*-
"""決算短信・決算説明資料を全社分・全ページ読み込む（本人の依頼 2026-12-24）。ここは機械処理でLLMは使わない。

  AI活用       … 時価総額100億円超で、AIの成果が資料の数字で分かる会社だけを載せる（本人と決めた条件 2026-12-25）。
                 会社全体の増収増益は条件にしない（一部門だけの改善も見落とさないため）。成果かどうかの判定は Claude（judge.py）
                 そのうち反応日に3%以上下げた会社は、ページの一番上の別枠に出す
  セキュリティ … 反応日に5%以上下げ、かつ一過性の大きなセキュリティ出費があった会社だけを伝える。
                 そうでない会社は一切出さない（本人の指示 2026-12-24）。出費の判定は Claude（judge.py）
                 決算資料に加え、不正アクセス・特別損失・業績修正などのお知らせも読む。線は10%→5%（本人の指示 2026-12-30「両方」）。
                 10/15〜11/14を調べると、下げたのは決算ではなくお知らせ（お見舞金・特損の見込み・業績修正）の日だった会社が多かった

  構造の違い   … 同業と稼ぎ方・費用の構造が決定的に違う会社（例：ミラティブは配信者への還元が売上の約10%）を紹介する
                 （本人の依頼 2026-12-30）。「事業計画及び成長可能性に関する事項」も読む。時価総額の下限は設けない

  サイゼリヤ型 … 値上げに消極的な会社の下方修正（本人の視点 2026-12-31）。neage.py が下方修正を全件台帳に入れ、Claude が全件判定する

  python run.py                平日17:00と21:00。直近の開示を読み、反応日が今日までの会社の株価を見る
  python run.py --since DATE   DATE の開示からやり直す（TDnet本家のPDFは約1か月で消える）

反応日 = 15:30より前の発表はその日、15:30以降・休日の発表は翌営業日。
急落   = 反応日の終値が前日比 -5% 以下（本人の指示 2026-12-30、それまでは -10%）、または場中にストップ安の値段を付けた。
"""
import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf

pymupdf.TOOLS.mupdf_display_errors(False)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT), str(ROOT / "kessan_jump")]
import daily as kj          # noqa: E402  休場日・株探の日足
import fetch_pu as fp       # noqa: E402  TradingView の取得
import fetch_jigyou as fj   # noqa: E402  TDnetの一覧

LOCAL = HERE / "local"              # PDFの本文（公開しない・.gitignore）
STATE = HERE / "events.json"        # 会社ごとの記録
OUT = ROOT / "docs" / "data_kessanread"
JST = kj.JST
DROP = -5.0         # セキュリティの枠の下げ幅（本人の指示 2026-12-30）
AI_DROP = -3.0      # AIの成果がある会社のうち、別枠に出す下げ幅
MIN_CAP = 100       # 億円。これ以下はAIの紹介に載せない（本人の指示 2026-12-25）
LOOKBACK = 5
KEEP_TEXT_DAYS = 45
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PDFTOTEXT = shutil.which("pdftotext") or r"C:\Program Files\Git\mingw64\bin\pdftotext.exe"

FUND = re.compile(r"\d+月\d+日[~〜～-]\d+年\d+月\d+日|ETF|ETN|上場投信|上場投資信託|NEXT FUNDS|MAXIS|SPDR|トラスト シリーズ|投資法人")     # ETF・ETNの短信
NOT_DOC = re.compile(r"訂正|開催|数値データ|公開のお知らせ|掲載のお知らせ|延期|日程|レビュー")
# セキュリティ事故や一過性の損失のお知らせ（決算資料でなくても、ここで下げることが多い）
NOTICE = re.compile(r"不正アクセス|不正侵入|サイバー|ランサム|情報漏[洩え]い?|システム障害|セキュリティ|特別損失|お見舞金|損失の補償"
                    r"|業績.*(?:修正|差異)|(?:損益|利益|収益|収支)(?:の)?(?:予想|見通し).*(?:修正|差異)|(?:予想|計画|予測).*(?:実績|決算).*差異|見通し.*修正|値上げ|価格(?:の)?改定")   # 2行目はサイゼリヤ型（neage.py）
IS_DOC = re.compile(r"決算.*(説明|補足|プレゼン|参考資料|ハイライト|概要|質疑|Q&A|FAQ)|(説明|補足).*決算", re.I)

# AIの語。AI向け半導体・データセンターなどの需要の話は、AIを使った成果ではないので外す
AI = re.compile(r"(?!AI導入補助金)(?<![A-Za-z])(?:AI|AX)(?![A-Za-z])(?!・?(?:半導体|データセンター|サーバー|(?:関連)?(?:需要|投資)))|ChatGPT|Copilot|Claude|LLM")
SEC = re.compile(r"セキュリティ|不正アクセス|不正侵入|ランサムウェア|サイバー|システム障害|情報漏[洩え]い?")
COST = re.compile(r"費用|コスト|先行投資|投資(?:負担|増)|減益|一時的|一過性|特別損失|販管費|償却|利益を圧迫|引当")
# 成果らしい語の近くに数字がある（AIの語の前後でこれに当たる文だけを拾う）
_N = r"\d[\d,.]*(?:%|割|時間|分|日|人月|人|名|億円|百万円|万円|千円|倍|件|社|pt)"
_W = r"(?:削減|短縮|減少|向上|改善|増加|増収|伸長|成長|効率|創出|自動化|内製化|低減|上昇|拡大|売上|受注|導入)"
EFFECT = re.compile(f"{_N}[^。]{{0,40}}{_W}|{_W}[^。]{{0,40}}{_N}")

# 同業と儲け方の構造が違うという説明（同業の語の近くに、違いの語・採算の語・数字がそろう文か、構造そのものを言う語と数字）
ST_PEER = re.compile(r"他社|同業|競合|一般的な|一般の|従来型|従来の|通常の|業界平均|業界水準|類似")
ST_DIFF = re.compile(r"異な|違い|一線を画|ユニーク|希有|稀有|差別化|対比|比較|比べ|よりも|唯一|高い|低い|少ない|不要|優位")
ST_MON = re.compile(r"利益率|粗利|原価|コスト|還元|手数料|テイクレート|(?:収益|利益|費用|事業)構造|ビジネスモデル|収益モデル|マージン|獲得単価|解約率|継続率|リピート率|稼働率|回転|前受金")
ST_SELF = re.compile(r"高い?(?:利益率|収益性|収益率|マージン)(?:体質|構造|モデル|を実現|の(?:理由|背景|要因|源泉))|(?:低コスト|低原価|高収益|高利益率|ローコスト)な?(?:体質|構造|モデル|体制)"
                     r"|コスト[がは](?:低|かから|不要|少な)|(?:ユニーク|独自|独特|特異)[なの](?:収益|事業|コスト|利益|ビジネス)(?:構造|モデル)")
ST_NUM = re.compile(r"\d[\d,.]*(?:%|割|倍)")


def norm(s):
    return unicodedata.normalize("NFKC", s)


def kind(title):
    t = norm(title)
    if FUND.search(t) or NOT_DOC.search(t):
        return None
    if IS_DOC.search(t):
        return "資料"
    if "成長可能性" in t:
        return "成長"
    if "決算短信" in t:
        return "短信"
    return "知らせ" if NOTICE.search(t) else None


def react_day(day, hm, hol):
    if kj.is_bday(day, hol) and hm < "15:30":
        return day
    d = day + dt.timedelta(days=1)
    while not kj.is_bday(d, hol):
        d += dt.timedelta(days=1)
    return d


def passages(pages, rx, limit, first):
    """[ページ, 前後の文, first に当たるか]。当たる文を先に並べる"""
    out, seen = [], set()
    for n, p in enumerate(pages, 1):
        # 日本語の文中の改行・空白は詰める（英数字どうしの間だけ1つ残す）
        flat = re.sub(r"(?<=[A-Za-z0-9]) (?=[A-Za-z0-9])", "\0", re.sub(r"\s+", " ", norm(p)))
        flat = flat.replace(" ", "").replace("\0", " ")
        for m in rx.finditer(flat):
            s = flat[max(0, m.start() - 45):m.end() + 55]
            if m.group(0) in seen and len(out) >= limit:
                continue
            if any(abs(m.start() - q) < 80 and pn == n for pn, q in seen if isinstance(q, int)):
                continue
            seen.add((n, m.start()))
            out.append([n, s, bool(first.search(s))])
    out.sort(key=lambda x: (not x[2], x[0]))
    return out[:limit], len(out)


def ai_passages(pages, limit=8):
    """AIの語の前後に成果の数字がある文 [ページ, 文] と、その数"""
    out = []
    for n, p in enumerate(pages, 1):
        flat, last = re.sub(r"\s+", "", norm(p)), -999
        for m in AI.finditer(flat):
            s = flat[max(0, m.start() - 70):m.end() + 90]
            if m.start() - last >= 130 and EFFECT.search(s):
                out.append([n, s])
                last = m.start()
    return out[:limit], len(out)


def st_passages(pages, limit=8):
    """同業と儲け方の構造が違うという説明らしい文 [ページ, 文] と、その数"""
    out = []
    for n, p in enumerate(pages, 1):
        flat, last = re.sub(r"\s+", "", norm(p)), -999
        for m in sorted([*ST_PEER.finditer(flat), *ST_SELF.finditer(flat)], key=lambda m: m.start()):
            if m.start() - last < 220:
                continue
            s = flat[max(0, m.start() - 130):m.end() + 170]
            if ST_NUM.search(s) and (m.re is ST_SELF or (ST_DIFF.search(s) and ST_MON.search(s))):
                out.append([n, s])
                last = m.start()
    return out[:limit], len(out)


def read_doc(d):
    """PDFを落として全ページを読む。失敗は err に残し、次の実行でやり直す"""
    txt = LOCAL / d["date"] / f"{d['code']}_{d['id']}.txt"
    try:
        if not txt.exists():
            txt.parent.mkdir(parents=True, exist_ok=True)
            pdf = txt.with_suffix(".pdf")
            pdf.write_bytes(fj.http(d["url"], timeout=60))
            subprocess.run([PDFTOTEXT, "-layout", "-enc", "UTF-8", str(pdf), str(txt)], check=True,
                           capture_output=True, timeout=120, creationflags=NO_WINDOW)
            # pdftotext は一部の日本語フォントを読めず、図の中の文の順も崩れることがあるので、pymupdf でも読む
            with pymupdf.open(pdf) as doc:
                alt = "\f".join(p.get_text() for p in doc)
            n_chars = lambda t: len(re.sub(r"\s", "", t))  # noqa: E731
            if n_chars(alt) > 1.1 * n_chars(txt.read_text(encoding="utf-8", errors="replace")):
                txt.write_text(alt, encoding="utf-8")
            d["st_alt"] = st_passages(alt.split("\f"))[0]
            pdf.unlink()
            time.sleep(0.5)
        body = txt.read_text(encoding="utf-8", errors="replace")
        pages = body.split("\f")
        if pages and not pages[-1].strip():
            pages.pop()
        chars = len(re.sub(r"\s", "", body))
        d.update(pages=len(pages), chars=chars, file=str(txt.relative_to(LOCAL)).replace("\\", "/"))
        if d["kind"] not in ("成長", "知らせ"):     # 成長可能性の資料は構造の違いを見るためだけに、お知らせはセキュリティを見るためだけに読む
            d["ai"], d["ai_n"] = ai_passages(pages)
        if d["kind"] != "成長":
            d["sec"], d["sec_n"] = passages(pages, SEC, 8, COST)
        d["st"] = st_passages(pages)[0] if d["kind"] != "知らせ" else []
        alt = d.pop("st_alt", None) or []
        alt = [] if d["kind"] == "知らせ" else alt
        d["st"] += [q for q in alt if q[0] not in {x[0] for x in d["st"]}]     # 片方でしか拾えないページを足す
        d["st_n"] = len(d["st"])
        d.pop("err", None)
        if chars < 40 * max(1, len(pages)):
            d["err"] = "文字が取れない（画像のPDF）"
    except Exception as e:  # noqa: BLE001
        d["err"] = f"{type(e).__name__}"
        d["retry"] = True
    else:
        d.pop("retry", None)
    return d


LIMITS = [(100, 30), (200, 50), (500, 80), (700, 100), (1000, 150), (1500, 300), (2000, 400), (3000, 500), (5000, 700),
          (7000, 1000), (10000, 1500), (15000, 3000), (20000, 4000), (30000, 5000), (50000, 7000), (70000, 10000),
          (100000, 15000), (150000, 30000), (200000, 40000), (300000, 50000), (500000, 70000), (700000, 100000),
          (1000000, 150000)]


def stop_low(prev):
    w = next((w for lim, w in LIMITS if prev < lim), None)
    return max(1, prev - w) if w else None


def set_price(ev):
    bars = kj.kabutan_daily(ev["code"])
    time.sleep(1.2)
    if not bars:
        return
    i = next((k for k, b in enumerate(bars) if b[0] == ev["react"]), None)
    if not i:
        return
    prev, b = bars[i - 1][4], bars[i]
    sl = stop_low(prev)
    ev["px"] = dict(prev=prev, close=b[4], chg=round((b[4] / prev - 1) * 100, 1), low=round((b[3] / prev - 1) * 100, 1),
                    open=round((b[1] / prev - 1) * 100, 1), val=round(b[4] * b[5] / 1e8, 2),
                    stop="張り付き" if sl and b[4] <= sl else ("一時" if sl and b[3] <= sl else ""))
    # 反応日の終値を0として、1・5・20営業日後の終値
    ev["after"] = {str(n): round((bars[i + n][4] / b[4] - 1) * 100, 1) for n in (1, 5, 20) if i + n < len(bars)}


def is_drop(ev):
    p = ev.get("px")
    return bool(p and (p["chg"] <= DROP or p["stop"]))


def sec_todo(ev):
    """セキュリティ出費の判定に回す会社：急落していて、資料にセキュリティの語がある（か、資料の文字が読めない）"""
    return is_drop(ev) and any(d.get("sec_n") or d.get("err") for d in ev["docs"] if d["kind"] != "成長")


def ai_drop(ev):
    """AIの成果がある会社で、反応日に3%以上下げた"""
    return bool(ev.get("ai_star") and ev.get("px") and ev["px"]["chg"] <= AI_DROP)


def ai_n(ev):
    return sum(d.get("ai_n", 0) for d in ev["docs"])


def market():
    """全上場銘柄の時価総額と10日平均の売買代金（億円）。TradingView のスクリーナーから1回で取る。
    取れなければ前回の値を使う。銘柄を載せるときは必ずこの2つを付ける（本人の指示 2026-12-24）"""
    f = OUT / "mkt.json"
    old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"m": {}}
    cols = ["name", "exchange", "close", "market_cap_basic", "average_volume_10d_calc"]
    try:
        rows = fp.http_json(fp.TV, {"columns": cols, "options": {"lang": "ja"}, "range": [0, 6000],
                                    "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"}})["data"]
    except Exception as e:  # noqa: BLE001
        print("時価総額・売買代金の取得に失敗（前回の値を使う）", type(e).__name__)
        return old
    m = {}
    for row in rows:
        code, ex, close, cap, vol = row["d"]
        if str(code) in m and ex != "TSE":
            continue
        m[str(code)] = [round(cap / 1e8, 1) if cap else None, round(close * vol / 1e8, 2) if close and vol else None]
    return {"as_of": dt.datetime.now(JST).isoformat(timespec="minutes"), "m": {**old["m"], **m}}


def jpx(ev, x):
    """TDnet本家のリンクは約1か月で切れるので、東証の保管先のリンクにする"""
    return re.sub(r"^https://www\.release\.tdnet\.info/inbs/", f"https://www2.jpx.co.jp/disc/{ev['code']}0/", x["url"])


def publish(evs, now, mkt=None):
    """docs/data_kessanread/ を書く。判定した会社の一覧と、日ごとの読んだ量"""
    OUT.mkdir(parents=True, exist_ok=True)
    if mkt:
        codes = {ev["code"] for ev in evs.values()}
        mkt["m"] = {c: v for c, v in sorted(mkt["m"].items()) if c in codes}
        (OUT / "mkt.json").write_text(json.dumps(mkt, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    by = {}
    for ev in evs.values():
        by.setdefault(ev["date"], []).append(ev)
    days = []
    limit = (dt.date.fromisoformat(now[:10]) - dt.timedelta(days=59)).isoformat()
    by = {d: xs for d, xs in by.items() if d >= limit}
    for d, xs in sorted(by.items(), reverse=True):
        docs = [x for ev in xs for x in ev["docs"]]
        days.append(dict(date=d, companies=len(xs), docs=len(docs), pages=sum(x.get("pages", 0) for x in docs),
                         bad=sum(1 for x in docs if x.get("err")), star=sum(1 for ev in xs if ev.get("ai_star"))))
    sec = [dict(key=k, code=ev["code"], name=ev["name"], date=ev["date"], time=ev["time"], react=ev["react"], px=ev["px"],
                after=ev.get("after", {}), judge=ev["judge"], docs=[dict(title=x["title"], url=x["url"]) for x in ev["docs"]])
           for k, ev in evs.items() if is_drop(ev) and (ev.get("judge") or {}).get("verdict") == "該当"]
    sec.sort(key=lambda e: e["react"], reverse=True)
    f = OUT / "data.json"
    old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    days += [d for d in old.get("days", []) if d["date"] not in by]     # 記録を整理した古い日の件数は残す
    nf = HERE / "neage.json"      # サイゼリヤ型の候補（neage.py）。増えたときと、値上げに言及・決定したときもNEW
    ne = list(json.loads(nf.read_text(encoding="utf-8"))["cand"].values()) if nf.exists() else []
    # new_at はセキュリティの該当か、AIの成果の会社・下げた会社が増えたときだけ進む（タブのNEW）
    keys = sorted([e["key"] for e in sec] + ["ai:" + k for k, ev in evs.items() if ev.get("ai_star")]
                  + ["drop:" + k for k, ev in evs.items() if ai_drop(ev)] + ["st:" + k for k, ev in evs.items() if ev.get("st")]
                  + [f"ne:{c['code']}:{c['state']}" for c in ne])
    new_at = now if set(keys) - set(old.get("keys", [])) else old.get("new_at")
    stars = [dict(code=ev["code"], name=ev["name"], date=ev["date"], react=ev["react"], chg=(ev.get("px") or {}).get("chg"),
                  say=ev["ai_say"], type=ev["ai_type"], fin=ev["ai_fin"], drop=ai_drop(ev), after=ev.get("after", {}),
                  conv=ev.get("ai_conv", []), ref=[dict(title=t, url=u, p=n) for t, u, n in ev.get("ai_ref", [])],
                  docs=[dict(title=x["title"], url=jpx(ev, x), p=n) for x in ev["docs"] for n in ev["ai_src"].get(x["id"], [])])
             for ev in evs.values() if ev.get("ai_star")]
    stars.sort(key=lambda e: (e["date"], e["code"]), reverse=True)
    st = [dict(code=ev["code"], name=ev["name"], date=ev["date"], **{x: ev["st"][x] for x in ("diff", "num", "peer", "caution")},
               docs=[dict(title=x["title"], url=jpx(ev, x), p=n)
                     for x in ev["docs"] for n in ev["st"]["src"].get(x["id"], [])])
          for ev in evs.values() if ev.get("st")]
    st.sort(key=lambda e: (e["date"], e["code"]), reverse=True)
    f.write_text(json.dumps(dict(updated=now, new_at=new_at, keys=keys, days=days, sec=sec, stars=stars, st=st, ne=len(ne)),
                            ensure_ascii=False, indent=1), encoding="utf-8")


def load():
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def save(evs):
    STATE.write_text(json.dumps(evs, ensure_ascii=False, indent=0), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since")
    ap.add_argument("--rescan", action="store_true", help="本文から語を拾い直す")
    a = ap.parse_args()
    now = dt.datetime.now(JST)
    today = now.date()
    hol = kj.holidays()
    evs = load()
    day = dt.date.fromisoformat(a.since) if a.since else today - dt.timedelta(days=LOOKBACK)
    if not a.since and (OUT / "data.json").exists():      # PCが何日も止まっていたら、最後に動いた日まで戻る（TDnetの一覧は約1か月ぶん）
        last_run = dt.date.fromisoformat(json.loads((OUT / "data.json").read_text(encoding="utf-8"))["updated"][:10])
        day = max(min(day, last_run - dt.timedelta(days=1)), today - dt.timedelta(days=29))
    failed = []
    while day <= today:
        items = fj.fetch_day(day.strftime("%Y%m%d"), log=lambda *_: None)
        if not items and kj.is_bday(day, hol):
            failed.append(day.isoformat())
        for it in items:
            k = kind(it["title"])
            if not k or not it["url"]:
                continue
            r = react_day(day, it["time"], hol).isoformat()
            ev = evs.setdefault(f"{it['code']}|{r}", dict(code=it["code"], name=norm(it["name"]), date=day.isoformat(),
                                                         time=it["time"], react=r, docs=[]))
            if all(x["id"] != it["id"] for x in ev["docs"]):
                ev["docs"].append(dict(id=it["id"], code=it["code"], date=day.isoformat(), time=it["time"], kind=k,
                                       title=norm(it["title"]), url=it["url"], retry=True))
        day += dt.timedelta(days=1)
    todo = [d for ev in evs.values() for d in ev["docs"] if d.get("retry") or a.rescan]
    print(f"読む資料 {len(todo)}件")
    with ThreadPoolExecutor(3) as ex:
        for n, _ in enumerate(ex.map(read_doc, todo), 1):
            if n % 100 == 0:
                print(f"  {n}/{len(todo)}")
                save(evs)
    # 構造の違いを拾う前に読んだ資料は、残っている本文から拾う
    for d in (d for ev in evs.values() for d in ev["docs"]):
        if "st" not in d and d.get("file") and (LOCAL / d["file"]).exists():
            d["st"], d["st_n"] = st_passages((LOCAL / d["file"]).read_text(encoding="utf-8", errors="replace").split("\f"))
    save(evs)
    last = today if now.strftime("%H:%M") >= "15:50" else today - dt.timedelta(days=1)
    recent = (today - dt.timedelta(days=45)).isoformat()
    for ev in evs.values():
        if ev["react"] > last.isoformat() or ev["react"] < recent:
            continue
        if not (ai_n(ev) or any(d.get("sec_n") or d.get("err") for d in ev["docs"] if d["kind"] != "成長")):
            continue
        # 初めての会社と、セキュリティで該当した会社・AIの成果があるのに下げた会社（その後の値動きが20営業日ぶん埋まるまで）
        if not ev.get("px") or (((ev.get("judge") or {}).get("verdict") == "該当" or ai_drop(ev)) and "20" not in ev.get("after", {})):
            if ev.get("px_tries", 0) >= 6 and not ev.get("px"):
                continue
            set_price(ev)
            if not ev.get("px"):
                ev["px_tries"] = ev.get("px_tries", 0) + 1
    # 60日より古い会社は、紹介したもの（該当・注目）だけ残す。日ごとの一覧は docs に残る
    old = (today - dt.timedelta(days=60)).isoformat()
    evs = {k: e for k, e in evs.items() if e["date"] >= old or e.get("ai_star") or e.get("st") or (e.get("judge") or {}).get("verdict") == "該当"}
    save(evs)
    import neage          # noqa: PLC0415  neage が run を読むので、ここで読む
    ns = neage.scan(evs)  # data.json の updated より先に書く（Claude の判定は updated を見て始まる）
    print(f"サイゼリヤ型 判定待ち {len(neage.pending(ns))}件 / 続報 {len(neage.follow(ns))}件")
    publish(evs, now.isoformat(timespec="minutes"), market())
    for p in LOCAL.glob("20*"):
        if p.is_dir() and p.name < (today - dt.timedelta(days=KEEP_TEXT_DAYS)).isoformat():
            shutil.rmtree(p)
    docs = [d for ev in evs.values() for d in ev["docs"]]
    print(f"累計 {len(evs)}社 {len(docs)}件 {sum(d.get('pages', 0) for d in docs)}ページ / 読めない {sum(1 for d in docs if d.get('err'))}件"
          f" / AIの成果の候補 {sum(1 for e in evs.values() if ai_n(e))}社"
          f" / セキュリティの判定待ち {sum(1 for e in evs.values() if sec_todo(e) and not e.get('judge'))}社"
          f" / 構造の違いの候補 {sum(1 for d in docs if d.get('st_n') and not d.get('st_done'))}件")
    if failed:
        print("開示一覧が取れなかった日:", failed)
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
