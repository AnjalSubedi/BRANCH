"""Self-contained HTML. No server, network or third-party scripts."""
from html import escape
from itertools import groupby


def dollars(cents):
    return f"${cents/100:,.2f}"


def task_card(event, row):
    t = event["task"]
    name = t["id"]
    again = name in row["repeated"]
    params = " / ".join(str(t[k]) for k in ("by", "metric", "k") if k in t)
    inputs = ", ".join(t["inputs"]) or "sales.csv"
    badge = '<b>REPEATED</b>' if again else ""
    return f"""<div class="task {'again' if again else ''}">
    <strong>{name}</strong>{badge}<br>{t['op']} {params}
    <small>From {inputs} &middot; {event['duration_ms']:.3f} ms</small></div>"""


def detail(row):
    if not row["ok"]:
        return f'<p class="error">{escape(row["error"])}</p>'
    events = row["events"]
    groups = ([events[i:i+1] for i in range(len(events))] if row["strategy"] == "Sequential"
              else [list(g) for _, g in groupby(events, key=lambda e: e["level"])])
    return '<div class="graph">' + '<div class="arrow">&darr;</div>'.join(
        '<div class="level">' + "".join(task_card(e, row) for e in group) + '</div>'
        for group in groups) + "</div>"


def panel(rows):
    head = rows[0]
    metric = head["goal"]
    good = next((r for r in rows if r["ok"]), None)
    answer = ""
    if good:
        result = good["result"]
        region, amount = result["region"]
        values = "".join(f"<li>{escape(p)} <strong>{dollars(v)}</strong></li>"
                         for p, v in result["products"])
        answer = f"""<ul>{values}<li>{escape(region)} revenue <strong>{dollars(amount)}</strong></li></ul>"""
    runs = ""
    for row in rows:
        count = len(row["events"])
        repeated = str(len(row["repeated"])) if metric == "revenue" else "—"
        timing = f"{row['median_ms']:.2f} ms" if row.get("median_ms") else "—"
        extra = ""
        if row["planner"]:
            m = row["planner"]
            extra = escape(f"Recorded plan · {m.get('model')} · {m.get('tokens')} tokens")
        verdict = "SQL verified" if row["ok"] else "Failed"
        runs += f"""<details {'open' if row['strategy']=='Parallel' else ''}>
        <summary><strong>{row['strategy']}</strong><span>{count} calls</span>
        <span>{repeated} repeated</span><span>{timing}</span><em>{verdict}</em></summary>
        <small>{extra}</small>{detail(row)}</details>"""
    return f'<section><label>{"01 / INITIAL REQUEST" if metric=="profit" else "02 / CHANGED REQUEST"}</label><h2>{head["objective"]}</h2>{answer}{runs}</section>'


def render(rows):
    style = """
    *{box-sizing:border-box}body{margin:0;background:#f4f5ef;color:#153a36;font:15px/1.5 system-ui}
    main{max-width:1150px;margin:auto;padding:4vw}label,b,small{font:12px/1.6 monospace}
    label{font-weight:bold;letter-spacing:1px;color:#146859}h1{font-size:clamp(28px,5vw,50px);letter-spacing:-.04em;margin:8px 0}
    h2{font-size:20px;max-width:680px;margin:8px 0}section{background:white;border-radius:14px;padding:2.4vw;margin:22px 0}
    ul{display:flex;gap:12px;flex-wrap:wrap;padding:0}li{display:grid;flex:auto;background:#edf4ef;border-radius:6px;padding:9px}
    details{padding:12px 0;border-top:1px solid #d6dfdb}summary{cursor:pointer;display:grid;grid-template-columns:1.5fr repeat(4,1fr);gap:5px}
    summary strong:before{content:"+  "}details[open] summary strong:before{content:"−  "}
    em{text-align:right;color:#147066;font-style:normal}small{display:block;color:#536763}
    .graph{margin-top:15px;text-align:center}.level{display:flex;justify-content:center;gap:10px}
    .task{width:46%;background:#f4f7f7;border:1px solid #d9e4df;border-radius:8px;padding:10px;overflow-wrap:anywhere}
    .again{background:#fff2d9;border-color:#e4ba78}b{color:#82430e;margin-left:10px}.arrow{color:#678782}
    .error{color:#a22}footer{color:#546561} @media(max-width:650px){summary{grid-template-columns:1fr 1fr}em{text-align:left}.task{width:50%}body{font-size:13px}}
    """
    mode = "Recorded model plan" if rows[-1]["planner"] else "Offline rules · zero LLM calls"
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
    <title>BRANCH · Experiment 01</title><style>{style}</style><main>
    <label>BRANCH &nbsp; / &nbsp; EXPERIMENT 01 &nbsp; · &nbsp; {mode}</label>
    <h1>What ran twice?</h1>
    <p>Only the product metric changed. Expand a strategy to follow the tools in execution order.
    Amber marks identical work repeated after the edit. Every run starts fresh.</p>
    {panel(rows[:3])}{panel(rows[3:])}
    <footer>Times are medians across {len(rows[0]["samples_ms"])} executions, including file I/O and worker startup.
    Planning, validation and SQL grading are excluded. Each trace shows one trial. Tasks on the same row share a scheduling round.
    Plans can use a combined tool, so call counts differ. No caching or speedup is claimed.</footer>
    </main></html>"""
