"""検証ページの「2連続ストップ高の翌日」の節を作る(build_page.py から呼ぶ)"""
import collections, json, pathlib, statistics as S

HERE = pathlib.Path(__file__).parent


def stat(xs):
    xs = sorted(x for x in xs if x is not None)
    k = len(xs) // 10
    return {"n": len(xs), "med": S.median(xs), "mean": S.mean(xs), "trim": S.mean(xs[k:len(xs) - k]),
            "up": sum(x > 0 for x in xs) / len(xs)}


def build(pct):
    ev = json.loads((HERE / "double_high.json").read_text())
    base = json.loads((HERE / "single_base.json").read_text())
    rec = [e for e in ev if e["d2"] >= "2024"]
    cnt = collections.Counter(e["d2"] for e in ev)

    def row(label, xs, hl=False):
        s = stat(xs)
        return (f'<tr{" class=hl" if hl else ""}><td>{label}</td><td class="n">{s["n"]:,}</td>{pct(s["med"])}{pct(s["mean"])}'
                f'{pct(s["trim"])}<td class="n">{s["up"]:.0%}</td></tr>')

    def o2c(es):
        return [((1 + e["cc"] / 100) / (1 + e["oc"] / 100) - 1) * 100 for e in es if "oc" in e]

    head = "<tr><th>対象</th><th>件数</th><th>中央値</th><th>平均値</th><th>上下10%を除いた平均</th><th>上昇の割合</th></tr>"
    body = ""
    for per, es in (("2024年以降", rec), ("全期間", ev)):
        body += row(f"<b>{per}</b>・翌日の終値", [e["cc"] for e in es], True)
        body += row(f"{per}・翌日の始値", [e.get("oc") for e in es])
        body += row(f"{per}・翌日の高値", [e.get("hc") for e in es])
        body += row(f"{per}・翌日の安値", [e.get("lc") for e in es])
        body += row(f"{per}・翌日の始値→終値", o2c(es))
        body += row(f"{per}・同じ日に10件以上集中した日を除く", [e["cc"] for e in es if cnt[e["d2"]] < 10])
    years = "".join(row(y + "年", [e["cc"] for e in ev if e["d2"][:4] == y], y >= "2024")
                    for y in sorted({e["d2"][:4] for e in ev}))
    wrap = '<div class="scroll"><table><thead>{}</thead><tbody>{}</tbody></table></div>'
    return {"n": len(ev), "codes": len({e["code"] for e in ev}), "tbl": wrap.format(head, body),
            "years": wrap.format(head, years), "all": stat([e["cc"] for e in ev]), "rec": stat([e["cc"] for e in rec]),
            "o2c": stat(o2c(rec)), "third": sum(bool(e["s3"]) for e in ev) / len(ev),
            "third_rec": sum(bool(e["s3"]) for e in rec) / len(rec), "notrade": sum("oc" not in e for e in ev),
            "base": base["all|next"]}
