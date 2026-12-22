# -*- coding: utf-8 -*-
"""日経平均の前日比を「半導体」と「それ以外」に分ける(本人の依頼 2026-12-23)。

  py n225_semi.py            … 計算して docs/data_miru/n225_semi.json を書き、表の2行を表示する(確認用)
  build_miru_stock.py から rows() を呼び、「見るべき株式指数」の日経平均の下に2行を出す。

定義(本人の指定 2026-12-23):
  半導体   = その日の日経平均の前日比のうち、下の SEMI の銘柄の寄与度(円)の合計
  それ以外 = 日経平均の前日比 − 半導体
  SEMI = 「半導体が強い日」の検証で使った18銘柄のうち日経225に入っているもの ＋ ソフトバンクG(9984)。
  その日に日経225に入っていない銘柄は数えない(例: キオクシアは2026-10-01から)。

寄与度の出し方:
  銘柄iの寄与度 = (今日の株価 − 前日の株価) × 株価換算係数i ÷ 除数
  換算係数と除数は日経が毎月末に出す構成比ファイル(nikkei_stock_average_weight_jp.csv)から逆算する。
    構成比 w_i = 株価i×換算係数i÷除数 ÷ 日経平均  →  換算係数i÷除数 = w_i × 日経平均 ÷ 株価i (その月末の値)
  株価は分割調整済み(Yahoo)を使う。分割で換算係数が変わっても「株価×換算係数」は連続なので、調整済み株価なら同じ式で済む。
  除数は銘柄入替のときに変わるので、日 t には「t 以降で一番早い月末」の構成比を使う。
  2025-11〜2026-12 で全225銘柄の寄与度の合計と日経平均の前日比を照合し、毎日ほぼ0円の差で一致することを確かめた。
  (構成比ファイルの過去分は日経のサイトに残らないので、取れた月末だけ nk_weights/ に貯める。公開はしない＝.gitignore)
"""
import csv
import datetime as dt
import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).parent
sys.path.insert(0, str(BASE))
import fetch_streaks as fs  # noqa: E402

WDIR = BASE / "nk_weights"
OUT = BASE / "docs" / "data_miru" / "n225_semi.json"
WURL = "https://indexes.nikkei.co.jp/nkave/archives/file/nikkei_stock_average_weight_jp.csv"
JST = dt.timezone(dt.timedelta(hours=9))
SEMI = ['8035', '6857', '6920', '6146', '7735', '6526', '6723', '285A', '4062', '6963',
        '3436', '6323', '7729', '6890', '4063', '6315', '6525', '4186', '9984']
START = "2025-12-01"     # 1年分と少し(本人の依頼「過去1年分くらい」)


def parse(raw):
    for enc in ("utf-8-sig", "cp932"):
        try:
            s = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    rows = [r for r in list(csv.reader(io.StringIO(s)))[1:] if len(r) >= 6 and r[5].endswith("%")]
    if len(rows) < 200:
        return None, {}
    return rows[0][0].replace("/", "-"), {r[1]: (float(r[5].rstrip("%")) / 100, r[2]) for r in rows}


def snapshots():
    """{月末日: {コード: (構成比, 社名)}}。今日まだ取っていなければ日経から最新を取って貯める"""
    WDIR.mkdir(exist_ok=True)
    stamp = WDIR / "_fetched.txt"
    today = dt.datetime.now(JST).date().isoformat()
    if not stamp.exists() or stamp.read_text().strip() != today:
        try:
            raw = fs.http_get(WURL)
            d, _ = parse(raw)
            if d:
                (WDIR / f"{d}.csv").write_bytes(raw)
            stamp.write_text(today)
        except Exception as e:           # noqa: BLE001
            print("! 構成比が取れない:", e, file=sys.stderr)
    out = {}
    for f in sorted(WDIR.glob("*.csv")):
        d, w = parse(f.read_bytes())
        if d:
            out[d] = w
    return out


def pick(snaps, t):
    """日 t に使う月末: t 以降で一番早い月末。無ければ最新"""
    later = [d for d in snaps if d >= t]
    return min(later) if later else max(snaps)


def compute(yahoo):
    """yahoo(記号) -> ([(日付, 値)], 時刻, 場中か) は build_miru_stock.yahoo を渡す"""
    snaps = snapshots()
    if not snaps:
        raise RuntimeError("構成比ファイルが無い")
    codes = sorted({c for w in snaps.values() for c in w if c in SEMI})
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda s: yahoo(s), ["^N225"] + [c + ".T" for c in codes]))
    nser, at, live = res[0]
    N = dict(nser)
    P = {c: dict(r[0]) for c, r in zip(codes, res[1:])}
    K = {}                               # 月末ごとの 換算係数÷除数
    for ref, w in snaps.items():
        if ref not in N:
            continue
        K[ref] = {c: w[c][0] * N[ref] / P[c][ref] for c in w if c in SEMI and ref in P.get(c, {})}
    names = {}
    for ref in sorted(snaps):
        names.update({c: v[1] for c, v in snaps[ref].items() if c in SEMI})
    days = [d for d, _ in nser]
    last = {c: None for c in codes}
    rows = []
    for i, d in enumerate(days):
        prev = {c: last[c] for c in codes}
        for c in codes:
            if d in P[c]:
                last[c] = P[c][d]
        if i == 0 or d < START:
            continue
        k = K[pick(K, d)]
        dn = N[d] - N[days[i - 1]]
        by = {c: k[c] * (last[c] - prev[c]) for c in k if last.get(c) is not None and prev.get(c) is not None}
        semi = sum(by.values())
        rows.append({"d": d, "nk": round(N[d], 2), "dn": round(dn, 2), "semi": round(semi, 2),
                     "other": round(dn - semi, 2), "by": {c: round(v, 2) for c, v in by.items() if v}})
    return {"rows": rows, "at": at, "live": live, "names": names,
            "members": {ref: sorted(c for c in K[ref]) for ref in sorted(K)}}


def items(res, today, back, periods):
    """表の2行(build_miru_stock の行と同じ形。値と今日＝当日の円、◯前から＝その期間の円の合計)"""
    rows = res["rows"]
    ds = [r["d"] for r in rows]
    t1 = back(today, 0, 12)
    i0 = max(0, next((i for i, d in enumerate(ds) if d >= t1), 0) - 1)
    out = []
    for key, name, f in (("n225semi", "日経平均半導体", "semi"), ("n225other", "日経平均半導体以外", "other")):
        cum, s = [], 0.0
        for r in rows:
            s += r[f]
            cum.append(s)
        sp = cum[i0:]
        lo, hi = min(sp), max(sp)
        chg = {}
        for pk, _, days, months in periods:
            t = back(today, days, months)
            j = next((j for j in range(len(ds) - 1, -1, -1) if ds[j] <= t), None)
            chg[pk] = None if j is None or j < i0 else {"c": round(cum[-1] - cum[j], 2), "d": ds[j], "v": None, "i": j - i0}
        out.append({"key": key, "name": name, "group": "日本", "rate": False, "pt": True, "dec": 0,
                    "last": round(rows[-1][f], 2), "date": ds[-1], "at": res["at"], "live": res["live"],
                    "prev": ds[-2], "today": round(rows[-1][f], 2), "chg": chg,
                    "spark": [round((v - lo) / (hi - lo or 1) * 100) for v in sp]})
    return out


def write(res):
    now = dt.datetime.now(JST).isoformat(timespec="minutes")
    OUT.write_text(json.dumps({
        "generated": now, "at": res["at"], "live": res["live"], "semi": SEMI, "names": res["names"],
        "members": res["members"],
        "rows": res["rows"]}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    import build_miru_stock as bms
    r = compute(bms.yahoo)
    write(r)
    for x in r["rows"][-8:]:
        print(x["d"], f"日経{x['dn']:+9.2f}  半導体{x['semi']:+9.2f}  それ以外{x['other']:+9.2f}")
    print(len(r["rows"]), "日", r["members"])
