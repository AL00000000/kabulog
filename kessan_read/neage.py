# -*- coding: utf-8 -*-
"""サイゼリヤ型：値上げにあまりにも消極的な会社が下方修正をしたとき、値上げに踏み切る可能性がある（本人の視点 2026-12-31）。

本人の言葉（原文ママ）「サイゼリヤパターン。値上げにあまりにも消極的な会社が下方修正をしたとき、値上げに踏み切る可能性あり。
この視点を必ず確認して。漏れないようになんとかして」

もとの例：サイゼリヤ（7581）2026/4/8 に営業利益の予想を190億→182億円へ下方修正（食材高で粗利率が低下。メニュー価格は維持）→ 7/15 の会見で価格改定に言及
→ 10月に約6年ぶりの値上げ。この例から決めたこと：
- 小さな修正も拾う。お知らせが無く短信の「業績予想からの修正の有無：有」だけのものも拾う
- お知らせのPDFは文字化けで読めないことがある。向きが読めないものは捨てずに Claude の判定へ回す
- 下方修正は1件残らず台帳（neage.json の led）に残し、判定が1件でも抜けると judge.py merge が止まる
- 値上げの合図は何か月も後に、開示でなく会見や報道で出る。候補にした会社は、その後の決算資料とニュース監視（zettai.py）で追う

run.py が毎回 scan() を呼ぶ。  python neage.py backfill … raw_tdnet の一覧から、過去の分をさかのぼって読む
"""
import datetime as dt
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor

import run

STATE = run.HERE / "neage.json"            # {"led": {キー: 下方修正1件}, "cand": {コード: 候補の会社}}
OUT = run.OUT / "neage.json"
WATCHES = run.ROOT / "docs" / "data_zettai" / "watches.json"
WATCH_ID = "saize"
KEEP_DAYS = 400

REV_T = re.compile(r"業績.*(?:修正|差異)|(?:損益|利益|収益|収支)(?:の)?(?:予想|見通し).*(?:修正|差異)|(?:予想|計画|予測).*(?:実績|決算).*差異|見通し.*修正")
REV_S = re.compile(r"業績予想(?:値)?からの(?:修正|変更)の有無[:：]?有")
COST = re.compile(r"(?:原材料|原料|材料|原価|仕入|食材|米|資材|燃料|エネルギー|電気|光熱|物流|運賃|運送|人件費|労務費|賃上げ|賃金|円安|為替|物価|インフレ|コスト|費用|経費|粗利|総利益率|利益率|採算)"
                  r"[^。]{0,30}(?:高騰|上昇|増加|増大|高止まり|高値|悪化|低下|下回|圧迫|嵩|かさ|膨ら|負担)")
PRICE = re.compile(r"価格転嫁|(?:価格|料金|単価|運賃)(?:の)?(?:改定|見直し|適正化|維持|据え?置)|(?:価格|料金)を(?:維持|据え?置|抑)|値上げ|値下げ|低価格|(?:お客様|消費者|顧客)[^。]{0,8}負担|アフォーダブル")
KEEP = re.compile(r"(?:価格|料金|単価)(?:の|を)?(?:維持|据え?置)|低価格|値上げ(?:を|は)?(?:せず|しない|行わ|見送|抑)|(?:お客様|消費者|顧客)[^。]{0,8}負担|アフォーダブル|(?:転嫁|値上げ|価格改定)[^。]{0,20}(?:遅れ|追いつ|進ま|できず|至ら|不十分|困難|難し|限定的|時間を要|間に合)")
OUTLOOK = re.compile(r"予測情報に関する説明|業績予想に関する(?:説明|定性)|今後の見通し|次期の見通し")
UP = re.compile(r"値上げ|(?:価格|料金|運賃)(?:の)?(?:改定|見直し|適正化)|価格転嫁")
NUM = r"[△▲\-−–]?[\d,]+(?:\.\d+)?|―|—|－|-"
JP = re.compile(r"[ぁ-ん]")


def flat(t):
    return re.sub(r"\s+", "", run.norm(t))


def reason(d, f):
    """修正の理由が書いてある所。お知らせは全文、短信は見通しの説明から後ろ（景気の決まり文句の「物価上昇」を拾わないため）"""
    if d["kind"] == "知らせ":
        return f
    ms = [m.start() for m in OUTLOOK.finditer(f) if not re.search(r'[.…・]{4}', f[m.end():m.end() + 40])][-2:]   # 目次は飛ばす
    return "".join(f[i:i + 1200] for i in ms)


def garbled(t):
    """文字化け（ひらがなが極端に少ない）か、文字が取れないPDF"""
    f = flat(t)
    return len(f) < 80 or len(JP.findall(f)) < len(f) * 0.03


def hits(rx, texts, limit):
    out = []
    for t in texts:
        last = -999
        for m in rx.finditer(t):
            if m.start() - last > 130:
                out.append(t[max(0, m.start() - 60):m.end() + 70])
                last = m.start()
            if len(out) >= limit:
                return out
    return out


def direction(raws):
    """下 / 上 / 不明。上は、増減額の行を読めて利益がどれも減っていないときだけ（迷うものは不明にして判定へ回す）"""
    neg = pos = 0
    for t in raws:
        n = run.norm(t)
        for m in re.finditer(r"増\s*減\s*額[^\n\d△▲\-−]*([^\n]*)", n):
            xs = re.findall(NUM, re.sub(r"\([^)]*\)", " ", m.group(1).replace("△ ", "△").replace("▲ ", "▲")))
            xs = [x for x in xs if re.search(r"\d", x)]
            prof = xs[1:] if len(xs) > 1 else []
            if prof:
                if any(x[0] in "△▲-−–" for x in prof):
                    neg += 1
                else:
                    pos += 1
    f = "".join(flat(t) for t in raws)
    if neg or re.search(r"下方修正|前回(?:発表)?予想を下回|予想を下回|計画を下回|想定を下回", f):
        return "下"
    if pos or ("上方修正" in f):
        return "上"
    return "不明"


def text_of(d):
    p = run.LOCAL / d.get("file", "-")
    return p.read_text(encoding="utf-8", errors="replace") if d.get("file") and p.exists() else ""


def look(ev):
    """会社1社・反応日1日分の資料を見て、業績予想の修正なら台帳の1件を返す"""
    docs = [(d, text_of(d)) for d in ev["docs"] if d["kind"] in ("短信", "知らせ", "資料")]
    note = [(d, t) for d, t in docs if d["kind"] == "知らせ" and REV_T.search(d["title"])]
    tan = [(d, t) for d, t in docs if d["kind"] == "短信" and REV_S.search(flat(t))]
    lost = [(d, t) for d, t in docs if d["kind"] == "短信" and garbled(t)]      # 読めない短信は修正の有無が分からないので、捨てずに判定へ
    if not note and not tan and (not lost or re.search(r"ETF|ETN|上場投信|連動型", run.norm(ev["name"] + lost[0][0]["title"]))):
        return None
    src = note + [x for x in docs if x[0]["kind"] == "短信"]
    good = [(d, t) for d, t in src if not garbled(t)]
    readable = [t for d, t in note if not garbled(t)] or [t for _, t in good]
    way = direction(readable) if readable else "不明"
    fl = [flat(t) for _, t in good] + [flat(t) for d, t in docs if d["kind"] == "資料" and not garbled(t)]
    cost = hits(COST, [reason(d, flat(t)) for d, t in good], 5)
    price = hits(KEEP, fl, 5)                          # 値上げに消極的な語はどこにあっても拾う
    price += [q for q in hits(PRICE, [reason(d, flat(t)) for d, t in good], 4)]
    bad = any(garbled(t) for _, t in note) or not good
    if way == "上":
        res = "上方修正"
    elif not cost and not price and not bad:
        res = "費用増の記載なし"
    else:
        res = "判定待ち"
    return dict(code=ev["code"], name=ev["name"], date=ev["date"], time=ev["time"], react=ev["react"], way=way, res=res, bad=bad,
                cost=cost, price=price, docs=[dict(id=d["id"], title=d["title"], url=run.jpx(ev, d), file=d.get("file")) for d, _ in src])


def load():
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"led": {}, "cand": {}}


def save(st):
    cut = (dt.date.today() - dt.timedelta(days=KEEP_DAYS)).isoformat()
    st["led"] = {k: v for k, v in sorted(st["led"].items(), key=lambda x: x[1]["date"], reverse=True) if v["date"] >= cut or v["res"] == "候補"}
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=0), encoding="utf-8")


def scan(evs):
    st = load()
    for k, ev in evs.items():
        if any(d.get("retry") for d in ev["docs"]) and k not in st["led"]:
            pass                                       # 一部が読めなくても、読めた分で見る（次の実行で増えれば更新）
        n = look(ev)
        old = st["led"].get(k)
        if n and (not old or (old["res"] in ("判定待ち", "費用増の記載なし", "上方修正") and (len(n["docs"]) > len(old["docs"]) or old["bad"] and not n["bad"]))):
            st["led"][k] = n
        # 候補の会社のその後の資料に、値上げの語があれば続報として判定へ回す
        c = st["cand"].get(ev["code"])
        if c and ev["react"] > c["react"] and k not in c["seen"]:
            q = hits(UP, [flat(text_of(d)) for d in ev["docs"]], 6)
            if q:
                c["todo"][k] = dict(date=ev["date"], q=q, docs=[dict(title=d["title"], url=run.jpx(ev, d), file=d.get("file")) for d in ev["docs"]])
    save(st)
    publish(st)
    return st


def pending(st):
    return {k: e for k, e in st["led"].items() if e["res"] == "判定待ち"}


def follow(st):
    return {f"{c}>{k}": (e, t) for c, e in st["cand"].items() for k, t in e["todo"].items()}


def todo_lines(st, cap):
    p, f = pending(st), follow(st)
    L = [f"\n=== サイゼリヤ型の判定（下方修正・全件に答える）{len(p)}件 ==="]
    for k, e in p.items():
        L.append(f"\n## {k} {e['name']} {cap(e)} {e['date']}発表 向き:{e['way']}" + ("　※お知らせのPDFが文字化け。短信か、PDFを画像にして読む" if e["bad"] else ""))
        L += [f"  {d['title']} | 本文 local/{d['file']} | {d['url']}" for d in e["docs"]]
        L += [f"    費用 {q}" for q in e["cost"]] + [f"    価格 {q}" for q in e["price"]]
    L.append(f"\n=== サイゼリヤ型の候補の続報（値上げの記述）{len(f)}件 ===")
    for k, (e, t) in f.items():
        L.append(f"\n## {k} {e['name']} {cap(e)} {t['date']} これまで:{e['state']}")
        L += [f"  {d['title']} | 本文 local/{d['file']} | {d['url']}" for d in t["docs"]] + [f"    {q}" for q in t["q"]]
    return L, len(p), len(f)


NEED = ("cut", "stance", "room", "sign", "caution", "src")


def merge(js, final):
    """neage: {キー: {"verdict": "候補|違う", "why": 違う理由, 候補なら cut・stance・room・sign・caution・src}}  neage_up: {キー: {"state": "まだ|言及|決定", "text": 一言}}"""
    st = load()
    a, b = js.get("neage", {}), js.get("neage_up", {})
    miss = [k for k in pending(st) if k not in a] + [k for k in follow(st) if k not in b]
    if miss and final:
        raise SystemExit(f"サイゼリヤ型の判定が {len(miss)}件抜けている（全件に答える）: {miss[:30]}")
    for k, j in a.items():
        e = st["led"][k]
        if j.get("verdict") == "違う" and j.get("why"):
            e.update(res="違う", why=j["why"])
        elif j.get("verdict") == "候補" and all(j.get(x) for x in NEED) and all(len(x) == 3 and str(x[1]).startswith("https://") for x in j["src"]):
            e.update(res="候補", why=j["stance"])
            old = st["cand"].get(e["code"], {})
            st["cand"][e["code"]] = dict(code=e["code"], name=e["name"], date=e["date"], react=e["react"], news=j.get("news") or [e["name"]], **{x: j[x] for x in NEED},
                                         state=j.get("state", old.get("state", "まだ")), log=old.get("log", []), seen=old.get("seen", []), todo={})
        else:
            raise SystemExit(f"neage の書き方が違う（候補は {NEED} が全部必要、違うは why が必要）: {k}")
    for k, j in b.items():
        c, kk = k.split(">", 1)
        if kk not in st["cand"][c]["todo"]:            # 途中で止まって、同じファイルでやり直したとき
            continue
        if j.get("state") not in ("まだ", "言及", "決定") or not j.get("text"):
            raise SystemExit(f"neage_up は state（まだ・言及・決定）と text: {k}")
        e = st["cand"][c]
        t = e["todo"].pop(kk)
        e["seen"].append(kk)
        e["state"] = max(e["state"], j["state"], key=("まだ", "言及", "決定").index)
        e["log"].append([t["date"], j["state"], j["text"], t["docs"][0]["url"]])
    for c, why in js.get("neage_off", {}).items():
        st["cand"].pop(c, None)
        for e in st["led"].values():
            if e["code"] == c and e["res"] == "候補":
                e.update(res="違う", why=why)
    save(st)
    watch(st)
    publish(st)


def watch(st):
    """候補の会社の「値上げ」の報道を、ニュース監視（30分ごと・Discord通知）で追う。監視の1件にまとめる"""
    d = json.loads(WATCHES.read_text(encoding="utf-8"))
    old = next((w for w in d["watches"] if w["id"] == WATCH_ID), None)
    cs = [c for c in st["cand"].values() if c["state"] != "決定"]
    d["watches"] = [w for w in d["watches"] if w["id"] != WATCH_ID]
    if cs:
        ns = [n for c in cs for n in c["news"]]          # news … 報道で使われる呼び名（店名など）。短すぎる略称は入れない
        d["watches"].append(dict(
            id=WATCH_ID, name="サイゼリヤ型（値上げに消極的で下方修正した会社）", codes={n: c["code"] for c in cs for n in c["news"]},
            queries=["(値上げ OR 価格改定) (" + " OR ".join(f'"{n}"' for n in ns[i:i + 8]) + ")" for i in range(0, len(ns), 8)],
            rules=[f"{n.replace(' ', '')} 値上げ|価格改定|価格を改定|価格見直し|料金改定|価格転嫁" for n in ns],
            what="値上げに消極的なまま下方修正をした会社が、値上げに動いたら知らせる（サイゼリヤと同じ流れ）。\n会社は「決算資料の全読み」の「値上げに動くかも」から自動で入れ替わる。\n監視中：" + "、".join(c["name"] for c in cs),
            added=(old or {}).get("added", dt.date.today().isoformat())))
    WATCHES.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def publish(st):
    now = dt.datetime.now(run.JST).isoformat(timespec="minutes")
    led = [e for e in st["led"].values() if e["res"] != "上方修正"]
    cnt = {r: sum(1 for e in st["led"].values() if e["res"] == r) for r in ("候補", "違う", "費用増の記載なし", "判定待ち", "上方修正")}
    cand = sorted(st["cand"].values(), key=lambda c: (("まだ", "決定", "言及").index(c["state"]), c["date"]), reverse=True)   # 値上げに動き始めた会社が先
    OUT.write_text(json.dumps(dict(
        updated=now, since=min((e["date"] for e in st["led"].values()), default=None), cnt=cnt,
        cand=[{x: c[x] for x in ("code", "name", "date", "react", "cut", "stance", "room", "sign", "caution", "src", "state", "log")} for c in cand],
        led=[[e["date"], e["code"], e["name"], e["way"], e["res"], e.get("why", ""), e["docs"][0]["url"]] for e in sorted(led, key=lambda e: e["date"], reverse=True)]),
        ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def backfill():
    hol = run.kj.holidays()
    evs = run.load()
    st = load()
    new = {}
    for f in sorted((run.ROOT / "raw_tdnet").glob("20*.json")):
        js = json.loads(f.read_text(encoding="utf-8"))
        day = dt.date(int(f.stem[:4]), int(f.stem[4:6]), int(f.stem[6:]))
        for it in js if isinstance(js, list) else js.get("items", []):
            k = run.kind(it["title"])
            if k not in ("短信", "知らせ") or not it["url"] or (k == "知らせ" and not REV_T.search(run.norm(it["title"]))):
                continue
            r = run.react_day(day, it["time"], hol).isoformat()
            ev = new.setdefault(f"{it['code']}|{r}", dict(code=it["code"], name=run.norm(it["name"]), date=day.isoformat(), time=it["time"], react=r, docs=[]))
            had = next((d for e in [evs.get(f"{it['code']}|{r}")] if e for d in e["docs"] if d["id"] == it["id"] and text_of(d)), None)
            d = had or dict(id=it["id"], code=it["code"], date=day.isoformat(), time=it["time"], kind=k, title=run.norm(it["title"]), retry=True,
                            url=f"https://www2.jpx.co.jp/disc/{it['code']}0/{it['url'].rsplit('/', 1)[-1]}")
            ev["docs"].append(d)
    todo = [d for e in new.values() for d in e["docs"] if d.get("retry")]
    print(f"{len(new)}社 読む {len(todo)}件", flush=True)
    with ThreadPoolExecutor(4) as ex:
        for n, _ in enumerate(ex.map(run.read_doc, todo), 1):
            if n % 200 == 0:
                print(n, flush=True)
    print("読めない", sum(1 for d in todo if d.get("err")), flush=True)
    for k, ev in new.items():
        n = look(ev)
        if n and k not in st["led"]:
            st["led"][k] = n
    save(st)
    publish(st)
    print(json.loads(OUT.read_text(encoding="utf-8"))["cnt"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["backfill"]:
        backfill()
