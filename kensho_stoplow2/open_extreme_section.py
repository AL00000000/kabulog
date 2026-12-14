"""検証ページの「翌日の始値はその日の高値・安値になりやすいか」の節を作る(build_page.py から呼ぶ)"""
import collections, json, pathlib
from open_extreme import stat

HERE = pathlib.Path(__file__).parent


def build(pct):
    R = json.loads((HERE / "open_extreme_events.json").read_text())
    J = json.loads((HERE / "open_extreme.json").read_text())
    cnt = {k: collections.Counter(e["d2"] for e in json.loads((HERE / f).read_text()))
           for k, f in (("high", "double_high.json"), ("low", "events.json"))}

    def sel(key, lo="2000", hi="2099", nocl=False):
        E = [e for e in R[key] if lo <= e["d2"] < hi and not (nocl and cnt[key][e["d2"]] >= 10)]
        s = stat([e["f"] for e in E if not e["flat"]])
        s["flat"] = len(E) - s["n"]
        return s

    def share_row(lab, s, hl=False):
        return (f'<tr{" class=hl" if hl else ""}><td>{lab}</td><td class="n">{s["n"]:,}</td><td class="n">{s["eq_high"]:.1%}</td>'
                f'<td class="n">{s["eq_low"]:.1%}</td><td class="n">{s["near_high"]:.1%}</td><td class="n">{s["near_low"]:.1%}</td>'
                f'<td class="n">{s["pos_med"] * 100:.0f}</td></tr>')

    def gap_row(lab, s, hl=False):
        return (f'<tr{" class=hl" if hl else ""}><td>{lab}</td><td class="n">{s["n"]:,}</td>{pct(s["up_med"])}{pct(s["up_mean"])}'
                f'{pct(s["dn_med"])}{pct(s["dn_mean"])}</tr>')

    rows = [("<b>2024年以降・2連続ストップ高の翌日</b>", sel("high", "2024"), True),
            ("　比較：同じ値幅の通常の日", J["2024+|high|matched"], False),
            ("<b>2024年以降・2連続ストップ安の翌日</b>", sel("low", "2024"), True),
            ("　比較：同じ値幅の通常の日", J["2024+|low|matched"], False),
            ("<b>全期間・2連続ストップ高の翌日</b>", sel("high"), True),
            ("　比較：同じ値幅の通常の日", J["all|high|matched"], False),
            ("<b>全期間・2連続ストップ安の翌日</b>", sel("low"), True),
            ("　比較：同じ値幅の通常の日", J["all|low|matched"], False),
            ("　全期間・ストップ安、同じ日に10件以上集中した日を除く", sel("low", nocl=True), False)]
    wrap = '<div class="scroll"><table><thead>{}</thead><tbody>{}</tbody></table></div>'
    h1 = ("<tr><th>対象</th><th>件数</th><th>始値＝高値</th><th>始値＝安値</th><th>高値まで1%以内</th><th>安値まで1%以内</th>"
          "<th>始値の位置（0=安値 100=高値）中央値</th></tr>")
    h2 = "<tr><th>対象</th><th>件数</th><th>始値→高値 中央値</th><th>始値→高値 平均値</th><th>始値→安値 中央値</th><th>始値→安値 平均値</th></tr>"
    return {"share": wrap.format(h1, "".join(share_row(*r) for r in rows)),
            "gap": wrap.format(h2, "".join(gap_row(*r) for r in rows)),
            "h": sel("high", "2024"), "l": sel("low", "2024"), "hm": J["2024+|high|matched"], "lm": J["2024+|low|matched"],
            "lall": sel("low"), "lcl": sel("low", nocl=True)}
