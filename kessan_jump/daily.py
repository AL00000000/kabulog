"""毎営業日 16:30: その日が反応日の決算で +10%以上上げた銘柄を探して一覧に足し、通知文(latest.txt/json)を書く。

1. 株探の開示一覧(決算)から「前営業日の大引け以降〜今日の大引け前」に出た決算短信を集める
2. その銘柄の日足を Yahoo から取り直し、build.py と同じ定義で判定
3. 判定待ちの銘柄の日足も取り直す(3か月後の判定を進めるため)
4. build.main() → docs/data_kessanjump/data.json、latest.txt / latest.json
使い方: python daily.py [--date YYYY-MM-DD]  (--date で過去の日をやり直す・株探は15か月分まで)
"""
import datetime as dt
import json
import re
import sys
import time
from html import unescape
from pathlib import Path

import requests

import build
import fetch_bars
import fetch_ir

HERE = Path(__file__).parent
CACHE = HERE / "cache"
DOCS = HERE.parent / "docs"
OUTD = DOCS / "data_kessanjump"
JST = dt.timezone(dt.timedelta(hours=9))
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
PAGE = "https://al00000000.github.io/kabulog/kessanjump.html"


def holidays():
    p = DOCS / "holidays.json"
    try:
        h = json.loads(p.read_text(encoding="utf-8"))
        return set(h["dates"] if isinstance(h, dict) else h)
    except Exception:
        return set()


def is_bday(d: dt.date, hol) -> bool:
    return d.weekday() < 5 and d.isoformat() not in hol and not (d.month == 1 and d.day <= 3) and not (d.month == 12 and d.day == 31)


def prev_bday(d: dt.date, hol) -> dt.date:
    d -= dt.timedelta(days=1)
    while not is_bday(d, hol):
        d -= dt.timedelta(days=1)
    return d


def kabutan_list(day: dt.date) -> list[list[str]]:
    """株探 開示一覧(決算)のその日の決算短信: [code, name, 'YYYY-MM-DD HH:MM', title]"""
    ds = day.strftime("%Y%m%d")
    rows, n, last = [], 1, 1
    while n <= last:
        t = None
        for k in range(4):
            try:
                r = requests.get(f"https://kabutan.jp/disclosures/?kubun=kgh&date={ds}&page={n}", headers=H, timeout=30)
                if r.status_code == 200:
                    t = r.text
                    break
            except requests.RequestException:
                pass
            time.sleep(5 * (k + 1))
        if t is None:
            raise RuntimeError(f"株探の開示一覧 {ds} p{n} の取得に失敗")
        last = max([last] + [int(x) for x in re.findall(r"kubun=kgh&amp;date=\d+&amp;page=(\d+)", t)] +
                   [int(x) for x in re.findall(r"date=\d+&page=(\d+)", t)])
        for tr in re.findall(r"<tr>.*?</tr>", t, re.S):
            m = re.search(r'/stock/\?code=(\w+)".*?<th scope="row"[^>]*>(.*?)</th>\s*<td[^>]*>(.*?)</td>\s*<td[^>]*>(.*?)</td>'
                          r'.*?target="pdf">(.*?)<.*?datetime="([^"]+)"', tr, re.S)
            if m:
                title = unescape(m[5]).strip()
                if build.is_tanshin(title):
                    rows.append([m[1], unescape(m[2]).strip(), m[6][:16].replace("T", " "), title])
        n += 1
        time.sleep(3)
    return rows


def kabutan_daily(code: str):
    """株探の日足(約300営業日・分割未調整): [[日付, 始, 高, 安, 終, 出来高]]"""
    for k in range(3):
        try:
            r = requests.get(f"https://kabutan.jp/stock/read?c={code}&m=1&k=1", headers=H, timeout=30)
            if r.status_code == 200:
                out = []
                for line in r.text.splitlines()[1:]:
                    f = line.split(",")
                    if len(f) > 5 and f[0].isdigit() and f[4]:
                        d = f"{f[0][:4]}-{f[0][4:6]}-{f[0][6:8]}"
                        out.append([d, int(f[1]) / 10, int(f[2]) / 10, int(f[3]) / 10, int(f[4]) / 10, int(f[5] or 0)])
                return sorted(out)
        except (requests.RequestException, ValueError):
            pass
        time.sleep(5)
    return None


def patch_with_kabutan(code: str, day: str) -> bool:
    """Yahoo に day の足が無ければ株探の日足で足す(Yahoo の最後の日の終値で分割の倍率を合わせる)。足せたら True"""
    bars = fetch_bars.load(code)
    if bars and bars[-1][0] >= day:
        return True
    kb = kabutan_daily(code)
    time.sleep(3)
    if not kb:
        return False
    kd = {b[0]: b for b in kb}
    if bars:
        base = bars[-1]
        if base[0] not in kd:
            return False
        f = base[4] / kd[base[0]][4]
    else:
        f = 1.0
    add = [[b[0], round(b[1] * f, 2), round(b[2] * f, 2), round(b[3] * f, 2), round(b[4] * f, 2), int(b[5] / f)]
           for b in kb if (not bars or b[0] > bars[-1][0]) and b[0] <= day and b[4]]
    bars += add
    (fetch_bars.OUT / f"{code}.json").write_text(json.dumps(bars), encoding="utf-8")
    return bool(bars) and bars[-1][0] == day


def fmt_yen(v):
    return f"{v:,.0f}円" if v >= 100 else f"{v:,.1f}円"


def write_latest(day: str, hits: list[dict], err: str | None, mats: dict | None = None):
    d = dt.date.fromisoformat(day)
    head = f"【決算で+10%】{d.year}/{d.month}/{d.day}"
    if err:
        text = f"{head}：取得に失敗しました（{err}）\n{PAGE}"
    elif not hits:
        text = f"{head}：該当なし\n定義：決算発表前の終値→反応日の終値が+10%以上（20営業日平均売買代金30億円以上）\n{PAGE}"
    else:
        lines = [f"{head}：{len(hits)}銘柄"]
        for r in sorted(hits, key=lambda r: -r["r1"]):
            a = r["ann"]
            lines.append(f"・{r['code']} {r['name']}　{r['r1']:+.1f}%（{fmt_yen(r['prev'])}→{fmt_yen(r['close'])}）"
                         f"・発表 {int(a[5:7])}/{int(a[8:10])} {a[11:16]}・{r['title']}・時価総額 {build.fmt_oku(r.get('mcap_react') or build.mcap(r['close'], r['code']))}・20日平均売買代金 {r['val']:.1f}億円")
            w = (mats or {}).get(f"{r['code']}|{r['react']}", {})
            if w.get("why"):
                lines.append(f"　きっかけ（確度{w.get('conf') or '?'}）：{w.get('good') or w['why']}")
        if mats is not None:
            lines.append("※きっかけは決算の資料をClaudeが前回の資料と読み比べたもの（推測を含む）")
        lines.append("定義：決算発表前の終値→反応日の終値が+10%以上（20営業日平均売買代金30億円以上）")
        lines.append("※3か月後（次の決算の前まで）に+20%以上かどうかは、判定日が来たら一覧に出ます")
        lines.append(PAGE)
        text = "\n".join(lines)
    OUTD.mkdir(parents=True, exist_ok=True)
    (OUTD / "latest.txt").write_text(text + "\n", encoding="utf-8")
    js = dict(date=day, generated=dt.datetime.now(JST).strftime("%Y-%m-%d %H:%M"), error=err,
              hits=[{k: r.get(k) for k in ("code", "name", "ann", "title", "react", "prev", "close", "r1", "val", "mcap_react")} for r in hits],
              text=text, page=PAGE, why_done=mats is not None)
    (OUTD / "latest.json").write_text(json.dumps(js, ensure_ascii=False, indent=1), encoding="utf-8")
    print(text)


def main():
    hol = holidays()
    if "--date" in sys.argv:
        day = dt.date.fromisoformat(sys.argv[sys.argv.index("--date") + 1])
    else:
        day = dt.datetime.now(JST).date()
    if not is_bday(day, hol):
        print("休場日", day)
        return 0
    pday = prev_bday(day, hol)
    ds = day.isoformat()
    err = None
    try:
        lst = kabutan_list(pday) + kabutan_list(day)
    except Exception as e:
        write_latest(ds, [], str(e))
        return 1
    # その日が反応日になる決算短信
    cand = {}
    for code, name, when, title in lst:
        wd = when[:10]
        if (wd == pday.isoformat() and when[11:16] >= build.close_time(wd)) or (wd == ds and when[11:16] < build.close_time(wd)):
            cand.setdefault(code, (name, when, title))
    # 追跡中の銘柄に開示を足す(次の決算の判定に使う)
    extra = build.load_extra()
    tracked = {p.stem for p in (CACHE / "ir").glob("*.json")} | set(extra)
    names_p = CACHE / "names.json"
    names = json.loads(names_p.read_text(encoding="utf-8")) if names_p.exists() else {}
    for code, name, when, title in lst:
        if code in tracked or code in cand:
            ev = extra.setdefault(code, [])
            if [when, title] not in ev:
                ev.append([when, title])
            names.setdefault(code, name)
    # 候補と判定待ちの日足を取り直す
    old = json.loads((OUTD / "data.json").read_text(encoding="utf-8")) if (OUTD / "data.json").exists() else {"rows": []}
    pend = {r["code"] for r in old["rows"] if r["status"] == "判定待ち"}
    need = sorted(set(cand) | pend)
    fetch_bars.fetch_many(need, refresh=True)
    for c in need:
        patch_with_kabutan(c, ds)
    missing = [c for c in cand if not any(b[0] == ds for b in fetch_bars.load(c))]
    if missing and cand:
        print("当日の足がまだ無い:", missing)
        if len(missing) == len(cand):
            err = "今日の株価がまだ取れない"
    # 初めての銘柄は IRBANK から過去の開示も取る(次の決算の判定のため)
    hits_codes = []
    for c in cand:
        b = fetch_bars.load(c)
        dd = [x[0] for x in b]
        if ds in dd:
            i = dd.index(ds)
            if i > 0 and b[i][4] / b[i - 1][4] - 1 >= build.R1 - 1e-9:
                hits_codes.append(c)
    for c in hits_codes:
        if not (CACHE / "ir" / f"{c}.json").exists():
            rows = fetch_ir.fetch(c)
            if rows is not None:
                (CACHE / "ir" / f"{c}.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
            time.sleep(3)
    (CACHE / "events_extra.json").write_text(json.dumps(extra, ensure_ascii=False), encoding="utf-8")
    names_p.write_text(json.dumps(names, ensure_ascii=False), encoding="utf-8")
    build._extra = None
    rows, _ = build.main()
    hits = [r for r in rows if r["react"] == ds]
    write_latest(ds, hits, err)
    return 0


if __name__ == "__main__":
    sys.exit(main())
