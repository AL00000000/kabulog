"""「売掛金・のれんチェック」と「売掛金の粉飾・のれん減損の過去事例」のタブのデータを作る。

入力:
  --alerts   bs_alerts.py --json の出力（1行1件）。既存の docs/data_bscheck/data.json に足し合わせる
  --daystats 「YYYY-MM-DD|N 件（決算短信 M 件を確認）」の行（bs_alerts を日ごとに回した結果）
  --cases    過去事例の一覧（bs_check/cases.json）。指定したときだけ作り直す
  --edlist   EDINETの書類一覧（日付ごとのJSON）。bs_check/edinet_index.json.gz に畳んで保存し、次回からはそれを使う
  --cache    EDINETのCSVのzipの置き場所（公開しない）
出力: docs/data_bscheck/data.json（チェック）, docs/data_bscheck/cases.json（過去事例）
"""
import argparse
import datetime as dt
import gzip
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import edinet_hist as eh  # noqa: E402
import market  # noqa: E402

DOCS = HERE.parent / "docs" / "data_bscheck"
INDEX = HERE / "edinet_index.json.gz"


def load_index(edlist):
    idx = json.loads(gzip.decompress(INDEX.read_bytes())) if INDEX.exists() else {}
    if edlist:
        seen = {d["docID"] for v in idx.values() for d in v}
        for f in sorted(Path(edlist).glob("*.json")):
            for d in json.loads(f.read_text(encoding="utf-8")):
                c = (d.get("secCode") or "")[:4]
                if c and d["docID"] not in seen and d.get("csvFlag") == "1" and d.get("withdrawalStatus") == "0":
                    idx.setdefault(c, []).append({k: d.get(k) for k in (
                        "docID", "docTypeCode", "periodStart", "periodEnd", "submitDateTime", "filerName", "docDescription")})
        INDEX.write_bytes(gzip.compress(json.dumps(idx, ensure_ascii=False, separators=(",", ":")).encode()))
    return idx


def real_end(d):
    """書類の対象期間の末日。一覧の periodEnd は事業年度の末日なので、四半期・半期は表題の（…－YYYY/MM/DD）から取る。"""
    m = re.findall(r"(\d{4})/(\d{2})/(\d{2})", d.get("docDescription") or "")
    return f"{m[-1][0]}-{m[-1][1]}-{m[-1][2]}" if m else d.get("periodEnd")


def history(code4, idx, cache, since=None, until=None, original=False):
    """original=True なら、訂正ではなく最初に出た書類（当時の投資家が見た数字）を使う。"""
    latest = {}
    for d in idx.get(code4, []):
        if until and (d.get("submitDateTime") or "")[:10] > until:
            continue
        key = (real_end(d), {"13": "12", "15": "14", "17": "16"}.get(d["docTypeCode"][:2], d["docTypeCode"][:2]))   # 訂正（130/150/170）は同じ期の元の書類を置き換える
        newer = d["submitDateTime"] > latest[key]["submitDateTime"] if key in latest else True
        if key not in latest or (newer != original):
            latest[key] = d
    rows = []
    for d in sorted(latest.values(), key=lambda x: (real_end(x) or "", x["submitDateTime"])):
        end = real_end(d) or ""
        if since and end < since:
            continue
        body = eh.fetch_csv(d["docID"], cache)
        if not body:
            continue
        kind = eh.KIND.get(d["docTypeCode"], d["docTypeCode"])
        r = {"期末": end, "書類": kind, "提出日": (d.get("submitDateTime") or "")[:10], "書類ID": d["docID"]}
        try:
            r.update(eh.extract(body, kind))
        except Exception:
            continue
        rows.append(r)
    return rows


def code4(c):
    c = (c or "").strip()
    return c[:4] if len(c) == 5 else c


def refill(x, new):
    """履歴を入れ替える。EDINETが使えず空で返ったときは、前の履歴を残す。"""
    if new or "履歴" not in x:
        x["履歴"] = new


def lacks_cf(x):
    """キャッシュフローを足す前(2026-12-28より前)に作った履歴か、まだ空の履歴。"""
    return not x.get("履歴") or any("営業CF" not in r for r in x["履歴"])


def build_checks(a, idx):
    out = DOCS / "data.json"
    old = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {"alerts": [], "days": []}
    alerts = {(x["日付"], x["コード"], x["種類"], x["表題"]): x for x in old["alerts"]}
    if a.alerts:
        for ln in Path(a.alerts).read_text(encoding="utf-8").splitlines():
            ln = ln.strip()
            if not ln.startswith("{"):
                continue
            x = json.loads(ln)
            x["コード"] = code4(x["コード"])
            x["訂正"] = "訂正" in x.get("表題", "")
            k = (x["日付"], x["コード"], x["種類"], x["表題"])
            if k not in alerts:
                alerts[k] = x
    days = {d["日付"]: d for d in old["days"]}
    if a.daystats:
        for ln in Path(a.daystats).read_text(encoding="utf-8").splitlines():
            m = re.match(r"(\d{4}-\d{2}-\d{2})\|(\d+) 件（決算短信 (\d+) 件を確認）", ln)
            if m:
                days[m.group(1)] = {"日付": m.group(1), "該当": int(m.group(2)), "確認": int(m.group(3))}
    today = dt.date.today().isoformat()
    for x in alerts.values():
        c = x["コード"]
        if x.get("時価総額_億円") is None or x.get("市場_取得日") != today:
            mc, to = (None, None) if x.get("delisted") else market.mcap_turnover(c)
            x["時価総額_億円"], x["売買代金20日_億円"], x["市場_取得日"] = mc, to, today
        if lacks_cf(x) or a.refresh_hist:
            refill(x, history(c, idx, a.cache, since=str(int(x["日付"][:4]) - 5)))
    data = {
        "更新": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "線": {
            "のれん": "増加額が前期末の純資産の10%以上、かつ前期末の1.5倍以上（AIの案・本人は未決）",
            "売掛金": "通期の決算短信だけ。売掛金の伸び−売上の伸びが30ポイント以上（本人決定 2026-12-25）、かつ増加額が前期末の純資産の5%以上（AIの案・本人は未決）",
            "FCF": "通期の決算短信だけ。2期続けて純利益が黒字なのに、2期ともフリーCF（営業CF＋投資CF）が赤字、かつ2期合計の営業CFが純利益の半分未満（AIの案・本人は未決）",
            "在庫": "通期の決算短信だけ。棚卸資産の伸び−売上の伸びが30ポイント以上、かつ増加額が前期末の純資産の5%以上（AIの案・本人了承 2027-01-01）",
            "両建て": "通期の決算短信だけ。売掛金と買掛金がどちらも売上より20ポイント以上速く伸び、どちらの増加額も前期末の純資産の3%以上（AIの案・本人了承 2027-01-01）",
            "現預金": "通期の決算短信だけ。現預金が月商（売上÷12）の何か月分かが前期末の1.5倍以上かつ2か月分以上増え、有利子負債も増えて現預金の半分以上あり、現預金の増加額が前期末の純資産の10%以上（AIの案・本人了承 2027-01-01）",
            "開示": "決算短信以外の開示も含め、表題に「会計監査人の異動」「決算発表の延期」「提出期限の延長」「調査委員会」「不適切な会計・不正」「継続企業の前提・意見不表明・限定付適正」が入ったもの（AIの案・本人了承 2027-01-01）",
        },
        "alerts": sorted(alerts.values(), key=lambda x: (x["日付"], x.get("時刻", "")), reverse=True),
        "days": sorted(days.values(), key=lambda x: x["日付"], reverse=True),
    }
    DOCS.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"チェック: {len(data['alerts'])} 件・{len(data['days'])} 日")


def build_cases(a, idx):
    cases = json.loads(Path(a.cases).read_text(encoding="utf-8"))
    out = DOCS / "cases.json"
    old = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    today = dt.date.today().isoformat()
    for group in ("fraud", "goodwill"):
        for x in cases[group]:
            c = x["code"]
            ev = x.get("date") or today
            y = int(ev[:4])
            x["履歴"] = next((o.get("履歴", []) for o in old.get(group, []) if o["code"] == c), [])
            refill(x, history(c, idx, a.cache, since=f"{y - 6}-01-01", until=f"{y + 2}-12-31", original=(group == "fraud")))
            x["事件日"] = ev
            mc, to = (None, None) if x.get("delisted") else market.mcap_turnover(c)
            x["時価総額_億円"], x["売買代金20日_億円"], x["市場_取得日"] = mc, to, today
    cases["更新"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    DOCS.mkdir(parents=True, exist_ok=True)
    (DOCS / "cases.json").write_text(json.dumps(cases, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"過去事例: 粉飾 {len(cases['fraud'])} 社・のれん {len(cases['goodwill'])} 社")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--alerts")
    ap.add_argument("--daystats")
    ap.add_argument("--cases")
    ap.add_argument("--edlist")
    ap.add_argument("--cache", default=str(Path.home() / ".cache" / "bscheck_edinet"))
    ap.add_argument("--refresh-hist", action="store_true")
    a = ap.parse_args()
    idx = load_index(a.edlist)
    build_checks(a, idx)
    if not a.cases and idx:   # 過去事例の履歴にキャッシュフローがまだ無ければ、1回だけ作り直す
        c = DOCS / "cases.json"
        if c.exists() and any("営業CF" not in r for g in ("fraud", "goodwill")
                              for x in json.loads(c.read_text(encoding="utf-8"))[g] for r in x.get("履歴", [])):
            a.cases = str(HERE / "cases.json")
    if a.cases:
        build_cases(a, idx)


if __name__ == "__main__":
    main()
