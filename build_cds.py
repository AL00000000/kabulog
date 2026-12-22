# -*- coding: utf-8 -*-
"""「見るべきその他指数」タブの CDS(5年)を作る。AI関連企業の個別CDSと、北米の投資適格/ハイイールドの指数CDS。

取得元: DTCC の公開約定データ(米国の規制で公開が義務づけられている、スワップの約定の速報)
  個別企業CDS = SEC 側  https://pddata.dtcc.com/ppd/api/report/cumulative/sec/SEC_CUMULATIVE_CREDITS_YYYY_MM_DD.zip
  指数CDS(CDX) = CFTC 側 https://pddata.dtcc.com/ppd/api/report/cumulative/cftc/CFTC_CUMULATIVE_CREDITS_YYYY_MM_DD.zip
  米国の当事者が絡む約定だけが載る。取引の無い日は値が無い(空白)。

約定の値の載り方は2通り:
  ・スプレッドそのもの(「Spread-Leg 1」。小数=0.0388 なら 388bp)
  ・標準クーポン(100bp か 500bp)+前払い金(「Other payment amount」。経過クーポンを差し引いた正味の受け渡し額)
    → 前払い金をスプレッドに直す(ISDA標準に近い計算:回収率40%・ハザード一定・割引率4.6%・四半期払い)。
      割引率は、同じ行にスプレッドと前払い金が両方載っている約定に合わせた(2026-12-04の8件で誤差±1bp前後)。
      前払い金は向き(どちらが払ったか)が公開されないので、スプレッドがクーポンより上か下かは、
      その日のスプレッド表示の約定(無ければ前後の日の値)に近い方を採る。
  ・元本は500万ドル超が「5,000,000+」と伏せられるが、前払い金は500万ドル分で載っている(同じ日の300万ドルの約定と比率が一致)。
1日の値 = その日に約定した5年物(標準の満期日)の中央値。

出力: docs/data_miru/cds.json {"updated", "names": [{key, name, group, d: [日付], v: [bp], n: [約定数]}]}
キャッシュ: cache_dtcc/ に1日1ファイル(対象銘柄の約定だけ抜き出したもの)。初回は1年分を取りに行く。
build_miru.py の最後に呼ばれる。単独でも `py build_cds.py` で作り直せる。
"""
import csv
import datetime as dt
import io
import json
import math
import re
import statistics
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

BASE = Path(__file__).parent
CACHE = BASE / "cache_dtcc"
OUT = BASE / "docs" / "data_miru" / "cds.json"
UA = {"User-Agent": "Mozilla/5.0"}
START = dt.date(2025, 12, 1)
R = 0.4          # 回収率
RATE = 0.046     # 割引率(同じ行にスプレッドと前払い金がある約定に合わせた)

# key, 表示名, 欄(hy=高利回りの水準/ig=投資適格の水準), DTCC の参照組織名に当てる正規表現
NAMES = [
    ("crwv", "CoreWeave", "hy", r"^COREWEAVE[; ,]*INC\.?$"),
    ("para", "Paramount", "hy", r"^PARAMOUNT GLOBAL$|^PARAMOUNT SKYDANCE CORP"),
    ("sbg", "ソフトバンクG", "hy", r"^SOFTBANK GROUP CORP\.?$|^SOFTBANK$"),
    ("orcl", "Oracle", "hy", r"^ORACLE CORP(ORATION)?\.?$|^ORACLE COP$"),
    ("spacex", "SpaceX", "hy", r"^SPACE EXPL(ORATION)?\.? TECH(NOLOGIES)?\.? CORP\.?$"),
    ("avgo", "Broadcom", "hy", r"^BROADCOM INC\.?$"),
    ("nvda", "NVIDIA", "ig", r"^NVIDIA CORP(ORATION)?\.?$"),
    ("eqix", "Equinix", "ig", r"^EQUINIX[; ,]*INC\.?$"),
    ("meta", "Meta", "ig", r"^META PLATFORMS[; ,]*INC\.?$"),
    ("googl", "Alphabet", "ig", r"^ALPHABET INC\.?$"),
    ("amzn", "Amazon", "ig", r"^AMAZON\.?COM[; ,]*INC\.?$|^AMAZON COM INC$"),
    ("msft", "Microsoft", "ig", r"^MICROSOFT CORP(ORATION)?\.?$"),
    ("amd", "AMD", "ig", r"^ADVANCED MICRO DEVICES[; ,]*INC\.?$"),
    ("intc", "Intel", "hy", r"^INTEL CORP(ORATION)?\.?$"),
    ("dell", "Dell", "ig", r"^DELL INC\.?$"),
]
INDEX = [("cdxhy", "北米ハイイールド(CDX HY)", "hy", "CDX.NA.HY"), ("cdxig", "北米投資適格(CDX IG)", "ig", "CDX.NA.IG")]
RX = [(k, re.compile(p)) for k, _, _, p in NAMES]


# ---------- CDS の計算 ----------
def imm_prev(d):
    for y in (d.year, d.year - 1):
        for m in (12, 9, 6, 3):
            x = dt.date(y, m, 20)
            if x <= d:
                return x


def five_year(d):
    """その日の5年物の標準の満期日(3/20と9/20に切り替わる)"""
    if d < dt.date(d.year, 3, 20):
        return dt.date(d.year + 4, 12, 20)
    if d < dt.date(d.year, 9, 20):
        return dt.date(d.year + 5, 6, 20)
    return dt.date(d.year + 5, 12, 20)


def rpv01(s, trade, mat):
    lam = s / (1 - R)
    a0 = imm_prev(trade + dt.timedelta(1))
    pv, prev, y, m = 0.0, a0, a0.year, a0.month
    while prev < mat:
        m += 3
        if m > 12:
            m, y = m - 12, y + 1
        p = min(dt.date(y, m, 20), mat)
        t, t0 = (p - trade).days / 365.0, max(0.0, (prev - trade).days / 365.0)
        q, df, frac = math.exp(-lam * t), math.exp(-RATE * t), (p - prev).days / 360.0
        pv += frac * q * df + 0.5 * frac * (math.exp(-lam * t0) - q) * df
        prev = p
    return pv


def payment(s, c, trade, mat, clean=False):
    """買い手が払う額(元本比)。clean=False は経過クーポンを差し引いた正味(DTCCの前払い金)"""
    step = trade + dt.timedelta(1)
    acc = (step - imm_prev(step)).days / 360.0
    up = (s - c) * (rpv01(s, trade, mat) - acc)
    return up if clean else up - c * acc


def implied(u, c, trade, mat, clean=False):
    lo, hi = 1e-5, 0.6
    f = lambda s: payment(s, c, trade, mat, clean) - u  # noqa: E731
    if f(lo) > 0 or f(hi) < 0:
        return None
    for _ in range(50):
        mid = (lo + hi) / 2
        if f(mid) > 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def num(x):
    try:
        return float(str(x).replace(",", "").replace("+", ""))
    except ValueError:
        return None


# ---------- 取得とキャッシュ ----------
def fetch_zip(kind, d):
    K = kind.upper()
    url = f"https://pddata.dtcc.com/ppd/api/report/cumulative/{kind}/{K}_CUMULATIVE_CREDITS_{d:%Y_%m_%d}.zip"
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None          # まだ出ていない日・休日
            time.sleep(2 + i * 3)
        except Exception:  # noqa: BLE001
            time.sleep(2 + i * 3)
    raise RuntimeError(f"{K} {d} が取れない")


def rows_of(blob):
    z = zipfile.ZipFile(io.BytesIO(blob))
    for n in z.namelist():
        if n.lower().endswith(".csv"):
            yield from csv.DictReader(io.TextIOWrapper(z.open(n), encoding="utf-8", errors="replace"))


def extract(d):
    """その日の対象の約定だけを抜き出して cache_dtcc/YYYY-MM-DD.json に置く。出ていない日は None"""
    fn = CACHE / f"{d.isoformat()}.json"
    if fn.exists():
        return json.loads(fn.read_text(encoding="utf-8"))
    sec, cftc = fetch_zip("sec", d), fetch_zip("cftc", d)
    if sec is None and cftc is None:
        return None
    out = []
    for kind, blob in (("sec", sec), ("cftc", cftc)):
        if blob is None:
            continue
        for r in rows_of(blob):
            if r.get("Action type") != "NEWT":
                continue
            fisn = r.get("UPI FISN") or ""
            if kind == "sec":
                if not fisn.startswith("NA/CDS Corp SN"):
                    continue
                nm = (r.get("Underlying Asset Name") or "").upper().strip()
                key = next((k for k, rx in RX if rx.search(nm)), None)
            else:
                if fisn != "NA/CDS Corp Idx":
                    continue
                und = (r.get("UPI Underlier Name") or "").strip()
                key = next((k for k, _, _, u in INDEX if und == u), None)
            if not key:
                continue
            out.append({"k": key, "t": (r.get("Execution Timestamp") or "")[:10], "m": r.get("Expiration Date"),
                        "c": num(r.get("Fixed rate-Leg 1")), "s": num(r.get("Spread-Leg 1")),
                        "p": num(r.get("Price")), "u": num(r.get("Other payment amount")),
                        "n": r.get("Notional amount-Leg 1") or ""})
    CACHE.mkdir(exist_ok=True)
    fn.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


# ---------- 1日の値 ----------
def roots(tr):
    """約定1件から考えられるスプレッド(bp)。("direct", 値) か ("up", 上側の値, 下側の値)。使えなければ None"""
    try:
        td, mat = dt.date.fromisoformat(tr["t"]), dt.date.fromisoformat(tr["m"])
    except (TypeError, ValueError):
        return None
    if mat != five_year(td):
        return None
    s = tr.get("s")
    if tr["k"] == "cdxhy":
        # CDX HY は価格で取引される(スプレッドの欄に 105.47 や 0.010547 の形で価格が入る)。価格→スプレッド
        px = tr.get("p") or s
        if not px:
            return None
        px = px if px > 2 else px * 1e4
        if not 80 < px < 120:
            return None
        x = implied((100 - px) / 100, 0.05, td, mat, clean=True)
        return ("direct", x * 1e4) if x else None
    if s:
        v = s if s > 1 else s * 1e4                       # 小数(0.0388)と bp(107.6)の両方がある
        # 0.000153(=1.5bp)のような値が混ざる(スプレッドでない数字が入っている)。10bp未満は捨てる
        return ("direct", v) if v >= 10 else None
    c = tr.get("c") or 0.01
    u, n = tr.get("u"), num(tr.get("n"))
    if not u or not n:
        return None
    if "+" in tr.get("n", ""):
        n = 5_000_000
    hi, lo = implied(u / n, c, td, mat), implied(-u / n, c, td, mat)
    return ("up", hi * 1e4 if hi else None, lo * 1e4 if lo else None)


def day_states(trades):
    """その日の候補。スプレッド表示の約定があればそれで1つに決まる。無ければ「クーポンより上」「下」の2つ"""
    rs = [r for r in (roots(t) for t in trades) if r]
    direct = [r[1] for r in rs if r[0] == "direct"]
    his = [r[1] for r in rs if r[0] == "up" and r[1]]
    los = [r[2] for r in rs if r[0] == "up" and r[2]]
    if direct:
        ref = statistics.median(direct)
        side = [] if not (his or los) else (his if (not los or (his and abs(statistics.median(his) - ref) <= abs(statistics.median(los) - ref))) else los)
        v = direct + side
        return [(statistics.median(v), len(v))]
    out = []
    if his:
        out.append((statistics.median(his), len(his)))
    if los:
        out.append((statistics.median(los), len(los)))
    return out


def build(days):
    by = {}
    for d, trades in days:
        for tr in trades:
            by.setdefault(tr["k"], {}).setdefault(tr["t"], []).append(tr)
    names = []
    for key, name, group, *_ in NAMES + INDEX:
        daymap = by.get(key, {})
        dates, states = [], []
        for t in sorted(daymap):
            st = [x for x in day_states(daymap[t]) if 1 <= x[0] <= 5000]
            if st:
                dates.append(t)
                states.append(st)
        if not dates:
            continue
        # 前払い金の向きが分からない日は、日々の変化(対数)の合計が一番小さくなる並びを選ぶ(ビタビ法)
        cost = [[0.0] * len(states[0])]
        back = [[0] * len(states[0])]
        for i in range(1, len(states)):
            row, bk = [], []
            for v, _ in states[i]:
                best = min(range(len(states[i - 1])), key=lambda j: cost[-1][j] + abs(math.log(v / states[i - 1][j][0])))
                row.append(cost[-1][best] + abs(math.log(v / states[i - 1][best][0])))
                bk.append(best)
            cost.append(row)
            back.append(bk)
        k = min(range(len(cost[-1])), key=lambda j: cost[-1][j])
        pick = [0] * len(states)
        for i in range(len(states) - 1, -1, -1):
            pick[i] = k
            k = back[i][k]
        v_all = [states[i][pick[i]][0] for i in range(len(states))]
        n_all = [states[i][pick[i]][1] for i in range(len(states))]
        # 約定が1件だけで前後3日分の中央値から大きく外れる日は外す(誤報告・端数の小口約定)
        keep = []
        for i, v in enumerate(v_all):
            near = v_all[max(0, i - 3):i] + v_all[i + 1:i + 4]
            if n_all[i] == 1 and len(near) >= 2:
                m = statistics.median(near)
                if not 0.65 * m <= v <= 1.5 * m:
                    continue
            keep.append(i)
        dates = [dates[i] for i in keep]
        v_out = [round(v_all[i], 1) for i in keep]
        n_out = [n_all[i] for i in keep]
        names.append({"key": key, "name": name, "group": group, "d": dates, "v": v_out, "n": n_out})
    return names


def main():
    today = dt.date.today()
    days, d, got = [], START, 0
    while d < today:
        if d.weekday() < 5:
            tr = extract(d)
            if tr is not None:
                days.append((d, tr))
                got += 1
        d += dt.timedelta(1)
    names = build(days)
    if not names:
        raise SystemExit("CDSが1本も作れなかった")
    out = {"updated": max(x["d"][-1] for x in names), "fetched": dt.datetime.now().isoformat(timespec="seconds"),
           "source": "DTCC 公開約定データ(SEC/CFTC)", "names": names}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for x in names:
        print(f"  {x['name']}: {len(x['d'])}日 最新 {x['d'][-1]} {x['v'][-1]}bp ({x['n'][-1]}件)", flush=True)
    print(f"cds.json: {len(names)}本 / {got}日分", flush=True)
    try:
        import cds_notice                       # CoreWeave の新しい値を muse に通知させる(本人の依頼 2026-12-22)
        cds_notice.main()
    except Exception as e:                      # noqa: BLE001
        print(f"cds_crwv_latest の作成に失敗: {e}", flush=True)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
