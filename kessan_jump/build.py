"""決算で+10%→3か月後(次の決算の前まで)に+20% の一覧を作る。

定義(本人の決定・2026-12-19):
  ①決算発表前の終値 → 反応日の終値 が +10%以上
     反応日 = 発表が東証の大引け前なら当日、大引け以降なら翌営業日
     (大引けは 2024-11-04 まで15:00、2024-11-05 から15:30)
  母集団 = 反応日の前の20営業日の平均売買代金(終値×出来高)が30億円以上
  ②反応日の終値 → 判定日の終値 が +20%以上
     判定日 = 「反応日のちょうど3か月後(休場なら次の営業日)」と「次の決算の反応日の前の営業日」の早いほう
     判定日の1日の終値だけで見る(途中で上げて戻した銘柄は外れる)

入力: cache/ir/{code}.json(IRBANKの開示一覧) + cache/events_extra.json(株探の毎日の開示一覧から足した分)
      cache/bars/{code}.json(Yahoo日足・分割調整済み)
出力: ../docs/data_kessanjump/data.json
"""
import datetime as dt
import json
import re
import unicodedata
from pathlib import Path

HERE = Path(__file__).parent
CACHE = HERE / "cache"
OUT = HERE.parent / "docs" / "data_kessanjump"
SHARES_MAIN = HERE.parent / "cache_period" / "shares.json"   # 期間騰落率タスクが毎日更新(株探の発行済株式数)
SHARES_EXTRA = CACHE / "shares_extra.json"                   # そこに無い銘柄だけ株探から取って置く
_SH = None


def shares_of(code: str, fetch: bool = True):
    """今の発行済株式数。時価総額＝株価×これ（自社株買い・増資の時期は反映しない）。"""
    global _SH
    if _SH is None:
        _SH = {}
        for p in (SHARES_EXTRA, SHARES_MAIN):
            if p.exists():
                for k, v in json.loads(p.read_text(encoding="utf-8")).items():
                    _SH[k] = v["n"] if isinstance(v, dict) else v
    n = _SH.get(code)
    if n or not fetch:
        return n
    try:
        import sys, time
        sys.path.insert(0, str(HERE.parent))
        import fetch_period as fp
        time.sleep(1.5)
        n = fp.fetch_shares(code)
    except Exception as e:  # noqa
        print("shares fetch failed", code, e)
        n = None
    if n:
        ex = json.loads(SHARES_EXTRA.read_text(encoding="utf-8")) if SHARES_EXTRA.exists() else {}
        ex[code] = {"n": n, "d": dt.date.today().isoformat()}
        SHARES_EXTRA.write_text(json.dumps(ex, ensure_ascii=False, indent=1), encoding="utf-8")
        _SH[code] = n
    return n


def mcap(price, code: str):
    n = shares_of(code)
    return round(price * n / 1e8, 1) if (n and price) else None


def fmt_oku(v):
    """億円の数を「1兆2,345億円」「987億円」に。"""
    if v is None:
        return "—"
    if v >= 10000:
        t, o = divmod(round(v), 10000)
        return f"{t}兆{o:,}億円" if o else f"{t}兆円"
    return f"{v:,.0f}億円"
UNIV = HERE.parent / "kensho_size" / "data" / "universe.json"

R1, R2, VAL = 0.10, 0.20, 3e9
START = "2013-11-01"


def close_time(day: str) -> str:
    return "15:30" if day >= "2024-11-05" else "15:00"


NOT_NEW = ("訂正", "修正版")
REFILE = ("開示事項の変更", "期中レビュー", "レビュー報告", "監査報告")


def is_tanshin(title: str) -> bool:
    """決算短信か(訂正は除く)。期中レビュー完了に伴う出し直しは tanshin_events で除く"""
    return ("決算短信" in title or title.startswith("（短信の記載なし・推定）")) and "補足" not in title and not any(w in title for w in NOT_NEW)


def base_period(title: str) -> str:
    """「2026年9月期第3四半期決算短信」の部分(出し直しの判定用)"""
    import unicodedata
    t = re.sub(r"[「」\s]", "", unicodedata.normalize("NFKC", title))
    m = re.search(r"(.*?決算短信)", t)
    return re.sub(r"\s|〔.*|\[.*|\(.*", "", m[1]) if m else t


def tanshin_events(code: str) -> list[tuple[str, str]]:
    """[(提出日時 'YYYY-MM-DD HH:MM', 題名)] 古い順・重複なし"""
    ev = {}
    p = CACHE / "ir" / f"{code}.json"
    if p.exists():
        for t, title, _ in json.loads(p.read_text(encoding="utf-8")):
            if is_tanshin(title):
                ev.setdefault(t, title)
    # IRBANK のページに短信が載っていない回がある(約2.5%) → 株探の開示一覧(2025-06-27以降)で補う
    for t, title in load_kabutan_hist().get(code, []) + load_extra().get(code, []):
        if is_tanshin(title) and not any(abs((dt.date.fromisoformat(t[:10]) - dt.date.fromisoformat(k[:10])).days) <= 1 and is_tanshin(v)
                                         and base_period(v) == base_period(title) for k, v in ev.items()):
            ev.setdefault(t, title)
    # それでも短信が無い回: 決算説明資料などだけ載っている日を決算日と推定する(前後20日に短信が無いときだけ)
    if p.exists():
        docs = [(t, title) for t, title, _ in json.loads(p.read_text(encoding="utf-8"))
                if EVENT_DOC.search(title) and not re.search(r"訂正|開催|お知らせ|案内|動画|質疑|書き起こし|ログ", title)]
        for t, title in sorted(docs):
            d = dt.date.fromisoformat(t[:10])
            if not any(abs((d - dt.date.fromisoformat(k[:10])).days) <= 20 for k in ev):
                ev[t] = "（短信の記載なし・推定）" + title
    out, seen = [], set()
    for t, title in sorted(ev.items()):
        b = base_period(title)
        # 期中レビュー完了などに伴う出し直し: 同じ期の短信が先に出ていれば数えない
        if any(w in title for w in REFILE) and b in seen:
            continue
        seen.add(b)
        out.append((t, title))
    return out


_extra = None
_khist = None
EVENT_DOC = re.compile(r"決算説明資料|決算説明会資料|決算の概要|決算資料|決算補足|決算プレゼンテーション|決算報告プレゼンテーション|決算説明会")


def load_kabutan_hist():
    global _khist
    if _khist is None:
        p = CACHE / "events_kabutan.json"
        _khist = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return _khist


def load_extra():
    global _extra
    if _extra is None:
        p = CACHE / "events_extra.json"
        _extra = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return _extra


def bars_of(code):
    from fetch_bars import drop_junk
    p = CACHE / "bars" / f"{code}.json"
    return drop_junk(json.loads(p.read_text(encoding="utf-8"))) if p.exists() else []


def add_months(d: dt.date, n: int) -> dt.date:
    y, m = divmod(d.month - 1 + n, 12)
    y, m = d.year + y, m + 1
    for day in (d.day, 30, 29, 28):
        try:
            return dt.date(y, m, day)
        except ValueError:
            continue


def react_index(days: list[str], when: str) -> int | None:
    """発表日時 → 反応日のインデックス"""
    d, t = when[:10], when[11:16]
    import bisect
    i = bisect.bisect_left(days, d)
    if i < len(days) and days[i] == d and t < close_time(d):
        return i
    j = bisect.bisect_right(days, d)
    return j if j < len(days) else None


def judge_code(code: str, name: str, today: str | None = None) -> list[dict]:
    bars = bars_of(code)
    if len(bars) < 25:
        return []
    days = [b[0] for b in bars]
    C = [b[4] for b in bars]
    V = [b[5] or 0 for b in bars]
    evs = tanshin_events(code)
    reacts = []
    for when, title in evs:
        i = react_index(days, when)
        if i is None:
            # まだ反応日の足が無い(今日の引け後の発表など)
            reacts.append((None, when, title))
        else:
            reacts.append((i, when, title))
    # 同じ反応日の重複をまとめる(最初の発表を残す)
    seen, uniq = set(), []
    for i, when, title in reacts:
        key = i if i is not None else when
        if key in seen:
            continue
        seen.add(key)
        uniq.append((i, when, title))
    rows = []
    for k, (i, when, title) in enumerate(uniq):
        if i is None or i < 21 or days[i] < START:
            continue
        r1 = C[i] / C[i - 1] - 1
        if r1 < R1 - 1e-9:
            continue
        val = sum(C[j] * V[j] for j in range(i - 20, i)) / 20
        if val < VAL:
            continue
        # 次の決算
        nxt = next(((ii, w, t) for ii, w, t in uniq[k + 1:] if ii is None or ii > i), None)
        e3d = add_months(dt.date.fromisoformat(days[i]), 3).isoformat()
        import bisect
        e3 = bisect.bisect_left(days, e3d)
        e3_reached = e3 < len(days)
        end, reason = None, None
        if nxt is not None and nxt[0] is not None and (not e3_reached or nxt[0] <= e3):
            end, reason = nxt[0] - 1, "次の決算の前"
        elif e3_reached:
            end, reason = e3, "3か月後"
        row = dict(
            code=code, name=name, ann=when, title=title, react=days[i],
            prev=round(C[i - 1], 2), close=round(C[i], 2), r1=round(r1 * 100, 2),
            val=round(val / 1e8, 1), e3=e3d,
            next_ann=nxt[1] if nxt else None,
            last=round(C[-1], 2), last_date=days[-1],
            now=round((C[-1] / C[i] - 1) * 100, 2),
            mcap_react=mcap(C[i], code), mcap_now=mcap(C[-1], code),
            val_now=round(sum(C[j] * V[j] for j in range(max(0, len(C) - 20), len(C))) / min(20, len(C)) / 1e8, 1),
        )
        if end is not None:
            r2 = C[end] / C[i] - 1
            hi = max(C[i:end + 1])
            row.update(end=days[end], reason=reason, end_close=round(C[end], 2),
                       r2=round(r2 * 100, 2), maxr=round((hi / C[i] - 1) * 100, 2),
                       status="達成" if r2 >= R2 - 1e-9 else "未達")
        else:
            hi = max(C[i:])
            row.update(end=None, reason=None, r2=None, maxr=round((hi / C[i] - 1) * 100, 2),
                       status="判定待ち")
        rows.append(row)
    return rows


def names():
    u = json.loads(UNIV.read_text(encoding="utf8")) if UNIV.exists() else {}
    n = {k: v["name"] for k, v in u.items()}
    p = CACHE / "names.json"
    if p.exists():
        n.update(json.loads(p.read_text(encoding="utf-8")))
    return n


def build():
    nm = names()
    codes = sorted(p.stem for p in (CACHE / "ir").glob("*.json"))
    extra = load_extra()
    codes = sorted(set(codes) | set(extra))
    rows = []
    for c in codes:
        rows += judge_code(c, unicodedata.normalize("NFKC", nm.get(c, c)))  # 全角英数を半角に(本人の指示 2026-12-20)
    rows.sort(key=lambda r: (r["react"], r["code"]), reverse=True)
    return rows


def main():
    rows = build()
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "data.json"
    old = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    mats = old.get("materials", {})
    m2 = CACHE / "materials.json"
    if m2.exists():
        mats = json.loads(m2.read_text(encoding="utf-8"))
    last = max((r["last_date"] for r in rows), default=None)
    data = dict(updated=old.get("updated"), last_bar=last, rows=rows, materials=mats)
    # updated は「新しく+10%の銘柄が入った日」だけ進める(NEWバッジ用)
    new_keys = {(r["code"], r["react"]) for r in rows} - {(r["code"], r["react"]) for r in old.get("rows", [])}
    if new_keys or not old:
        data["updated"] = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M")
    p.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    mark_new([f"{r['code']}:{r['react']}" for r in rows], seed=not (OUT / "new.json").exists())
    from collections import Counter
    print(len(rows), Counter(r["status"] for r in rows), "new", len(new_keys))
    return rows, new_keys


def mark_new(keys, seed=False):
    """株ログのNEW用(本人の指示 2026-12-22「昨日決算のやつが今日10%上げた場合…ニュータブで表示」)。
    new.json の new_at は、見たことのない「銘柄:反応日」が出たときだけ進める。11:00の暫定(live.py)と
    16:30の確定(build.main)の両方から呼ぶので、暫定でNEWにした銘柄は確定のときにもう一度NEWにはしない。"""
    p = OUT / "new.json"
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M")
    old = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    seen = set(old.get("keys", []))
    add = set(keys) - seen
    new_at = old.get("new_at") or now
    if add and not seed:
        new_at = now
    p.write_text(json.dumps({"updated": now, "new_at": new_at, "added": sorted(add) if add and not seed else old.get("added", []),
                             "keys": sorted(seen | set(keys))}, ensure_ascii=False), encoding="utf-8")
    return add


if __name__ == "__main__":
    main()
