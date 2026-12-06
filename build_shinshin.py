# -*- coding: utf-8 -*-
"""新新高値: 上場来高値を更新した銘柄のうち、ひとつ前の上場来高値が6か月以上前のものだけを残す。

本人の定義(2026-12-06):
  まず上場来高値を出す。その上場来高値が今日から半年以内にも更新されていた場合は省く
  (例: 1週間前に上場来高値をつけていて、それをまた抜いたもの)。
  → 「直前の上場来高値の日付」が判定日の6か月前より前なら新新高値。

入力: fetch_newhigh.py の docs/data_newhigh/YYYY-MM-DD.json(ath=True の銘柄)と、
      その日足キャッシュ cache_bars/(直近1年・高値は分割調整済み)・月足キャッシュ cache_bars_mo/(全期間)
出力: docs/data_shinshin/data.json
  py build_shinshin.py   記録のある全日付を作り直す(数秒)
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
NH = BASE / "docs" / "data_newhigh"
OUT = BASE / "docs" / "data_shinshin" / "data.json"
CACHE = BASE / "cache_bars"
CACHE_MO = BASE / "cache_bars_mo"
MONTHS = 6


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


def prior_ath(code: str, day: str):
    """day より前の上場来高値 (値, つけた日 'YYYY-MM-DD' または月足なら 'YYYY-MM', 日足で特定できたか)"""
    c = load(CACHE / f"{code}.json")
    mo = load(CACHE_MO / f"{code}.json")
    daily = [b for b in (c or {}).get("bars", []) if b[0] < day and b[1]]
    if not daily or not mo:   # 月足が無いと「1年来」を上場来と取り違えるので判定しない
        return None
    d0 = daily[0][0]
    # 月足は「日足が始まる月より前」の月だけ使う(重なる月は日足で見る)
    mbars = [b for b in (mo or {}).get("bars", []) if b[0][:7] < d0[:7] and b[1]]
    dmax = max(b[1] for b in daily)
    mmax = max((b[1] for b in mbars), default=None)
    if mmax is not None and mmax > dmax:
        top = max(mbars, key=lambda b: b[1])
        return mmax, top[0][:7], False
    first = next(b for b in daily if b[1] == dmax)   # 同値に並んだだけの日は「更新」に数えない
    return dmax, first[0], True


def main() -> int:
    dates = sorted(p.stem for p in NH.glob("*.json") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", p.stem))
    days, recon = {}, []
    for day in dates:
        d = load(NH / f"{day}.json")
        if d.get("reconstructed"):
            recon.append(day)
        cut = months_before(dt.date.fromisoformat(day), MONTHS).isoformat()
        rows, n_ath = [], 0
        for s in d.get("stocks", []):
            if not s.get("ath"):
                continue
            n_ath += 1
            pa = prior_ath(s["code"], day)
            if not pa:
                continue
            val, when, exact = pa
            # 月足でしか分からない高値は日足の始まり(約1年前)より前なので必ず6か月より前
            if exact and when > cut:
                continue
            w = dt.date.fromisoformat(when if exact else when + "-01")
            gap_m = (dt.date.fromisoformat(day) - w).days / 30.44
            rows.append({
                "code": s["code"], "name": s.get("name"), "market": s.get("market"),
                "close": s.get("close"), "chg": s.get("change_pct"), "value": s.get("value"),
                "high": s.get("high"), "prev_ath": round(val, 1), "prev_ath_date": when,
                "gap_months": round(gap_m, 1), "break_pct": round((s["high"] / val - 1) * 100, 2) if s.get("high") else None,
                "since": s.get("ath_since"),
            })
        rows.sort(key=lambda r: -(r["gap_months"] or 0))
        days[day] = {"rows": rows, "ath": n_ath, "cut": cut}
    if not days:
        print("新高値の記録が無い", file=sys.stderr)
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"updated": dates[-1], "months": MONTHS, "reconstructed": recon, "days": days},
                              ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    last = days[dates[-1]]
    print(f"{dates[-1]}: 上場来高値 {last['ath']} → 新新高値 {len(last['rows'])}(記録 {len(days)}日)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
