"""公募割れ(初値<公開価格)したIPOが、その後終値で公開価格以上に戻った場合、
戻った日の終値から 5/10/20/40/60 営業日後の終値までの騰落率を、同じ期間のグロース250と並べる。

使い方: python kensho_ipo3m/kobowari.py → kensho_ipo3m/kobowari.json (build_page.py が読む)
定義(2026-12-21、AIが決めたもの):
- 対象: docs/data_lockup/lockup.json の全銘柄(ipokiso一覧のうち上場400日以内、2025-11-17〜)で、公開価格があるもの
- 公募割れ: 初値(最初に売買が成立した日の始値) < 公開価格
- 公募以上に戻った日: 初値日以降で初めて終値が公開価格以上になった日(初値日の終値が上回った場合はその日)
- 基準: 戻った日の終値。グロース250も同じ日の終値から
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch import bars, growth, kabutan_info, ROOT, HERE

HOR = [("1週間後", 5), ("2週間後", 10), ("1ヶ月後", 20), ("2ヶ月後", 40), ("3ヶ月後", 60)]


def main():
    src = json.load(open(os.path.join(ROOT, "docs", "data_lockup", "lockup.json"), encoding="utf-8"))["stocks"]
    L = sorted((v for v in src.values() if v.get("offer")), key=lambda v: (v["listed"], v["code"]))
    G = growth()
    gd = sorted(G)
    out = []
    n_all = n_ware = 0
    for v in L:
        try:
            b = [x for x in bars(v["code"], None) if x[0] >= v["listed"]]
        except Exception as e:
            print("取れない", v["code"], e, file=sys.stderr); b = []
        time.sleep(3)
        if not b:
            continue
        n_all += 1
        offer, (d0, o0, _) = v["offer"], b[0]
        if o0 >= offer:
            continue
        n_ware += 1
        row = {"code": v["code"], "name": v["name"], "listed": v["listed"], "offer": offer,
               "first_date": d0, "first": o0, "min_close": min(x[2] for x in b)}
        k = next((i for i, x in enumerate(b) if x[2] >= offer), None)
        if k is None:
            row["back"] = None
            row["last"] = b[-1][2]
            out.append(row); print(v["code"], v["name"], "戻らず", round(b[-1][2] / offer - 1, 3)); continue
        dk, _, ck = b[k]
        gk = G.get(dk, (None, None))[1]
        row.update(back=dk, back_close=ck, back_days=k)
        res = {}
        for lab, n in HOR + [("直近", None)]:
            i = len(b) - 1 if n is None else k + n
            if i < len(b) and (n is not None or i > k):
                d, _, c = b[i]
                gc = G.get(d, (None, None))[1]
                res[lab] = {"date": d, "close": c, "ret": c / ck - 1, "g": (gc / gk - 1) if gk and gc else None}
            else:
                res[lab] = None
        row["res"] = res
        try:
            row["cap_oku"], row["turnover_mil"] = kabutan_info(v["code"])
        except Exception:
            row["cap_oku"] = row["turnover_mil"] = None
        time.sleep(3)
        out.append(row)
        print(v["code"], v["name"], "戻った", dk, k, {a: (round(x["ret"] * 100, 1) if x else None) for a, x in res.items()})
    json.dump({"n_priced": n_all, "n_ware": n_ware, "growth_last": gd[-1], "rows": out},
              open(os.path.join(HERE, "kobowari.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("初値あり", n_all, "公募割れ", n_ware, "戻った", sum(1 for r in out if r.get("back")))


if __name__ == "__main__":
    main()
