"""BRANCH Experiment 01. Run from this folder with Python 3.10+."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median
from time import perf_counter

import sales
from plans import GOALS, fixed, rule_plan, validate

ROOT = Path(__file__).parent


def schedule(ordered, path, parallel):
    # Parallel groups are dependency levels. The serial version runs in plan order.
    results, signatures, levels, trace = {}, {}, {}, []
    started = perf_counter()
    for t in ordered:
        parents = t["inputs"]
        levels[t["id"]] = 1 + max((levels[p] for p in parents), default=0)
        # Compare equivalent operations across runs of this unchanged fixture only.
        params = {k: v for k, v in t.items() if k not in ("id", "inputs")}
        signatures[t["id"]] = (json.dumps(params, sort_keys=True),
                               tuple(signatures[p] for p in parents))

    def work(t):
        before = perf_counter()
        value = sales.execute(t, [results[p] for p in t["inputs"]], path)
        return value, {"task": t, "level": levels[t["id"]],
                       "start_ms": (before - started) * 1000,
                       "duration_ms": (perf_counter() - before) * 1000}

    if parallel:
        with ThreadPoolExecutor(max_workers=2) as pool:
            for level in sorted(set(levels.values())):
                batch = [t for t in ordered if levels[t["id"]] == level]
                outputs = list(pool.map(work, batch))
                for task, (value, event) in zip(batch, outputs):
                    results[task["id"]] = value
                    trace.append(event)
    else:
        for task in ordered:
            results[task["id"]], event = work(task)
            trace.append(event)
    return results[ordered[-1]["id"]], trace, signatures


def providers(metric, recording):
    yield "Sequential", fixed(metric), False, None
    yield "Parallel", fixed(metric), True, None
    if recording is None:
        yield "Rules", rule_plan(metric), True, None
    else:
        record = recording[metric]
        yield "LLM replay", record["tasks"], True, {k: v for k,v in record.items() if k != "tasks"}


def experiment(path, repeats=5, recording=None):
    rows, history = [], {}
    for metric, objective in GOALS.items():
        expected = sales.reference(path, metric)
        for label, tasks, parallel, metadata in providers(metric, recording):
            item = dict(goal=metric, objective=objective, strategy=label, planner=metadata,
                        ok=False, events=[], repeated=[], samples_ms=[])
            rows.append(item)
            try:
                plan = validate(tasks, metric)
            except ValueError as exc:
                item["error"] = str(exc)
                continue
            for index in range(repeats):
                start = perf_counter()
                result, events, signatures = schedule(plan, path, parallel)
                item["samples_ms"].append((perf_counter() - start) * 1000)
                if index == 0:
                    item.update(result=result, events=events)
                if result != expected:
                    item.update(error="SQL mismatch", result=result, events=events)
                    break
            item["ok"] = "error" not in item
            item["median_ms"] = median(item["samples_ms"])
            prior = history.get(label, set())
            item["repeated"] = [k for k, sig in signatures.items() if sig in prior]
            history[label] = set(signatures.values())
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=7)
    parser.add_argument("--plans", type=Path, help="Recorded Colab proposals in JSON")
    args = parser.parse_args()
    if not 1 <= args.repeats <= 100:
        parser.error("Choose between 1 and 100 repeats")
    recording = json.loads(args.plans.read_text(encoding="utf-8")) if args.plans else None
    if not sales.DATA.exists():
        sales.generate()
    rows = experiment(sales.DATA, args.repeats, recording)
    out = ROOT / "runs" / ("model" if recording else "offline")
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    from report import render
    (out / "report.html").write_text(render(rows), encoding="utf-8")
    print("Objective  Strategy      SQL     Calls   Median ms    Same operation after edit")
    for r in rows:
        print(f"{r['goal']:<10} {r['strategy']:<13} {'PASS' if r['ok'] else 'FAIL':<7} "
              f"{len(r['events']):<7} {r.get('median_ms', 0):<12.3f} "
              f"{', '.join(r['repeated']) or '-'}")
        if r.get("error"):
            print(r["error"])
    print("Report:", out / "report.html")
    return int(any(not r["ok"] for r in rows))


if __name__ == "__main__":
    raise SystemExit(main())
