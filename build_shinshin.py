# -*- coding: utf-8 -*-
"""新新高値: 上場来高値を更新した銘柄のうち、ひとつ前の上場来高値が6か月以上前のものだけを残す。

本人の定義(2026-12-06):
  まず上場来高値を出す。その上場来高値が今日から半年以内にも更新されていた場合は省く
  (例: 1週間前に上場来高値をつけていて、それをまた抜いたもの)。
  → 「直前の上場来高値の日付」が判定日の6か月前より前なら新新高値。

入力: fetch_newhigh.py の docs/data_newhigh/YYYY-MM-DD.json(その日の52週新高値=母集団 売買代金10億円以上)
判定: 各銘柄の2000年からの日足(Yahoo・分割調整済み)を1本で取り、自前で上場来高値と前回の日を出す。
  - 以前は「日足1年(cache_bars)+月足(cache_bars_mo)」を継ぎ合わせていたが、取った日の間に株式分割が
    あると物差しがずれて誤判定した(2026-09の秋田銀8343が9回出ていた)。必ずこの1本で判定する
  - 新高値タブの ath は月足の無い銘柄で None のまま残るので使わない(取りこぼす)
  - 同値に並んだだけの日は更新に数えない(新高値タブは同値も上場来に含めている)
出力: docs/data_shinshin/data.json
  py build_shinshin.py   記録のある全日付を作り直す(日足の取得が要る銘柄だけ取る)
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
LONG = BASE / "cache_bars_long"
MONTHS = 6
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
URL = "https://query1.finance.yahoo.com/v8/finance/chart/{c}.T?period1=946684800&period2={b}&interval=1d"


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


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def fetch_long(need: dict[str, str]):
    """need = {コード: 判定に要る最終日}。その日まで入っていなければ取り直す"""
    LONG.mkdir(exist_ok=True)
    todo = [c for c, last in need.items() if ((load(LONG / f"{c}.json") or {}).get("last") or "") < last]
    if todo:
        print(f"日足(2000年〜)を取得 {len(todo)}銘柄", flush=True)
    lock = threading.Lock()

    def work():
        while True:
            with lock:
                if not todo:
                    return
                c = todo.pop()
            for t in range(4):
                try:
                    d = json.load(urllib.request.urlopen(urllib.request.Request(
                        URL.format(c=c, b=int(time.time())), headers={"User-Agent": UA}), timeout=30))
                    r = (d.get("chart") or {}).get("result") or []
                    bars = []
                    if r and r[0].get("timestamp"):
                        q = r[0]["indicators"]["quote"][0]
                        for k, ts in enumerate(r[0]["timestamp"]):
                            if q["close"][k] and q["high"][k]:
                                bars.append([time.strftime("%Y-%m-%d", time.gmtime(ts + 9 * 3600)),
                                             q["high"][k], q["close"][k]])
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
    if code not in _CACHE:
        _CACHE[code] = clean((load(LONG / f"{code}.json") or {}).get("bars", []))
    bars = _CACHE[code]
    today = next((b for b in bars if b[0] == day), None)
    before = [b for b in bars if b[0] < day]
    if not today or not before:
        return None
    top = max(b[1] for b in before)
    if today[1] <= top:          # 同値に並んだだけは更新に数えない
        return False
    first = next(b for b in before if b[1] == top)
    return top, first[0], today[1]


PAGE = "https://al00000000.github.io/kabulog/shinshin.html"


def write_latest(day: str, v: dict):
    """muse など外部のAIが毎日読む用。最新日だけの latest.json と、そのまま通知に使える latest.txt"""
    def fmt(x, dg=0):
        return "—" if x is None else f"{x:,.{dg}f}"
    md = lambda d: f"{int(d[:4])}/{int(d[5:7])}/{int(d[8:10])}"
    lines = [f"【新新高値】{md(day)}（上場来高値 {v['ath']}銘柄のうち {len(v['rows'])}銘柄）"]
    if not v["rows"]:
        lines.append("該当なし（上場来高値の銘柄はすべて直近6か月以内にも上場来高値を更新していた）")
    for r in v["rows"]:
        lines.append(f"・{r['code']} {r['name']}　前回の上場来高値 {md(r['prev_ath_date'])}（{r['gap_months']:.1f}か月ぶり）"
                     f"・更新幅 +{r['break_pct']:.2f}%・終値 {fmt(r['close'], 1 if (r['close'] or 0) % 1 else 0)}円"
                     f"（前日比 {'+' if (r['chg'] or 0) >= 0 else ''}{fmt(r['chg'], 2)}%）・売買代金 {fmt((r['value'] or 0) / 100, 1)}億円")
    lines.append("定義：上場来高値を更新した銘柄のうち、ひとつ前の上場来高値が6か月以上前のもの（母集団は売買代金10億円以上）")
    lines.append(PAGE)
    text = "\n".join(lines) + "\n"
    (OUT.parent / "latest.txt").write_text(text, encoding="utf-8")
    (OUT.parent / "latest.json").write_text(json.dumps({"date": day, "ath": v["ath"], "count": len(v["rows"]),
                                                        "rows": v["rows"], "text": text, "page": PAGE},
                                                       ensure_ascii=False, indent=1), encoding="utf-8")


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
        rows, n_ath, n_unk = [], 0, 0
        for s in d.get("stocks", []):
            j = judge(s["code"], day)
            if j is None:
                n_unk += 1
                continue
            if j is False:
                continue
            n_ath += 1
            val, when, high = j
            if when > cut:
                continue
            rows.append({
                "code": s["code"], "name": s.get("name"), "market": s.get("market"),
                "close": s.get("close"), "chg": s.get("change_pct"), "value": s.get("value"),
                "high": round(high, 1), "prev_ath": round(val, 1), "prev_ath_date": when,
                "gap_months": round((dt.date.fromisoformat(day) - dt.date.fromisoformat(when)).days / 30.44, 1),
                "break_pct": round((high / val - 1) * 100, 2),
            })
        rows.sort(key=lambda r: -(r["gap_months"] or 0))
        days[day] = {"rows": rows, "ath": n_ath, "cut": cut, "unknown": n_unk}
    if not days:
        print("新高値の記録が無い", file=sys.stderr)
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"updated": dates[-1], "months": MONTHS, "reconstructed": recon, "days": days},
                              ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    write_latest(dates[-1], days[dates[-1]])
    last = days[dates[-1]]
    print(f"{dates[-1]}: 上場来高値 {last['ath']} → 新新高値 {len(last['rows'])}(判定不能 {last['unknown']}・記録 {len(days)}日)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
