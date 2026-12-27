"""EDINETの有報・四半期報告書・半期報告書（CSV）から、売掛金・売上・のれん・純資産・総資産を期ごとに取り出す。

使い方（モジュール）:
    rows = history(code4, edlist_dir, cache_dir)   # 期末の古い順に dict のリスト
edlist_dir … 日付ごとの書類一覧（YYYY-MM-DD.json。docID, secCode, docTypeCode, periodEnd などを持つ）
cache_dir  … 取ったCSVのzipを置く場所
EDINET API のキーは環境変数 EDINET_API_KEY（クラウドではプロキシが付けるので空でよい）。
"""
import csv
import io
import json
import os
import time
import urllib.request
import zipfile
from pathlib import Path

API = "https://api.edinet-fsa.go.jp/api/v2/documents/{}?type=5&Subscription-Key={}"

AR = ("jppfs_cor:AccountsReceivableTrade", "jppfs_cor:NotesReceivableTrade", "jppfs_cor:NotesAndAccountsReceivableTrade",
      "jppfs_cor:NotesAndAccountsReceivableTradeAndContractAssets", "jppfs_cor:AccountsReceivableTradeAndContractAssets",
      "jppfs_cor:NotesReceivableAccountsReceivableFromCompletedConstructionContractsAndOtherCNS",
      "jppfs_cor:AccountsReceivableFromCompletedConstructionContractsCNS", "jppfs_cor:OperatingAccountsReceivableCA",
      "jppfs_cor:AccountsReceivableTradeCAINV", "jpigp_cor:TradeAndOtherReceivablesCAIFRS")
SALES = ("jppfs_cor:NetSales", "jpigp_cor:RevenueIFRS", "jppfs_cor:OperatingRevenue1", "jppfs_cor:OperatingRevenueINV",
         "jppfs_cor:NetSalesOfCompletedConstructionContractsCNS", "jpigp_cor:Revenue2IFRS", "jpigp_cor:NetSalesIFRS",
         "jpcrp_cor:NetSalesSummaryOfBusinessResults", "jpcrp_cor:RevenueIFRSSummaryOfBusinessResults")
ONE = {
    "のれん": ("jppfs_cor:Goodwill", "jpigp_cor:GoodwillIFRS"),
    "純資産": ("jppfs_cor:NetAssets", "jpigp_cor:EquityIFRS"),
    "総資産": ("jppfs_cor:Assets", "jpigp_cor:AssetsIFRS"),
    "減損損失": ("jppfs_cor:ImpairmentLossEL", "jppfs_cor:ImpairmentLoss", "jpigp_cor:ImpairmentLossesIFRS",
              "jppfs_cor:ImpairmentLossOpeCF", "jpigp_cor:ImpairmentLossesOpeCFIFRS"),
}
CF = {
    "純利益": ("jppfs_cor:ProfitLoss", "jpigp_cor:ProfitLossIFRS", "jppfs_cor:ProfitLossAttributableToOwnersOfParent",
            "jpcrp_cor:ProfitLossAttributableToOwnersOfParentSummaryOfBusinessResults", "jpcrp_cor:NetIncomeLossSummaryOfBusinessResults",
            "jpcrp_cor:ProfitLossAttributableToOwnersOfParentIFRSSummaryOfBusinessResults"),
    "営業CF": ("jppfs_cor:NetCashProvidedByUsedInOperatingActivities", "jpigp_cor:NetCashProvidedByUsedInOperatingActivitiesIFRS",
             "jpcrp_cor:NetCashProvidedByUsedInOperatingActivitiesSummaryOfBusinessResults",
             "jpcrp_cor:CashFlowsFromUsedInOperatingActivitiesIFRSSummaryOfBusinessResults",
             "jpcrp_cor:CashFlowsFromUsedInOperatingActivitiesUSGAAPSummaryOfBusinessResults"),
    "投資CF": ("jppfs_cor:NetCashProvidedByUsedInInvestmentActivities", "jpigp_cor:NetCashProvidedByUsedInInvestingActivitiesIFRS",
             "jpcrp_cor:NetCashProvidedByUsedInInvestingActivitiesSummaryOfBusinessResults",
             "jpcrp_cor:CashFlowsFromUsedInInvestingActivitiesIFRSSummaryOfBusinessResults",
             "jpcrp_cor:CashFlowsFromUsedInInvestingActivitiesUSGAAPSummaryOfBusinessResults"),
}
KIND = {"120": "有報", "130": "有報（訂正）", "140": "四半期", "150": "四半期（訂正）", "160": "半期", "170": "半期（訂正）"}


def fetch_csv(doc_id, cache):
    f = Path(cache) / f"{doc_id}_csv.zip"
    if f.exists() and f.stat().st_size > 0:
        return f.read_bytes()
    key = os.environ.get("EDINET_API_KEY", "dummy")
    for i in range(4):
        try:
            with urllib.request.urlopen(API.format(doc_id, key), timeout=120) as r:
                body, ct = r.read(), r.headers.get("Content-Type", "")
            if "json" in ct:
                return None
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(body)
            return body
        except Exception:
            time.sleep(5 * (i + 1))
    return None


def parse(body):
    """{要素ID: {(コンテキストID): 値}} を返す。jpcrp/jppfs/jpigp の本表のCSVだけ読む。"""
    vals = {}
    with zipfile.ZipFile(io.BytesIO(body)) as zf:
        for n in zf.namelist():
            if not n.endswith(".csv") or "/jpaud" in n:
                continue
            txt = zf.read(n).decode("utf-16", errors="ignore")
            for row in csv.reader(io.StringIO(txt), delimiter="\t"):
                if len(row) < 9 or row[0] == "要素ID":
                    continue
                el, ctx, v = row[0], row[2], row[8]
                try:
                    v = float(v)
                except ValueError:
                    continue
                vals.setdefault(el, {})[ctx] = v
    return vals


def pick(vals, names, ctxs, add=False):
    """連結を優先し、無ければ個別（_NonConsolidatedMember）。add=True なら names を足し合わせる。"""
    for suffix in ("", "_NonConsolidatedMember"):
        for c in ctxs:
            got = [vals[n][c + suffix] for n in names if n in vals and c + suffix in vals[n]]
            if got:
                return sum(got) if add else got[0]
    return None


def extract(body, kind):
    v = parse(body)
    if kind.startswith("有報"):
        inst, dur, pinst, pdur = ["CurrentYearInstant"], ["CurrentYearDuration"], ["Prior1YearInstant"], ["Prior1YearDuration"]
    else:
        inst = ["CurrentQuarterInstant", "InterimInstant", "CurrentInterimInstant"]
        dur = ["CurrentYTDDuration", "InterimDuration", "CurrentInterimDuration"]
        pinst, pdur = ["Prior1YearInstant"], ["Prior1YTDDuration", "Prior1InterimDuration"]
    out = {
        "売掛金": pick(v, AR, inst, add=True), "売上": pick(v, SALES, dur),
        "前期末売掛金": pick(v, AR, pinst, add=True), "前年同期売上": pick(v, SALES, pdur),
    }
    for k, names in ONE.items():
        out[k] = pick(v, names, dur if k == "減損損失" else inst)
    for k, names in CF.items():
        out[k] = pick(v, names, dur)
    out["前期末のれん"] = pick(v, ONE["のれん"], pinst)
    return {k: (round(x / 1e8, 2) if x is not None else None) for k, x in out.items()}


def docs_for(code4, edlist_dir):
    out = []
    for f in sorted(Path(edlist_dir).glob("*.json")):
        for d in json.loads(f.read_text(encoding="utf-8")):
            if (d.get("secCode") or "")[:4] == code4 and d.get("csvFlag") == "1" and d.get("withdrawalStatus") == "0":
                out.append(d)
    return out


def history(code4, edlist_dir, cache_dir, sleep=0.3):
    rows = []
    docs = docs_for(code4, edlist_dir)
    # 同じ期末の訂正は新しいものを使う
    latest = {}
    for d in docs:
        key = (d.get("periodEnd"), d["docTypeCode"][:2])
        if key not in latest or d["submitDateTime"] > latest[key]["submitDateTime"]:
            latest[key] = d
    for d in sorted(latest.values(), key=lambda x: (x.get("periodEnd") or "", x["submitDateTime"])):
        body = fetch_csv(d["docID"], cache_dir)
        time.sleep(sleep)
        if not body:
            continue
        kind = KIND.get(d["docTypeCode"], d["docTypeCode"])
        r = {"期末": d.get("periodEnd"), "期首": d.get("periodStart"), "書類": kind, "提出日": (d["submitDateTime"] or "")[:10],
             "書類ID": d["docID"], "会社名": d.get("filerName")}
        try:
            r.update(extract(body, kind))
        except zipfile.BadZipFile:
            continue
        rows.append(r)
    return rows
