"""検証ページの「ストップ安1日目の翌日」「ストップ高1日目の翌日とその後」の節のHTMLを作る(build_page.py から呼ぶ)"""
import json, pathlib, statistics as S, collections

HERE = pathlib.Path(__file__).parent


def _st(xs):
    xs = sorted(x for x in xs if x is not None)
    k = len(xs) // 10
    return {"n": len(xs), "med": S.median(xs), "mean": S.mean(xs), "trim": S.mean(xs[k:len(xs) - k]),
            "up": sum(x > 0 for x in xs) / len(xs)}


def build(pct):
    ev = json.loads((HERE / "single_events.json").read_text())
    base = json.loads((HERE / "single_base.json").read_text())
    cnt = {k: collections.Counter(e["d"] for e in v) for k, v in ev.items()}
    big = {k: {d for d, c in cnt[k].items() if c >= 20} for k in cnt}
    res = {}

    def row(label, xs, hl=False, b=None):
        s = _st(xs)
        bt = pct(b["med"]) if b else '<td class="n">—</td>'
        return (f'<tr{" class=hl" if hl else ""}><td>{label}</td><td class="n">{s["n"]:,}</td>{pct(s["med"])}{pct(s["mean"])}'
                f'{pct(s["trim"])}<td class="n">{s["up"]:.0%}</td>{bt}</tr>')

    head = ('<tr><th>対象</th><th>件数</th><th>中央値</th><th>平均値</th><th>上下10%を除いた平均</th>'
            '<th>上昇の割合</th><th>比較対象の中央値</th></tr>')
    L = ev["low"]
    rows = ""
    for per, f, pk in (("全期間", lambda e: True, "all"), ("2024年以降", lambda e: e["d"] >= "2024", "2024+")):
        sub = [e for e in L if f(e)]
        b = base[f"{pk}|next"]
        rows += row(f"<b>{per}</b>・翌日の終値", [e["next"] for e in sub], True, b)
        rows += row(f"{per}・翌日の始値", [e.get("open") for e in sub if e["next"] is not None], False, None)
        rows += row(f"{per}・同じ日に20件以上集中した日を除く", [e["next"] for e in sub if e["d"] not in big["low"]], False, b)
    res["low_tbl"] = f'<div class="scroll"><table><thead>{head}</thead><tbody>{rows}</tbody></table></div>'
    res["low_n"] = len(L)
    res["low_top"] = cnt["low"].most_common(3)

    H = ev["high"]
    rows = ""
    for per, f, pk in (("全期間", lambda e: True, "all"), ("2024年以降", lambda e: e["d"] >= "2024", "2024+")):
        sub = [e for e in H if f(e)]
        rows += f'<tr><td colspan="7" class="l"><b>{per}</b>（{len(sub):,}件）</td></tr>'
        rows += row("翌日の始値", [e.get("open") for e in sub if e["next"] is not None])
        for h, lab in (("next", "翌日の終値"), ("m2", "2か月後（40営業日）"), ("m6", "半年後（120営業日）"), ("y1", "1年後（245営業日）")):
            rows += row(lab, [e[h] for e in sub], h != "next", base[f"{pk}|{h}"])
    res["high_tbl"] = f'<div class="scroll"><table><thead>{head}</thead><tbody>{rows}</tbody></table></div>'
    res["high_n"] = len(H)
    sub = [e for e in H]
    res["high_y1"] = _st([e["y1"] for e in sub])
    res["high_next"] = _st([e["next"] for e in sub])
    return res
