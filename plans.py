"""Plans describe data dependencies. Only the scheduler decides when to run tasks."""
import re
from graphlib import TopologicalSorter

GOALS = {
    "profit": "Rank the top five products by total profit and report the highest-revenue region.",
    "revenue": "Change product ranking to total revenue. Keep the highest-revenue region."
}


def fixed(metric):
    return [
        dict(id="data", op="load", inputs=[]),
        dict(id="products", op="totals", inputs=["data"], by="product", metric=metric),
        dict(id="leaders", op="rank", inputs=["products"], k=5),
        dict(id="regions", op="totals", inputs=["data"], by="region", metric="revenue"),
        dict(id="winner", op="rank", inputs=["regions"], k=1),
        dict(id="summary", op="report", inputs=["leaders", "winner"]),
    ]


def rule_plan(metric):
    """Local substitute for a model. Fuse small group-and-rank requests."""
    tasks = [dict(id="data", op="load", inputs=[])]
    for group, measure, count in [("product", metric, 5), ("region", "revenue", 1)]:
        tasks.append(dict(id=group, op="top_groups", inputs=["data"],
                          by=group, metric=measure, k=count))
    tasks.append(dict(id="summary", op="report", inputs=["product", "region"]))
    return tasks


def require(ok, message):
    if not ok:
        raise ValueError(message)


def validate(tasks, metric):
    """Reject unknown tools, malformed inputs, cycles and semantically incorrect plans."""
    require(isinstance(tasks, list) and 4 <= len(tasks) <= 8, "Expected 4-8 tasks")
    nodes = {}
    args = {"load": set(), "totals": {"by", "metric"}, "rank": {"k"},
            "top_groups": {"by", "metric", "k"}, "report": set()}
    for t in tasks:
        require(isinstance(t, dict), "Invalid node")
        name, op, parents = t.get("id"), t.get("op"), t.get("inputs")
        require(isinstance(name, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,30}", name)
                and name not in nodes, "Invalid or duplicate ID")
        require(isinstance(op, str) and op in args, "Unknown tool")
        require(set(t) == {"id", "op", "inputs"} | args[op], f"Wrong fields for {op}")
        require(isinstance(parents, list) and all(isinstance(p, str) for p in parents)
                and len(parents) == {"load": 0, "report": 2}.get(op, 1), "Wrong inputs")
        if "k" in t:
            require(type(t["k"]) is int and t["k"] in (1, 5), "Invalid limit")
        nodes[name] = t
    graph = {i: t["inputs"] for i, t in nodes.items()}
    require(all(p in nodes for ps in graph.values() for p in ps), "Missing dependency")
    order = list(TopologicalSorter(graph).static_order())
    shapes = {}
    for name in order:
        t = nodes[name]
        op = t["op"]
        src = [shapes[p] for p in t["inputs"]]
        if op == "load":
            shape = ("rows",)
        elif op in ("totals", "top_groups"):
            require(src == [("rows",)], "Aggregation requires rows")
            shape = ("sums", t["by"], t["metric"])
            if op == "top_groups":
                shape = ("ranked", *shape[1:], t["k"])
        elif op == "rank":
            require(src[0][0] == "sums", "Rank requires totals")
            shape = ("ranked", *src[0][1:], t["k"])
        else:
            require(src == [("ranked", "product", metric, 5),
                            ("ranked", "region", "revenue", 1)], "Plan conflicts with objective")
            shape = ("report",)
        shapes[name] = shape
    sinks = set(nodes) - {p for parents in graph.values() for p in parents}
    require(len(sinks) == 1 and shapes[order[-1]] == ("report",), "Orphan task or missing report")
    require(sum(t["op"] == "load" for t in tasks) == 1, "Expected exactly one load")
    # Preserve a valid submitted order for serial scheduling, even across levels.
    positions = {name: i for i, name in enumerate(nodes)}
    if all(positions[p] < positions[i] for i, deps in graph.items() for p in deps):
        return tasks
    return [nodes[i] for i in order]
