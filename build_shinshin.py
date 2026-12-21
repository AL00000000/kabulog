# -*- coding: utf-8 -*-
"""新新高値: 上場来高値を更新した銘柄のうち、ひとつ前の上場来高値が6か月以上前のものだけを残す。

本人の定義(2026-12-06):
  まず上場来高値を出す。その上場来高値が今日から半年以内にも更新されていた場合は省く
  (例: 1週間前に上場来高値をつけていて、それをまた抜いたもの)。
  → 「直前の上場来高値の日付」が判定日の6か月前より前なら新新高値。

母集団(本人の指定・2026-12-07): 20営業日平均売買代金 30億円以上。
  平均は「判定日より前の20営業日」の 終値×出来高(Yahoo日足)の平均。場中の11時版と引け後の確定版で同じ値になるよう当日は入れない。
入力: fetch_newhigh.py の docs/data_newhigh/YYYY-MM-DD.json(その日の52週新高値。当日売買代金10億円以上が前提だが
  20日平均30億円以上の銘柄が当日10億円未満になることはまれなので、その取りこぼしは許容)
判定: 各銘柄の2000年からの日足(Yahoo・分割調整済み)を1本で取り、自前で上場来高値と前回の日を出す。
  - 以前は「日足1年(cache_bars)+月足(cache_bars_mo)」を継ぎ合わせていたが、取った日の間に株式分割が
    あると物差しがずれて誤判定した(2026-09の秋田銀8343が9回出ていた)。必ずこの1本で判定する
  - 新高値タブの ath は月足の無い銘柄で None のまま残るので使わない(取りこぼす)
  - 同値に並んだだけの日は更新に数えない(新高値タブは同値も上場来に含めている)
出力: docs/data_shinshin/data.json と latest.txt / latest.json(muse が平日11:30に読む)
  py build_shinshin.py         引け後の確定版。記録のある全日付を作り直す(平日16:20)
  py build_shinshin.py --live  場中の速報(平日10:50)。株探の1分足で当日のここまでの高値を見て判定し、
                               data.json の当日分に live(データ時刻)付きで入れる。16:20の確定版で上書きされる
  場中版の候補 = 直近20営業日の株探売買代金ランキング(上位500)に一度でも入った銘柄。
  20日平均30億円以上なら毎日ほぼ上位500(500位≒14億円)に入るので、ここから漏れることはまずない
"""
from __future__ import annotations

import datetime as dt
import json
import re
import statistics
import sys
import threading
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
NH = BASE / "docs" / "data_newhigh"
OUT = BASE / "docs" / "data_shinshin" / "data.json"
NEW = OUT.parent / "new.json"        # タブのNEW判定用の小さいファイル
LONG = BASE / "cache_bars_long"
MONTHS = 6                 # 通知(latest.txt / latest.json)に使う条件
TIERS = (6, 3, 1)          # 画面で選べる条件(か月)。1か月・3か月は本人の指示で追加(2026-12-16)。行には一番長く満たす条件を tier に入れる
MIN_AVG = 3000          # 20営業日平均売買代金の足切り(百万円)=30億円
AVG_N = 20
RANK = BASE / "docs" / "data"
MARKETS = ("東Ｐ", "東Ｓ", "東Ｇ")
READ_URL = "https://kabutan.jp/stock/read?c={c}&m=4&k=1"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
URL = "https://query1.finance.yahoo.com/v8/finance/chart/{c}.T?period1=946684800&period2={b}&interval=1d"
URL3 = "https://query1.finance.yahoo.com/v8/finance/chart/{c}.T?range=3mo&interval=1d"


def months_before(d: dt.date, n: int) -> dt.date:
    y, m = d.year, d.month - n
    while m <= 0:
        y, m = y - 1, m + 12
    for day in range(d.day, 0, -1):
        try:
            return dt.date(y, m, day)
        except ValueError:
            continue
    return dt.date(y, m, 1)


def tier_of(day: str, when: str):
    """前回の上場来高値の日 when が、day の何か月前以前か。6/3/1 の一番長いもの。1か月以内なら None"""
    d = dt.date.fromisoformat(day)
    return next((m for m in TIERS if when <= months_before(d, m).isoformat()), None)


def notice(v: dict) -> dict:
    """通知用に6か月以上の行だけへ絞る(画面用の rows は1か月以上を全部持っている)"""
    six = lambda rows: [r for r in rows if r.get("tier", MONTHS) >= MONTHS]
    out = {**v, "rows": six(v["rows"])}
    if v.get("since_prev"):
        out["since_prev"] = {**v["since_prev"], "rows": six(v["since_prev"]["rows"])}
    return out


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _yahoo(url):
    """場中に取ると当日の途中の足が入るので、15:45より前は当日の足を捨てる(キャッシュに途中の値を残さない)"""
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
    today = now.date().isoformat() if now.strftime("%H:%M") < "15:45" else "9999"
    d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30))
    r = (d.get("chart") or {}).get("result") or []
    bars = []
    if r and r[0].get("timestamp"):
        q = r[0]["indicators"]["quote"][0]
        for k, ts in enumerate(r[0]["timestamp"]):
            day = time.strftime("%Y-%m-%d", time.gmtime(ts + 9 * 3600))
            if q["close"][k] and q["high"][k] and day != today:
                bars.append([day, q["high"][k], q["close"][k], q["volume"][k] or 0])
    return bars


def fetch_long(need: dict[str, str]):
    """need = {コード: 判定に要る最終日}。その日まで入っていなければ足す。
    キャッシュは [日付, 高値, 終値, 出来高]。直近3か月だけ取って日付でマージし(取得元が直近1日を落とすことがあるため置き換えない)、
    重なる日の終値が1%以上ずれていたら株式分割などで物差しが変わったとみて2000年から取り直す"""
    LONG.mkdir(exist_ok=True)
    todo = []
    for c, last in need.items():
        old = load(LONG / f"{c}.json") or {}
        if (old.get("last") or "") < last or not old.get("bars") or len(old["bars"][-1]) < 4:
            todo.append(c)
    if todo:
        print(f"日足を取得 {len(todo)}銘柄", flush=True)
    lock = threading.Lock()

    def work():
        while True:
            with lock:
                if not todo:
                    return
                c = todo.pop()
            for t in range(4):
                try:
                    old = (load(LONG / f"{c}.json") or {}).get("bars") or []
                    bars = None
                    if old and len(old[-1]) >= 4:
                        new = _yahoo(URL3.format(c=c))
                        oc = {b[0]: b[2] for b in old}
                        ov = [(oc[b[0]], b[2]) for b in new if b[0] in oc]
                        if new and ov and all(abs(x / y - 1) < 0.01 for x, y in ov):
                            m = {b[0]: b for b in old}
                            m.update({b[0]: b for b in new})
                            bars = [m[k] for k in sorted(m)]
                    if bars is None:
                        bars = _yahoo(URL.format(c=c, b=int(time.time())))
                    if bars:
                        (LONG / f"{c}.json").write_text(json.dumps({"last": bars[-1][0], "bars": bars}), encoding="utf-8")
                    break
                except Exception:  # noqa: BLE001
                    time.sleep(3 * (t + 1))

    ts = [threading.Thread(target=work) for _ in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]


def clean(bars):
    """Yahooの壊れた足(桁違い・1〜2日だけ1/10等)を除く。前後5本の終値の中央値の両方から50%以上外れ、
    前後の中央値どうしは30%以内なら異常値(新高値タブと同じ考え方)。高値が終値の1.5倍超の足も除く"""
    cl = [b[2] for b in bars]
    out = []
    for i, b in enumerate(bars):
        pre, post = cl[max(0, i - 5):i], cl[i + 1:i + 6]
        if len(pre) >= 3 and len(post) >= 3:
            pm, nm = statistics.median(pre), statistics.median(post)
            if abs(b[2] / pm - 1) > 0.5 and abs(b[2] / nm - 1) > 0.5 and abs(pm / nm - 1) < 0.3:
                continue
        if b[1] > b[2] * 1.5:
            continue
        out.append(b)
    return out


_CACHE: dict[str, list] = {}


def judge(code: str, day: str):
    """day に上場来高値を更新したなら (前回の上場来高値, つけた日, 当日高値)。更新でなければ False、判定不能なら None"""
    bars = bars_of(code)
    today = next((b for b in bars if b[0] == day), None)
    before = [b for b in bars if b[0] < day]
    if not today or not before:
        return None
    top = max(b[1] for b in before)
    if today[1] <= top:          # 同値に並んだだけは更新に数えない
        return False
    first = next(b for b in before if b[1] == top)
    return top, first[0], today[1]


def bars_of(code):
    if code not in _CACHE:
        _CACHE[code] = clean((load(LONG / f"{code}.json") or {}).get("bars", []))
    return _CACHE[code]


def avg_value(code: str, day: str):
    """day より前の20営業日の 終値×出来高 の平均(百万円)。5日分も無ければ None(上場直後)"""
    b = [x for x in bars_of(code) if x[0] < day][-AVG_N:]
    if len(b) < 5 or any(len(x) < 4 for x in b):
        return None
    return sum(x[2] * x[3] for x in b) / len(b) / 1e6


PAGE = "https://al00000000.github.io/kabulog/shinshin.html"


def write_latest(day: str, v: dict, live: str | None = None):
    """muse など外部のAIが毎日読む用。最新日だけの latest.json と、そのまま通知に使える latest.txt"""
    def fmt(x, dg=0):
        return "—" if x is None else f"{x:,.{dg}f}"
    md = lambda d: f"{int(d[:4])}/{int(d[5:7])}/{int(d[8:10])}"
    head = f"【新新高値・速報】{md(day)} {live}時点" if live else f"【新新高値】{md(day)}"
    v = notice(v)
    lines = [f"{head}（上場来高値 {v['ath']}銘柄のうち {len(v['rows'])}銘柄）"]
    if not v["rows"]:
        lines.append("該当なし（上場来高値の銘柄はすべて直近6か月以内にも上場来高値を更新していた）")
    for r in v["rows"]:
        lines.append(f"・{r['code']} {r['name']}　前回の上場来高値 {md(r['prev_ath_date'])}（{r['gap_months']:.1f}か月ぶり）"
                     f"・更新幅 +{r['break_pct']:.2f}%・{'現在値' if live else '終値'} {fmt(r['close'], 1 if (r['close'] or 0) % 1 else 0)}円"
                     f"（前日比 {'+' if (r['chg'] or 0) >= 0 else ''}{fmt(r['chg'], 2)}%）・20日平均売買代金 {fmt((r.get('avg20') or 0) / 100, 1)}億円")
    sp = v.get("since_prev")
    if live and sp and sp.get("day"):
        after = f"{sp['after']}の速報より後" if sp.get("after") else "全日（その日は11時の速報が出ていない）"
        lines.append(f"■ 前営業日 {md(sp['day'])} の{after}に新新高値になった銘柄（{md(sp['day'])}の終値で判定）：{len(sp['rows'])}銘柄")
        if not sp["rows"]:
            lines.append("なし")
        for r in sp["rows"]:
            lines.append(f"・{r['code']} {r['name']}　前回の上場来高値 {md(r['prev_ath_date'])}（{r['gap_months']:.1f}か月ぶり）"
                         f"・更新幅 +{r['break_pct']:.2f}%・終値 {fmt(r['close'], 1 if (r['close'] or 0) % 1 else 0)}円"
                         f"（前日比 {'+' if (r['chg'] or 0) >= 0 else ''}{fmt(r['chg'], 2)}%）・20日平均売買代金 {fmt((r.get('avg20') or 0) / 100, 1)}億円")
    lines.append("定義：上場来高値を更新した銘柄のうち、ひとつ前の上場来高値が6か月以上前のもの（母集団は20営業日平均売買代金30億円以上）")
    if live:
        lines.append(f"※場中の速報（株探の1分足 {live} まで）。高値はここまでのザラ場高値。引け後16:20に確定版で置き換わる")
    lines.append(PAGE)
    text = "\n".join(lines) + "\n"
    (OUT.parent / "latest.txt").write_text(text, encoding="utf-8")
    (OUT.parent / "latest.json").write_text(json.dumps({"date": day, "live": live, "ath": v["ath"], "count": len(v["rows"]),
                                                        "since_prev": v.get("since_prev") if live else None,
                                                        "rows": v["rows"], "text": text, "page": PAGE},
                                                       ensure_ascii=False, indent=1), encoding="utf-8")


def row_of(code, name, market, day, j, close, chg, value, avg):
    val, when, high = j
    return {
        "code": code, "name": name, "market": market,
        "close": close, "chg": chg, "value": value, "avg20": round(avg, 0),
        "high": round(high, 1), "prev_ath": round(val, 1), "prev_ath_date": when,
        "gap_months": round((dt.date.fromisoformat(day) - dt.date.fromisoformat(when)).days / 30.44, 1),
        "break_pct": round((high / val - 1) * 100, 2), "tier": tier_of(day, when),
    }


def add_since(days: dict):
    """各行に「突破から現在まで」の騰落率を入れる(本人の指示 2026-12-17)。
    起点 = 前回の上場来高値(抜いた価格・本人の選択)、終点 = 最新の終値。どちらも今の日足(分割調整済み)で取り直す"""
    rows = [(k, r) for k, v in days.items() for r in v.get("rows", [])]
    if not rows:
        return
    last = max(days)
    fetch_long({r["code"]: last for _, r in rows})
    _CACHE.clear()
    for k, r in rows:
        bars = bars_of(r["code"])
        if not bars:
            continue
        j = judge(r["code"], k)
        base = j[0] if j else r.get("prev_ath")
        if not base:
            continue
        r["now"] = round(bars[-1][2], 1)
        r["now_date"] = bars[-1][0]
        r["since_pct"] = round((bars[-1][2] / base - 1) * 100, 2)


def mark_new(days, updated):
    """タブのNEW用。前回の保存より後に新しい銘柄が載ったときだけ new_at を進める(本人の指示 2026-12-21)。

    条件は画面の既定と同じ1か月以上。速報(10:50)で出た銘柄が確定版(16:20)に残っても、もう一度NEWにはしない。
    """
    prev = load(NEW) or {}
    since, seen = prev.get("updated") or updated, set(prev.get("keys") or [])
    keys = {f"{d} {r['code']}" for d, v in days.items() if d >= since for r in v.get("rows", [])}
    new_at = prev.get("new_at") or ""
    if keys - seen:
        new_at = f"{updated} {dt.datetime.now():%H:%M}"
    keep = sorted(k for k in keys | seen if k.startswith(updated))
    NEW.write_text(json.dumps({"updated": updated, "new_at": new_at, "keys": keep}, ensure_ascii=False), encoding="utf-8")


def save(days, updated, recon, live=None):
    OUT.parent.mkdir(parents=True, exist_ok=True)
    mark_new(days, updated)
    OUT.write_text(json.dumps({"updated": updated, "live": live, "months": MONTHS, "tiers": list(TIERS), "min_avg": MIN_AVG,
                               "reconstructed": recon, "days": days},
                              ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main() -> int:
    dates = sorted(p.stem for p in NH.glob("*.json") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", p.stem))
    src = {day: load(NH / f"{day}.json") for day in dates}
    # 上場来高値は52週新高値の中からしか出ないので、新高値リストの全銘柄を自前で判定する
    need: dict[str, str] = {}
    for day, d in src.items():
        for s in d.get("stocks", []):
            need[s["code"]] = max(need.get(s["code"], ""), day)
    fetch_long(need)
    days, recon = {}, []
    for day in dates:
        d = src[day]
        if d.get("reconstructed"):
            recon.append(day)
        cut = months_before(dt.date.fromisoformat(day), MONTHS).isoformat()
        rows, n_ath, n_unk, athc = [], 0, 0, []
        for s in d.get("stocks", []):
            avg = avg_value(s["code"], day)
            j = judge(s["code"], day)
            if j:                    # 履歴の銘柄がこの日も上場来高値かを画面で光らせる用(母集団の足切り前)
                athc.append(s["code"])
            if avg is None or avg < MIN_AVG:
                continue
            if j is None:
                n_unk += 1
                continue
            if j is False:
                continue
            n_ath += 1
            if not tier_of(day, j[1]):
                continue
            rows.append(row_of(s["code"], s.get("name"), s.get("market"), day, j,
                               s.get("close"), s.get("change_pct"), s.get("value"), avg))
        rows.sort(key=lambda r: -(r["gap_months"] or 0))
        days[day] = {"rows": rows, "ath": n_ath, "cut": cut, "unknown": n_unk, "ath_codes": sorted(athc)}
    if not days:
        print("新高値の記録が無い", file=sys.stderr)
        return 1
    old = load(OUT) or {}
    # 11時の速報で通知した銘柄と、そのとき足した「前営業日11時以降」の分は確定版に置き換えても残す
    for k, v in (old.get("days") or {}).items():
        if k in days:
            snap = v.get("live_snap") or ({"time": v["live"], "codes": [r["code"] for r in v.get("rows", [])]} if v.get("live") else None)
            if snap:
                days[k]["live_snap"] = snap
            if v.get("since_prev"):
                days[k]["since_prev"] = v["since_prev"]
    # 確定版がまだ無い日の場中速報は残す(16:20より前に手で回したとき用)
    for k, v in (old.get("days") or {}).items():
        if k > dates[-1] and v.get("live"):
            days[k] = v
    # 記録開始(2026-06-23)より前を全銘柄の日足から作り直した日(cache_period/ss_backfill.py・本人の指示 2026-12-17)は残す
    for k, v in (old.get("days") or {}).items():
        if v.get("backfill") and k not in days:
            days[k] = v
    recon = sorted(set(recon) | {k for k, v in days.items() if v.get("backfill")})
    add_since(days)
    last_day = max(days)
    save(days, last_day, recon, days[last_day].get("live"))
    write_latest(last_day, days[last_day], days[last_day].get("live"))
    last = days[dates[-1]]
    print(f"{dates[-1]}: 上場来高値 {last['ath']} → 1か月以上ぶり {len(last['rows'])}・うち6か月以上 {len(notice(last)['rows'])}(判定不能 {last['unknown']}・記録 {len(days)}日)")
    return 0


def kabutan_today(code: str, today: str):
    """株探の1分足(当日分)から (ここまでの高値, 現在値, 最後の足の時刻)。当日の足が無ければ None"""
    req = urllib.request.Request(READ_URL.format(c=code), headers={"User-Agent": UA})
    for t in range(3):
        try:
            text = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
            break
        except Exception:  # noqa: BLE001
            if t == 2:
                return None
            time.sleep(2)
    hi, last, hm = None, None, None
    for line in text.splitlines()[1:]:          # 新しい足が先頭
        f = line.split(",")
        if len(f) < 7 or "/" not in f[0] or f[6].replace(".", "-") != today:
            continue
        h, c, v = int(f[2]) / 10, int(f[4]) / 10, int(f[5])
        if v > 0:
            hi = h if hi is None else max(hi, h)
        if last is None:
            last, hm = c, f[0].split("/")[1]
    return None if hi is None else (hi, last, hm)


def holidays():
    try:
        d = load(BASE / "docs" / "holidays.json")
        return set(d if isinstance(d, list) else (d.get("dates") or d.keys()))
    except Exception:  # noqa: BLE001
        return set()


def since_prev(meta: dict, today: str, days: dict) -> dict:
    """前営業日の11時の速報より後に新新高値になった銘柄(本人の指示・2026-12-07: 11時にしたことで見落とさないように)。
    前営業日の日足(引けまで)で判定し直し、前営業日の速報で通知済みの銘柄を除く。前営業日に速報が無ければ全部入れる。
    確定版(16:20)が動いていなくても出せるよう、新高値タブのデータには頼らずここで判定する"""
    from collections import Counter
    lasts = Counter()
    for c in meta:
        b = [x for x in bars_of(c) if x[0] < today]
        if b:
            lasts[b[-1][0]] += 1
    if not lasts:
        return {"day": None, "after": None, "rows": []}
    pday = lasts.most_common(1)[0][0]
    pv = days.get(pday) or {}
    snap = pv.get("live_snap") or ({"time": pv["live"], "codes": [r["code"] for r in pv.get("rows", [])]} if pv.get("live") else None)
    done = set(snap["codes"]) if snap else set()
    # 1か月・3か月を足す前の速報は6か月以上の銘柄しか控えていない。その日の分は6か月以上だけを「速報より後」とする
    low = 1 if not snap or snap.get("min") == 1 else MONTHS
    out = []
    for c, (name, market) in meta.items():
        avg = avg_value(c, pday)
        if avg is None or avg < MIN_AVG or c in done:
            continue
        j = judge(c, pday)
        if not j or (tier_of(pday, j[1]) or 0) < low:
            continue
        b = [x for x in bars_of(c) if x[0] <= pday]
        close, pc = b[-1][2], (b[-2][2] if len(b) > 1 else None)
        out.append(row_of(c, name, market, pday, j, close, round((close / pc - 1) * 100, 2) if pc else None, None, avg))
    out.sort(key=lambda r: -(r["gap_months"] or 0))
    return {"day": pday, "after": snap["time"] if snap else None, "rows": out}


def live(test_day: str | None = None) -> int:
    """test_day を渡すと、その日を「今日」として判定だけ行い、保存せずに結果を表示する(株探の1分足は直近1営業日分しか無い)"""
    JST = dt.timezone(dt.timedelta(hours=9))
    now = dt.datetime.now(JST)
    if test_day:
        now = dt.datetime.fromisoformat(test_day + "T11:00:00+09:00")
    today = now.date().isoformat()
    if test_day:
        pass
    elif now.weekday() >= 5 or today in holidays() or not ("09:05" <= now.strftime("%H:%M") <= "15:30"):
        print(f"場中ではないので何もしない({now:%Y-%m-%d %H:%M})")
        return 0
    files = sorted(p for p in RANK.glob("*.json") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", p.stem) and p.stem < today)[-AVG_N:]
    if not files:
        print("売買代金ランキングの記録が無い", file=sys.stderr)
        return 1
    prev = files[-1].stem
    meta = {}
    for f in files:
        for s in (load(f) or {}).get("stocks", []):
            if s.get("market") in MARKETS:
                meta[s["code"]] = (s.get("name"), s.get("market"))
    old = load(OUT) or {}
    hist = {r["code"]: (r.get("name"), r.get("market")) for k in sorted(old.get("days") or {})[-AVG_N:] if k < today
            for r in old["days"][k].get("rows", [])}
    for c, nm in hist.items():
        meta.setdefault(c, nm)
    fetch_long({c: prev for c in meta})
    uni = {c: a for c in meta if (a := avg_value(c, today)) is not None and a >= MIN_AVG}
    print(f"候補 {len(meta)} → 20日平均30億円以上 {len(uni)}", flush=True)
    cut = months_before(now.date(), MONTHS).isoformat()
    # 直近20営業日の新新高値の銘柄は、足切りに掛かっていても今日上場来高値かを見る(画面で光らせる用)
    got, lock, todo = {}, threading.Lock(), list(set(uni) | set(hist))

    def work():
        while True:
            with lock:
                if not todo:
                    return
                c = todo.pop()
            r = kabutan_today(c, today)
            with lock:
                got[c] = r
            time.sleep(0.3)

    ts = [threading.Thread(target=work) for _ in range(3)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    athc = []
    for c in hist:
        k, before = got.get(c), [b for b in bars_of(c) if b[0] < today]
        if k and before and k[0] > max(b[1] for b in before):
            athc.append(c)
    rows, n_ath, n_unk, times = [], 0, 0, []
    for c, avg in uni.items():
        k = got.get(c)
        before = [b for b in bars_of(c) if b[0] < today]
        if not k or not before:
            n_unk += 1
            continue
        hi, px, hm = k
        times.append(hm)
        top = max(b[1] for b in before)
        if hi <= top:
            continue
        n_ath += 1
        athc.append(c)
        when = next(b for b in before if b[1] == top)[0]
        if not tier_of(today, when):
            continue
        pc = before[-1][2]
        name, market = meta[c]
        rows.append(row_of(c, name, market, today, (top, when, hi), px, round((px / pc - 1) * 100, 2), None, avg))
    if not times:
        print("当日の分足が取れない(休場か取得失敗)", file=sys.stderr)
        return 1
    as_of = sorted(times)[len(times) // 2]     # 売買の少ない銘柄の古い足に引きずられないよう中央値
    rows.sort(key=lambda r: -(r["gap_months"] or 0))
    days = old.get("days") or {}
    v = {"rows": rows, "ath": n_ath, "cut": cut, "unknown": n_unk, "live": as_of, "ath_codes": sorted(set(athc)),
         "live_snap": {"time": as_of, "codes": [r["code"] for r in rows], "min": 1},
         "since_prev": since_prev(meta, today, days)}
    if test_day:
        print(json.dumps(v, ensure_ascii=False, indent=1))
        return 0
    days[today] = v
    save(days, today, old.get("reconstructed") or [], as_of)
    write_latest(today, v, as_of)
    print(f"{today} {as_of}時点: 上場来高値 {n_ath} → 1か月以上ぶり {len(rows)}・うち6か月以上 {len(notice(v)['rows'])}(判定不能 {n_unk})")
    return 0


if __name__ == "__main__":
    if "--test" in sys.argv:
        sys.exit(live(sys.argv[sys.argv.index("--test") + 1]))
    sys.exit(live() if "--live" in sys.argv else main())
