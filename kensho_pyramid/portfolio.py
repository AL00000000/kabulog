# -*- coding: utf-8 -*-
"""新新高値を 1/3 ずつ買い上がり、含み益の分だけ信用を足し、25日線割れで全部売る運用のバックテスト(本人と確定したルール 2026-12-07)。

ルール(本人確認済み):
- 入る銘柄: signals_v2.py の新新高値(20営業日平均売買代金30億円以上・時価総額500億円以上)。持っている間の再シグナルは何もしない
- 資金: 最初1,000万円・全銘柄で1つの口座・1円単位で買える・売買はすべてその日の終値
- 枠: 新しい銘柄の枠 = その日の純資産 ÷ (持っている銘柄数+1)。純資産 = 現金 + 現物評価額 + 信用の評価損益
- 現物: 1回目 シグナルの日に枠の1/3 / 2回目 終値が平均取得単価+10%以上の日に枠の1/3 / 3回目 その時の平均取得単価+20%以上の日に枠の1/3
  終値が平均取得単価を下回る日は絶対に買わない
- 信用: 現物を3回買い切った後から。信用の額 = その銘柄の現物の含み益の額(上限は枠と同額)。毎日終値で合わせる
  口座全体で 建玉合計 ≦ 純資産×2。金利 年2.8%
- 売り(EXIT=ma25, 第2版): 終値が25日線(値のある日だけで25本)を割ったら現物も信用も全部売る
- 売り(第3版 2026-12-07 本人確認): 1回目だけ持っているとき=終値が1回目の買値−10%以下(pct10) または 50日線割れ(ma50)の2通りを別々に計算 /
  2回目まで買ったとき=終値が平均取得単価を割ったら / 3回目まで買い切った後=25日線割れ。どれも終値で判定・終値で売る
- 買い直し(第3版): 3回買い切って25日線で全部売った銘柄は、上場来高値を更新した日(売買代金30億円以上・時価総額500億円以上)に
  もう一度1/3から買う。何度でも繰り返すが、買い直した取引が3回に届かず損切りで終わったら、次の新新高値まで休む
- お金が足りないとき: A=含み損の銘柄のうち平均取得単価からの騰落率が一番低い1銘柄を半分売り、あとは買える分だけ(含み益の銘柄は売らない)
                      B=現金で買える分だけ
- 単独運用: シグナル1件ごとに1,000万円を全部その銘柄の枠にして、他は買わない

補った細部(Claude): 同じ日の処理順は 売り(25日線割れ)→既存銘柄の2・3回目→新しい銘柄(1件ずつ順に)→信用の調整。
2・3回目で現金が足りず一部しか買えなかった場合も、その回は済んだことにする。
保有中に1日で45%以上動いた取引(分割の未調整などの値の飛び)はシグナルごと除く。
出力: docs/data_kensho_pyramid/portfolio.json
"""
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "data_kensho_pyramid"
RATE = 0.028 / 245
INIT = 1000.0          # 万円


def load():
    C, H, V = pickle.load(open(ROOT / "cache_period" / "ss_panel.pkl", "rb"))
    ma25 = pd.DataFrame({c: C[c].dropna().rolling(25, min_periods=25).mean() for c in C.columns}).reindex(C.index)
    ma50 = pd.DataFrame({c: C[c].dropna().rolling(50, min_periods=50).mean() for c in C.columns}).reindex(C.index)
    load.ma50 = ma50
    s = lambda f: pd.Series({pd.Timestamp(d): v for d, v in json.loads((ROOT / "kensho_po" / "data" / f).read_text())}).sort_index()
    tpx, nk = s("1305.json"), s("n225_long.json")
    med = tpx.rolling(5, center=True, min_periods=1).median()
    tpx = tpx[(tpx / med - 1).abs() < 0.2]
    return C, ma25, tpx, nk


def trades(C, ma25, sigs):
    """シグナルを日付順に並べる。値の飛び(1日で45%以上の動き)がシグナルから500営業日以内にある銘柄は除く"""
    chg = C.pct_change(fill_method=None).abs() >= 0.45
    out, drop = [], []
    idx = C.index
    for s in sorted(sigs, key=lambda x: (x["day"], x["code"])):
        i0 = idx.get_loc(pd.Timestamp(s["day"]))
        if chg[s["code"]].iloc[i0 + 1:i0 + 501].any():
            drop.append(f'{s["code"]} {s["day"]}')
            continue
        out.append(dict(s))
    return out, drop


class Pos:
    def __init__(s, code, slot, day):
        s.code, s.slot, s.entry = code, slot, day
        s.sh = s.cost = s.msh = s.mcost = 0.0
        s.buys = 0
        s.first = None
        s.re = False
        s.realized = 0.0           # 半分売りなどで確定した損益
        s.events = []
        s.max_m = 0.0

    def avg(s):
        return s.cost / s.sh if s.sh else np.inf


def simulate(C, ma25, tr, mode="A", margin=True, single=False, log=False, exit_rule="ma25", reentry=False):
    Cf = simulate.Cf
    ma50 = load.ma50
    by_day = {}
    for t in tr:
        by_day.setdefault(t["day"], []).append(t)
    start = pd.Timestamp(min(t["day"] for t in tr))
    end = C.index[-1]
    days = C.index[(C.index >= start) & (C.index <= end)]

    def should_exit(p, d):
        q = C.at[d, p.code]
        if np.isnan(q):
            return False
        if exit_rule == "ma25" or p.buys >= 3:
            m = ma25.at[d, p.code]
            if np.isnan(m) or q >= m:
                return False
            g = getattr(simulate, "grace", 0)
            if g and p.buys >= 3:
                # 25日線を割った日から g 日以内(その銘柄の営業日)に終値で戻したら売らない = g+1 日続けて下にいたら売る
                return simulate.streak.at[d, p.code] >= g + 1
            return True
        if p.buys == 2:
            return q < p.avg()
        if exit_rule == "pct10":
            return q <= p.first * 0.90
        m = ma50.at[d, p.code]
        return not np.isnan(m) and q < m
    cash, pos = INIT, {}
    ok = {}                      # 買い直してよい銘柄(3回買い切って25日線で売った後)
    ATH = simulate.ath
    codes1 = {t["code"] for t in tr}
    rec, closed = [], []
    series = []

    def px(c, d):
        return Cf.at[d, c]

    def equity(d):
        return cash + sum(p.sh * px(p.code, d) + p.msh * px(p.code, d) - p.mcost for p in pos.values())

    def sell_frac(p, d, f, why):
        nonlocal cash
        q = px(p.code, d)
        r = f * (p.sh * q - p.cost) + f * (p.msh * q - p.mcost)
        cash += f * p.sh * q + f * (p.msh * q - p.mcost)
        p.realized += r
        p.sh, p.cost, p.msh, p.mcost = p.sh * (1 - f), p.cost * (1 - f), p.msh * (1 - f), p.mcost * (1 - f)
        p.events.append([d.strftime("%Y-%m-%d"), why, round(f * 100)])

    def fund(need, d, me):
        if cash >= need or mode != "A":
            return
        los = [p for p in pos.values() if p is not me and p.sh > 0 and px(p.code, d) < p.avg()]
        if not los:
            return
        w = min(los, key=lambda p: px(p.code, d) / p.avg())
        sell_frac(w, d, 0.5, "half")

    def buy(p, d, amt, why):
        nonlocal cash
        fund(amt, d, p)
        a = min(amt, max(cash, 0))
        if a <= 0:
            return 0.0
        q = px(p.code, d)
        p.sh += a / q
        p.cost += a
        cash -= a
        p.events.append([d.strftime("%Y-%m-%d"), why, round(a / p.slot * 100)])
        return a

    for d in days:
        ds = d.strftime("%Y-%m-%d")
        # 金利
        cash -= sum(p.mcost for p in pos.values()) * RATE
        # 25日線割れで全部売り
        for k in [k for k, p in pos.items() if p.entry < ds and should_exit(p, d)]:
            p = pos.pop(k)
            q = px(p.code, d)
            pnl = p.realized + (p.sh * q - p.cost) + (p.msh * q - p.mcost)
            cash += p.sh * q + (p.msh * q - p.mcost)
            p.events.append([ds, "exit", 100])
            if reentry:
                ok[p.code] = p.buys >= 3
            closed.append({"code": p.code, "entry": p.entry, "exit": ds, "slot": round(p.slot, 1), "buys": p.buys, "stage_exit": p.buys, "re": p.re,
                           "pnl": round(pnl, 2), "max_m": round(p.max_m, 1), "events": p.events if log else None})
        # 既存銘柄の2回目・3回目
        for k, p in list(pos.items()):
            q = px(p.code, d)
            if p.buys == 1 and q >= p.avg() * 1.10:
                buy(p, d, p.slot / 3, "buy2"); p.buys = 2
            elif p.buys == 2 and q >= p.avg() * 1.20:
                buy(p, d, p.slot / 3, "buy3"); p.buys = 3
        # 新しい銘柄
        held = {p.code for p in pos.values()}
        todo = list(by_day.get(ds, []))
        if reentry:
            todo += [{"code": c, "day": ds, "re": True} for c in ATH.get(ds, ()) if ok.get(c) and c not in held
                     and (not single or c in codes1)]
        for t in todo:
            if t["code"] in held:
                continue        # 持っている間の再シグナルは何もしない
            k = (t["code"], t["day"])
            p = Pos(t["code"], equity(d) / (len(pos) + 1), ds)
            p.re = bool(t.get("re"))
            if buy(p, d, p.slot / 3, "rebuy1" if p.re else "buy1") > 0:
                p.buys = 1
                p.first = px(p.code, d)
                held.add(p.code)
                ok[p.code] = False
                pos[k] = p
        # 信用の調整
        if margin:
            E = equity(d)
            tgt = {}
            for k, p in pos.items():
                q = px(p.code, d)
                if p.buys < 3:
                    tgt[k] = 0.0
                    continue
                g = max(0.0, p.sh * q - p.cost)
                t_ = min(g, p.slot)
                cur = p.msh * q
                allavg = (p.cost + p.mcost) / (p.sh + p.msh) if p.sh + p.msh else 0
                if t_ > cur and q < allavg:
                    t_ = cur          # 平均取得単価を下回る日は買い増さない
                tgt[k] = t_
            cashval = sum(p.sh * px(p.code, d) for p in pos.values())
            tot = sum(tgt.values())
            room = 2 * E - cashval
            f = 1.0 if tot <= room else max(0.0, room / tot) if tot > 0 else 1.0
            for k, p in pos.items():
                q = px(p.code, d)
                t_ = tgt[k] * f
                cur = p.msh * q
                if t_ > cur + 1e-9:
                    p.msh += (t_ - cur) / q
                    p.mcost += t_ - cur
                elif t_ < cur - 1e-9:
                    fr = (cur - t_) / cur
                    r = fr * (p.msh * q - p.mcost)
                    cash += r
                    p.realized += r
                    p.msh *= (1 - fr)
                    p.mcost *= (1 - fr)
                p.max_m = max(p.max_m, p.msh * q / p.slot * 100 if p.slot else 0)
        E = equity(d)
        expo = sum((p.sh + p.msh) * px(p.code, d) for p in pos.values())
        rec.append([ds, round(E, 2), len(pos), round(expo / E, 3) if E > 0 else None, round(cash, 1)])
        if single and closed and not pos and not any(ok.values()):
            break
        if log:
            for p in pos.values():
                q = px(p.code, d)
                series.append([ds, q, ma25.at[d, p.code], p.avg() if p.sh else None, p.sh * q, p.msh * q])
    # 最終日に残っている銘柄
    for k, p in pos.items():
        q = px(p.code, days[-1])
        closed.append({"code": p.code, "entry": p.entry, "exit": None, "slot": round(p.slot, 1), "buys": p.buys, "stage_exit": None, "re": p.re,
                       "pnl": round(p.realized + (p.sh * q - p.cost) + (p.msh * q - p.mcost), 2), "max_m": round(p.max_m, 1),
                       "events": p.events if log else None})
    return rec, closed, series


def below_streak(C, ma25):
    """銘柄ごとに、値のある日だけで数えた「終値が25日線より下の連続日数」"""
    out = {}
    for c in C.columns:
        x = C[c].dropna()
        b = (x < ma25[c].reindex(x.index)).astype(int)
        grp = (b == 0).cumsum()
        out[c] = b.groupby(grp).cumsum().reindex(C.index)
    return pd.DataFrame(out).fillna(0)


def bench_ret(s, a, b):
    x, y = s[:pd.Timestamp(a)], s[:pd.Timestamp(b)]
    if not len(x) or pd.Timestamp(a) < s.index[0]:
        return None
    return float(y.iloc[-1] / x.iloc[-1] - 1)


EXITS = {"ma25": "第2版：どの段階も25日線割れで全部売る",
         "pct10": "第3版：1/3のときは買値−10%で損切り",
         "ma50": "第3版：1/3のときは50日線割れで損切り"}


def main():
    C, ma25, tpx, nk = load()
    simulate.Cf = C.ffill()
    chg = C.pct_change(fill_method=None).abs() >= 0.45
    ath = json.loads((ROOT / "cache_period" / "pyr_ath_v2.json").read_text())
    idx = C.index
    simulate.ath = {d: [c for c in cs if not chg[c].iloc[idx.get_loc(pd.Timestamp(d)) + 1: idx.get_loc(pd.Timestamp(d)) + 501].any()]
                    for d, cs in ath.items()}
    sigs = json.loads((ROOT / "cache_period" / "pyr_signals_v2.json").read_text())
    tr, drop = trades(C, ma25, sigs)
    print("シグナル", len(tr), "値の飛びで除外", drop, flush=True)
    out = {"generated": pd.Timestamp.now().strftime("%Y-%m-%d"), "data_end": C.index[-1].strftime("%Y-%m-%d"),
           "n_signals": len(sigs), "dropped": drop, "exits": EXITS, "runs": {}, "single": {}, "examples": {}}
    for ex in EXITS:
        for mode in ("A", "B"):
            for mg in (True, False):
                key = f"{ex}_{mode}{'m' if mg else 'c'}"
                rec, closed, _ = simulate(C, ma25, tr, mode, mg, exit_rule=ex, reentry=ex != "ma25")
                eq = pd.Series({pd.Timestamp(r[0]): r[1] for r in rec})
                npos = [r[2] for r in rec]
                imax = int(np.argmax(npos))
                dd = float((eq / eq.cummax() - 1).min())
                expo = [r[3] for r in rec if r[3] is not None]
                st = [c["buys"] for c in closed]
                n_re = sum(1 for c in closed if c.get("re"))
                out["runs"][key] = {"rec": rec, "max_pos": npos[imax], "max_pos_day": rec[imax][0], "final": rec[-1][1],
                                    "mdd": round(dd * 100, 1), "expo": round(float(np.mean(expo)), 3), "n_trades": len(closed),
                                    "stage": {i: st.count(i) for i in (1, 2, 3)}, "n_re": n_re}
                print(key, "最終", rec[-1][1], "最大銘柄数", npos[imax], rec[imax][0], "最大下落", round(dd * 100, 1),
                      "建玉", round(float(np.mean(expo)), 2), "段階", out["runs"][key]["stage"], "買い直し", n_re, flush=True)
    s0, s1 = out["runs"]["ma25_Am"]["rec"][0][0], out["runs"]["ma25_Am"]["rec"][-1][0]
    out["bench"] = {"nk": [[d.strftime("%Y-%m-%d"), v] for d, v in nk[s0:s1].items()],
                    "tpx": [[d.strftime("%Y-%m-%d"), v] for d, v in tpx[s0:s1].items()]}
    import csv
    with (ROOT / "sector33.csv").open(encoding="utf-8-sig") as fh:
        nm = {r["コード"]: r.get("銘柄名", "") for r in csv.DictReader(fh)}
    out["names"] = {t["code"]: nm.get(t["code"], "") for t in tr}
    for ex in EXITS:
        rows = {"m": [], "c": []}
        for t in tr:
            for mg in (True, False):
                rec, closed, series = simulate(C, ma25, [t], "B", mg, single=True, log=mg, exit_rule=ex, reentry=ex != "ma25")
                c = closed[0]
                last = closed[-1]
                e = last["exit"] or C.index[-1].strftime("%Y-%m-%d")
                b = bench_ret(tpx, t["day"], e)
                r = {"code": t["code"], "entry": t["day"], "exit": e, "open": last["exit"] is None, "days": len(rec), "n_re": len(closed) - 1,
                     "ret": round(rec[-1][1] / INIT * 100 - 100, 2), "buys": c["buys"], "max_m": c["max_m"],
                     "tpx": None if b is None else round(b * 100, 2), "nk": round(bench_ret(nk, t["day"], e) * 100, 2)}
                if mg:
                    r["events"], r["series"] = [ev for cc in closed for ev in (cc["events"] or [])], series
                rows["m" if mg else "c"].append(r)
        for k, rs in rows.items():
            v = np.array([r["ret"] for r in rs])
            print("単独", ex, k, "平均", round(v.mean(), 2), "中央値", round(float(np.median(v)), 2), "勝率", round(float((v > 0).mean()) * 100, 1), flush=True)
        best, yrs = [], set()
        for r in sorted(rows["m"], key=lambda r: -r["ret"]):
            if r["entry"][:4] in yrs or r["open"]:
                continue
            best.append(r); yrs.add(r["entry"][:4])
            if len(best) == 5:
                break
        exs = []
        for r in best:
            i0 = C.index.get_loc(pd.Timestamp(r["entry"])); i1 = C.index.get_loc(pd.Timestamp(r["exit"]))
            w = C.index[max(0, i0 - 30): min(len(C.index), i1 + 15)]
            e = {k: v for k, v in r.items() if k != "series"}
            e["chart"] = [[d.strftime("%Y-%m-%d"), None if np.isnan(C.at[d, r["code"]]) else round(float(C.at[d, r["code"]]), 2),
                           None if np.isnan(ma25.at[d, r["code"]]) else round(float(ma25.at[d, r["code"]]), 2),
                           None if np.isnan(load.ma50.at[d, r["code"]]) else round(float(load.ma50.at[d, r["code"]]), 2)] for d in w]
            e["series"] = [[x[0], round(float(x[3]), 2) if x[3] else None, round(x[4], 1), round(x[5], 1)] for x in r["series"]]
            exs.append(e)
        out["examples"][ex] = exs
        for k in rows:
            for r in rows[k]:
                r.pop("series", None); r.pop("events", None)
        out["single"][ex] = rows
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "portfolio.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":"), default=str), encoding="utf8")


if __name__ == "__main__":
    main()
