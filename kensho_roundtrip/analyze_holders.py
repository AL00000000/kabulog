# 上がった株に海外のお金が入ったかを、株探の大株主上位10名で確かめる。
# 海外比率 = 上位10名のうち海外の名義(カストディアン・海外金融機関・政府系ファンド等)の持株比率の合計
# 信託口比率 = 日本マスタートラスト・日本カストディ等(国内の投信・年金・パッシブがここに入る)
# 上がった日の直前の基準日(H0)と、その12か月後の基準日(H1)の差を、
# 同じ時価総額帯・同じ基準日の全銘柄(対照群)の差と比べる。
import bisect, json, math, random, re, statistics as st, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "kensho_yearly"))
import analyze as A  # noqa: E402

FOREIGN = re.compile(
    r"ステート[･・ ]?ストリート|ノーザン[･・ ]?トラスト|ＪＰモルガン|JPモルガン|JPMORGAN|ＪＰＭ|JPM|ジエ?ー?ピー[･・ ]?モルガン|"
    r"ＢＮＹ|BNY|ビーエヌワイ|ニユ?ーヨーク|ニューヨーク|メロン|ＨＳＢＣ|HSBC|バークレイズ|シティ(バンク|グループ|[･・ ]?ゴールド)|"
    r"ゴールドマン|モルガン[･・ ]?スタンレー|ＭＳＩＰ|MSIP|ＵＢＳ|UBS|ユービーエス|チェース|ＢＢＨ|BBH|ブラウン[･・ ]?ブラザーズ|"
    r"ＢＮＰ|BNP|パリバ|ソシエテ|ドイツ銀行|ドイチェ|スタンダード[･・ ]?チャータード|ＳＳＢＴＣ|SSBTC|エスエスビーテイ|"
    r"ノルウェー|ＧＯＶＥＲＮＭＥＮＴ|GOVERNMENT|ＧＩＣ|GIC|アブダビ|クウェート|サウジ|カタール|テマセク|"
    r"クリアストリーム|ユーロクリア|ＣＬＥＡＲＳＴＲＥＡＭ|ＥＵＲＯＣＬＥＡＲ|"
    r"ケイマン|バミューダ|ＳＩＣＡＶ|SICAV|\(Lux\)|ルクセンブルク|シンガポール|ホンコン|香港|ロンドン|ジュリアス[･・ ]?ベア|ＤＢＳ|DBS|"
    r"マッコーリー|ブリッジストリーム|パーシング|ＫＧＩ|KGI|ＲＢＣ|RBC|ＡＶＩ|AVI|オービス|[iｉ]シェアーズ|オアシス|マスター[･・ ]?ファンド|ノミニー|"
    r"リミテッド|エルエルシー|エルピー|ピーティーイー|"
    r"ＢＡＮＫ|BANK|ＬＩＭＩＴＥＤ|LIMITED|ＬＴＤ|LTD|ＩＮＣ|INC\b|ＬＬＣ|LLC|ＰＬＣ|PLC|Ｌ\.?Ｐ|L\.P|ＦＵＮＤ|FUND|ＴＲＵＳＴ|TRUST")
TRUST = re.compile(r"日本マスタートラスト|日本カストディ|資産管理サービス|日本トラスティ")
DOMESTIC_CORP = re.compile(r"\(株\)|株式会社|\(有\)|有限会社|合同会社")


def is_foreign(name):
    if TRUST.search(name) or re.search(r"投資事業(有限責任)?組合|MUFG|三菱UFJ|みずほ|SMBC|野村證券|大和証券", name):
        return False
    if DOMESTIC_CORP.search(name) and not re.search(r"ＢＡＮＫ|BANK|ＦＵＮＤ|FUND", name):
        return False
    return bool(FOREIGN.search(name))


def ym(label):
    """'26.09中' -> (2026, 9)。上場前('*')は None"""
    m = re.match(r"(\d\d)\.(\d\d)", label)
    if not m or "*" in label:
        return None
    return 2000 + int(m.group(1)), int(m.group(2))


def month_end(y, m):
    import calendar
    return f"{y:04d}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"


H = {}
for f in (HERE / "data/holders").glob("*.json"):
    d = json.loads(f.read_text(encoding="utf8"))
    snaps = []
    for lab, hs in d.items():
        k = ym(lab)
        if k and hs:
            snaps.append((month_end(*k), round(sum(h["pct"] for h in hs if is_foreign(h["name"])), 2),
                          round(sum(h["pct"] for h in hs if TRUST.search(h["name"])), 2), min(h["pct"] for h in hs)))
    H[f.stem] = sorted(snaps)


def cap_at(c, d):
    b = A.B.get(c)
    if not b:
        return None
    ds = [x[0] for x in b]
    j = bisect.bisect_right(ds, d) - 1
    if j < 0 or A.IDX[b[j][0]] < A.IDX.get(d, A.IDX[b[j][0]]) - 10:
        return None
    return b[j][1] * A.shares_at(A.S[c], b[j][0]) / 1e8


BANDS = [(0, 300, "300億未満"), (300, 3000, "300〜3000億"), (3000, 1e12, "3000億以上")]


def band(cap):
    return next(i for i, (lo, hi, _) in enumerate(BANDS) if lo <= cap < hi)


def pair(snaps, d0):
    """d0以前の最新の基準日と、その12か月後の基準日"""
    s0 = [s for s in snaps if s[0] <= d0]
    if not s0:
        return None
    a = s0[-1]
    y, m = int(a[0][:4]) + 1, int(a[0][5:7])
    b = next((s for s in snaps if s[0][:7] == f"{y:04d}-{m:02d}"), None)
    return (a, b) if b else None


# 対照群: 全銘柄の全「12か月ペア」
ctl = defaultdict(list)  # (H0日, 帯) -> [(dF, dT)]
for c, snaps in H.items():
    for a in snaps:
        p = pair(snaps, a[0])
        if not p or p[0] != a:
            continue
        cap = cap_at(c, a[0])
        if cap:
            ctl[(a[0], band(cap))].append((p[1][1] - a[1], p[1][2] - a[2]))

EV = json.loads((HERE / "data/events.json").read_text(encoding="utf8"))
rows = []
for x in EV:
    if x["d"] < "2024-03-31" or x["c"] not in H:
        continue
    p = pair(H[x["c"]], x["d"])
    if not p:
        continue
    a, b = p
    if (int(x["d"][:4]) - int(a[0][:4])) * 12 + int(x["d"][5:7]) - int(a[0][5:7]) > 7:
        continue
    bi = band(x["cap"])
    cc = ctl.get((a[0], bi), [])
    if len(cc) < 20:
        continue
    rows.append(dict(c=x["c"], d=x["d"], cap=x["cap"], band=bi, h0=a[0], h1=b[0], f0=a[1], f1=b[1], t0=a[2], t1=b[2],
                     dF=b[1] - a[1], dT=b[2] - a[2], xF=b[1] - a[1] - st.median(v[0] for v in cc),
                     xT=b[2] - a[2] - st.median(v[1] for v in cc), ex250=x.get("ex250"), r250=x.get("r250")))
print("events matched", len(rows))


def boot_med(vals, groups, n=1000):
    g = defaultdict(list)
    for v, k in zip(vals, groups):
        g[k].append(v)
    ms = list(g.values()); rnd = random.Random(1); out = []
    for _ in range(n):
        s = [v for m in (rnd.choice(ms) for _ in ms) for v in m]
        out.append(st.median(s))
    out.sort()
    return round(st.median(vals), 2), round(out[int(n * .025)], 2), round(out[int(n * .975)], 2)


res = dict(n=len(rows), bands=[], ctl=[])
for i, (_, _, nm) in enumerate(BANDS):
    r = [x for x in rows if x["band"] == i]
    if not r:
        continue
    g = [x["d"][:7] for x in r]
    res["bands"].append(dict(band=nm, n=len(r), f0=round(st.median(x["f0"] for x in r), 2), t0=round(st.median(x["t0"] for x in r), 2),
                             dF=boot_med([x["dF"] for x in r], g), xF=boot_med([x["xF"] for x in r], g),
                             dT=boot_med([x["dT"] for x in r], g), xT=boot_med([x["xT"] for x in r], g),
                             fup=round(sum(x["dF"] > 0 for x in r) / len(r) * 100, 1),
                             fany0=round(sum(x["f0"] > 0 for x in r) / len(r) * 100, 1)))
    cc = [v for (d, bi), vs in ctl.items() if bi == i for v in vs]
    res["ctl"].append(dict(band=nm, n=len(cc), dF=round(st.median(v[0] for v in cc), 2), dT=round(st.median(v[1] for v in cc), 2),
                           fup=round(sum(v[0] > 0 for v in cc) / len(cc) * 100, 1)))


# 仕組みの確認: 海外比率が増えた株は、上がった後も強かったか(同じ帯の中で比べる)
def spearman(a, b):
    def rk(v):
        o = sorted(range(len(v)), key=lambda i: v[i]); r = [0] * len(v)
        for k, i in enumerate(o):
            r[i] = k
        return r
    ra, rb = rk(a), rk(b); m = (len(a) - 1) / 2
    return sum((x - m) * (y - m) for x, y in zip(ra, rb)) / math.sqrt(sum((x - m) ** 2 for x in ra) * sum((y - m) ** 2 for y in rb))


res["mech"] = []
for i, (_, _, nm) in enumerate(BANDS):
    r = [x for x in rows if x["band"] == i and x["ex250"] is not None]
    if len(r) < 20:
        continue
    up = [x["ex250"] for x in r if x["dF"] > 0.5]
    dn = [x["ex250"] for x in r if x["dF"] <= 0.5]
    res["mech"].append(dict(band=nm, n=len(r), rho_F=round(spearman([x["dF"] for x in r], [x["ex250"] for x in r]), 3),
                            rho_T=round(spearman([x["dT"] for x in r], [x["ex250"] for x in r]), 3),
                            n_up=len(up), ex_up=round(st.median(up) * 100, 1) if up else None,
                            n_dn=len(dn), ex_dn=round(st.median(dn) * 100, 1) if dn else None))
r = [x for x in rows if x["ex250"] is not None]
res["mech_all"] = dict(n=len(r), rho_F=round(spearman([x["dF"] for x in r], [x["ex250"] for x in r]), 3),
                       rho_T=round(spearman([x["dT"] for x in r], [x["ex250"] for x in r]), 3))
(HERE / "data/holders_result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf8")
(HERE / "data/holders_rows.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf8")
for k in ("bands", "ctl", "mech"):
    print("==", k)
    for x in res[k]:
        print(x)
print(res["mech_all"])

# --- 中央値は0ばかりになる(小型株は上位10名に海外名義がいない)ので、平均と「増えた割合」で比べる ---
def boot_mean(vals, groups, n=1000):
    g = defaultdict(list)
    for v, k in zip(vals, groups):
        g[k].append(v)
    ms = list(g.values()); rnd = random.Random(2); out = []
    for _ in range(n):
        s = [v for m in (rnd.choice(ms) for _ in ms) for v in m]
        out.append(sum(s) / len(s))
    out.sort()
    return round(sum(vals) / len(vals), 2), round(out[int(n * .025)], 2), round(out[int(n * .975)], 2)


res["mean"] = []
for i, (_, _, nm) in enumerate(BANDS):
    r = [x for x in rows if x["band"] == i]
    g = [x["d"][:7] for x in r]
    # 対照群は事件ごとに同じ基準日・同じ帯の値を当てる(時期の偏りをそろえる)
    cF = [sum(v[0] for v in ctl[(x["h0"], i)]) / len(ctl[(x["h0"], i)]) for x in r]
    cT = [sum(v[1] for v in ctl[(x["h0"], i)]) / len(ctl[(x["h0"], i)]) for x in r]
    cU = [sum(v[0] > 0 for v in ctl[(x["h0"], i)]) / len(ctl[(x["h0"], i)]) for x in r]
    res["mean"].append(dict(band=nm, n=len(r), f0=round(sum(x["f0"] for x in r) / len(r), 2), t0=round(sum(x["t0"] for x in r) / len(r), 2),
                            dF=boot_mean([x["dF"] for x in r], g), ctl_dF=round(sum(cF) / len(cF), 2),
                            exF=boot_mean([x["dF"] - c for x, c in zip(r, cF)], g),
                            dT=boot_mean([x["dT"] for x in r], g), ctl_dT=round(sum(cT) / len(cT), 2),
                            exT=boot_mean([x["dT"] - c for x, c in zip(r, cT)], g),
                            up=round(sum(x["dF"] > 0 for x in r) / len(r) * 100, 1), ctl_up=round(sum(cU) / len(cU) * 100, 1)))
print("== mean")
for x in res["mean"]:
    print(x)
(HERE / "data/holders_result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf8")
