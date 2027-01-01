# -*- coding: utf-8 -*-
"""アクティビストの株主提案タブ（docs/proposals.html）のデータを作る。本人の依頼 2027-01-02。

  python build_proposals.py <一覧PDFから抜いた表のjson> <時価総額・売買代金のjson>
元の一覧は「アクティビストのことがわかるブログ」の公開PDF（2024年〜2026年7月末）。PDFと抜いた表はリポジトリに入れない。
2026年8月以降とブログに無い分は EXTRA に手で足す（TDnetの原本を読んだもの）。
分類（CATS）はこちらで付け直したもの。1件＝1つの会社に1つのファンドが1回の総会で出した提案のまとまり。"""
import json, re, statistics, sys, unicodedata
from collections import Counter
from pathlib import Path

CATS = [  # key, 表示名, 列番号（一覧PDFの丸印の列）, 本文から拾う言葉
    ("div", "増配・特別配当", 8, r"配当性向を|現物配当"),
    ("buy", "自社株買い", 9, r"自社株買いを行う"),
    ("elect", "取締役・監査役を送り込む", 11, None),
    ("remove", "取締役・監査役の解任", 12, None),
    ("decide", "配当を総会でも決められるように", 13, r"配当の決定を総会"),
    ("stock", "役員への株式報酬", 16, r"RS|株式報酬|ストックオプション"),
    ("outside", "社外取締役を過半に・議長を社外に", 15, r"議長は社外|社外取締役が取締役会議長|会長は社外|社外取締役構成|委員長は社外"),
    ("cost", "資本コスト・経営計画の開示", None, r"資本コスト|PBR1倍|資本政策検討|中期経営計画|中計の策定|ポートフォリオ|投資戦略と"),
    ("pay", "役員報酬の開示・見直し", 17, r"クローバック|取締役報酬額|報酬額改|報酬上限|報酬の変更|固定報酬|個別報酬|報酬等の額|報酬を一人|報酬諮問|指名報酬"),
    ("cross", "政策保有株の売却・検証", 10, r"政策保有株式?の(?:検証|目的|現物)"),
    ("pill", "買収防衛策の廃止・歯止め", 14, r"買収防衛策の導入|買収提案の取|基本方針廃止"),
    ("agm", "総会の時期を後ろへ", None, r"基準日を5月|定時総会基準日|有報の総会前"),
    ("parent", "親会社・大株主・創業家との関係", None, r"親会社|子会社管理|上場子会社|上場関係会社|少数株主保護|関連当事者|創業家との|創業家関係|創業者とその|非公開化検討|共同保有|意思決定プロセス関与|JALANAとの合意|みずほFG株保有|オリコ連結"),
    ("panel", "特別委員会・調査", None, r"委員会の?設|委員会設立|監督委員会|第三者委員会|調査する者|瑕疵の調査|検討委員会"),
    ("cancel", "自己株式の消却", None, r"消却"),
    ("amakudari", "天下り・相談役の禁止", None, r"天下り|相談役|顧問"),
    ("other", "その他", None, None),
]
ORDER = [c[0] for c in CATS]
FUND = {"ニッポンアクティブバリューファンド": "ニッポン・アクティブ・バリュー(NAVF)", "ダルトン": "ダルトン", "ストラテジックキャピタル": "ストラテジックキャピタル", "リムジャパン": "リム(LIM)",
        "アセットバリューインベスターズ": "AVI", "スイスアジアFS": "スイスアジア(現アクシウム)", "カナメキャピタル（Japan Absolute Value Fund）": "カナメ", "3Dインベストメント": "3D",
        "ファラロンキャピタル（Taransay Funding Ltd.）": "ファラロン", "ESG投資事業組合（Be Brave）": "Be Brave", "ひびきパースアドバイザーズ": "ひびき・パース"}
NAME = {"ガンホーオンラインエンターテイメント": "ガンホー", "ハイレックスコーポレーション": "ハイレックス", "日本高純度科学": "日本高純度化学", "大阪製鉄": "大阪製鐵", "文化シャッター": "文化シヤッター", "ヤクルト": "ヤクルト本社", "ニッパツ": "日本発条", "巴コーポ": "巴コーポレーション", "オリエントコーポレーション": "オリコ", "トランスコスモス": "トランス・コスモス"}
SKIP = {("6516", "2026/4/21")}  # 山洋電気：5/18に出し直した分と同じ総会なので1件にまとめる
RES = {  # 一覧の書き方では機械で読めないもの、原本で直したもの: (状態, 各議案の賛成率, 補足)
    ("3549", "2024/7/18"): ("否決", [17.56, 16.70, 16.92], "賛成率は臨時報告書で確認"),
    ("5449", "2026/5/12"): ("否決", [62.59, 25.19], "日本製鉄の持ち株を買い取る案は賛成が過半だったが、可決には3分の2が必要で否決"),
    ("8871", "2026/5/15"): ("否決", [30.1, 50.4], "創業者側の持ち株を買い取る案は賛成が過半だったが、可決には3分の2が必要で否決"),
    ("4626", "2025/5/16"): ("否決", [49.90, 24.44], "解任案は否決。ただし会社が出した社長の再任案も賛成46.09%で否決され、社長は退任"),
    ("4549", "2025/5/13", "ダルトン"): ("取り下げ", [], "6人のうち2人を会社の候補に入れることで合意し、取り下げ"),
    ("4549", "2025/5/13", "アセットバリューインベスターズ"): ("一部可決", [73.11, 37.66], "配当を総会でも決められるようにする案が可決。自社株買いは否決"),
    ("3205", "2024/5/24"): ("一部可決", [50.70, 51.15, 51.73, 49.96, 48.96, 49.90], "候補6人のうち3人が可決"),
    ("3593", "2025/5/14"): ("一部可決", [52.1, 38.4, 38.4], "候補3人のうち1人が可決"),
    ("6772", "2025/5/1"): ("可決", [52.62, 51.97], "株主提案がすべて可決。会社側の議案は配当以外が否決"),
    ("3963", "2025/11/12", "アセットバリューインベスターズ"): ("一部可決", [55.15, 58.40, 58.40, 58.44], "解任2人と選任1人が可決。定款変更は賛成58.44%でも3分の2に届かず否決"),
    ("3963", "2026/5/27"): ("一部可決", [63.81, 63.86, 18.27, 18.36], "取締役2人の選任が可決。定款変更は否決"),
    ("8783", "2024/1/26"): ("可決", [75.5], ""),
    ("3302", "2025/2/14"): ("否決", [], "賛成率は開示されていない"),
    ("7477", "2026/4/27"): ("議案にならず", [], "提案は公表されたが招集通知に載らなかった"),
    ("3963", "2025/11/12", "リムジャパン"): ("取り下げ", [], ""),
    ("8746", "2026/7/17"): ("結果未確認", [], ""), ("2168", "2026/7/22"): ("結果未確認", [], ""),
    ("8614", "2024/4/25"): ("否決", [57.3, 49.42, 47.51, 47.36, 47.48, 44.15], "過半の賛成を得た議案もあったが、定款変更は3分の2が必要で否決"),
}
T = "TDnetの原本"
EXTRA = [  # 日付, コード, 会社, ファンド, 分類, 中身, 状態, 賛成率, 補足, 出所
    ("2025-10-03", "6080", "M&Aキャピタル", "パナ・マスター・ファンド", ["div"], ["1株940円の特別配当"], "結果未確認", [], "2025年12月の総会。賛成率は確認できていない", "共同通信PRワイヤー"),
    ("2026-09", "7459", "メディパルHD", "シルチェスター", ["div", "buy", "remove", "decide"], ["会長の解任", "1株122円の特別配当", "上限850億円の自社株買い", "配当を総会でも決められるように"], "一部可決", [99.34, 40.39, 39.50, 37.24], "可決したのは会社も同じ案を出した「配当を総会でも」だけ。解任・特別配当・自社株買いは否決（12月15日の臨時総会）", T),
    ("2026-10-15", "3765", "ガンホー", "ストラテジックキャピタル", ["buy"], ["創業家側の会社が持つ株を会社が買い取る"], "取り下げ", [], "臨時総会を請求し、12月17日に裁判所への申立てを取り下げ", T),
    ("2026-11-17", "4972", "綜研化学", "スイスアジア(現アクシウム)", ["elect", "remove"], ["取締役7人の解任", "取締役12人の選任"], "これから", [], "2027年2月中旬に臨時総会の予定", T),
    ("2026-11-19", "6080", "M&Aキャピタル", "パナ・マスター・ファンド", ["div"], ["1株916円の特別配当"], "結果未確認", [], "2026年12月23日の総会。会社は反対。結果の開示は手元で未確認", T),
    ("2026-12-23", "9307", "杉村倉庫", "リム(LIM)", ["div", "remove", "pay", "cost", "amakudari", "parent", "other"], ["取締役2人の解任", "親会社の野村HDからの天下り禁止", "役員報酬の個別開示", "資本コストの開示", "剰余金の処分", "取締役の経験・株主との対話の規定"], "これから", [], "臨時総会を請求中", T),
]
nf = lambda s: unicodedata.normalize("NFKC", s or "").replace("⼾", "戸").replace("戶", "戸").replace("⻑", "長").replace("⺠", "民").strip()


def status(r, key):
    for k in (key + (r[5],), key):
        if k in RES:
            return RES[k]
    s = nf(r[21])
    v = [float(x) for x in re.findall(r"\d+(?:\.\d+)?(?=\s*[%~〜、,])", s)]
    if "反対" in s:
        v = [round(100 - x, 2) for x in v]
    st = "否決" if "否決" in s else "取り下げ" if s in ("-", "") or "撤回" in s else "可決"
    return st, v, ""


def build(src, mk):
    rows, bad = [], []
    for r in json.loads(Path(src).read_text(encoding="utf8")):
        if not r[1].isdigit() or "アクティビスト" not in r[6].replace(" ", "") or (r[3], r[2]) in SKIP:
            continue
        cats, det, body = [], [], nf(r[18]).replace("指名・報酬", "指名報酬").replace("監査等委員会設置会社", "監査等委員会会社")
        plain = re.sub(r"[、,]", "", body)
        for k, lab, col, rx in CATS:
            mark = nf(r[col]) if col else ""
            if mark or (rx and re.search(rx, plain)):
                cats.append(k)
            m = re.search(r"\((.+)\)", mark)
            if m:
                det.append(f"{lab}：{m[1]}")
        note = [x for x in re.split(r"・(?![A-Za-z]*\))", re.sub(r"\((?:[^()]*(?:総会|取り?下げ|撤回|開示|差し替え|議案|候補|退任)[^()]*)\)", "", body)) if x.strip()]
        known = "|".join(c[3] for c in CATS if c[3])
        note = [x for x in note if not x.strip().startswith("(")]
        rest = [x for x in note if not re.search(known, re.sub(r"[、,]", "", x))]
        if rest or not cats:
            cats.append("other"); bad.append((r[2], r[4], rest, cats))
        st, v, memo = status(r, (r[3], r[2]))
        y, mo, d = map(int, r[2].split("/"))
        rows.append(dict(d=f"{y}-{mo:02d}-{d:02d}", c=r[3], n=NAME.get(nf(r[4]), nf(r[4])), f=FUND.get(r[5], nf(r[5])), h=nf(r[7]).replace("不明", ""), k=sorted(set(cats), key=ORDER.index), t=det + [x.strip() for x in note], s=st, v=v, m=memo, o=""))
    for d, c, n, f, k, t, s, v, m, o in EXTRA:
        rows.append(dict(d=d, c=c, n=n, f=f, h="", k=sorted(k, key=ORDER.index), t=t, s=s, v=v, m=m, o=o))
    M = json.loads(Path(mk).read_text())
    for r in rows:
        x = M.get(r["c"], {}); r["cap"], r["val"] = x.get("cap"), x.get("val")
        r["top"] = max(r["v"]) if r["v"] else None
    rows.sort(key=lambda r: (r["d"], r["c"]), reverse=True)
    return rows, bad


if __name__ == "__main__":
    rows, bad = build(*sys.argv[1:3])
    out = Path(__file__).parent / "docs" / "data_proposal" / "data.json"
    out.write_text(json.dumps(dict(updated="2027-01-02", price_date="2026-12-30", cats=[c[:2] for c in CATS], rows=rows), ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    N = len(rows); print(N, "件", len({r["c"] for r in rows}), "社", len({r["f"] for r in rows}), "ファンド")
    for k, lab, *_ in CATS:
        y = lambda yy: (sum(k in r["k"] for r in rows if r["d"][:4] == yy), sum(r["d"][:4] == yy for r in rows))
        print(f"{lab}\t{sum(k in r['k'] for r in rows)}\t{sum(k in r['k'] for r in rows)/N:.1%}\t", *[f"{a/b:.0%}" for a, b in map(y, ("2024", "2025", "2026"))])
    print(Counter(r["s"] for r in rows)); print(Counter(r["f"] for r in rows).most_common(12))
    tops = [r["top"] for r in rows if r["top"] is not None and r["c"] + r["d"] != "74592026-09"]
    print("最高賛成率 中央", statistics.median(tops), len(tops), "30%以上", sum(t >= 30 for t in tops), "40%以上", sum(t >= 40 for t in tops))
    if "-v" in sys.argv:
        for b in bad: print("その他:", b)
        for r in rows: print(r["d"], r["n"], r["f"], r["k"], r["s"], r["v"], r["t"] if "cost" in r["k"] or "panel" in r["k"] else "")
