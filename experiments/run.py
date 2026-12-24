#!/usr/bin/env python3
"""Run the cells whose name contains one of the given strings (default: all) and store them under --out.

  python3 experiments/run.py --list table2
  python3 experiments/run.py --out /tmp/check --threads 8 "table2 / busy receiver host / shared queue"

If results/ already holds a cell that runs elsewhere, the two results are compared.
"""
import argparse, json, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import pool
from cells import BITS, CURVES, LATENCY

a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
a.add_argument("pattern", nargs="*", default=[""])
a.add_argument("--threads", type=int, default=2, help="simulations at the same time")
a.add_argument("--out", type=Path, default=pool.ROOT / "results")
a.add_argument("--redo", action="store_true", help="also run cells that already have a result")
a.add_argument("--list", action="store_true", help="only print the names")
a = a.parse_args()

todo = [k for k in [*LATENCY, *BITS] if any(p in k for p in a.pattern)]
if a.list: print(*todo, sep="\n"); raise SystemExit
load = lambda n, d=a.out: json.loads((d / n).read_text()) if (d / n).exists() else {}
done = {} if a.redo else {**load("latency.json"), **load("bits.json")}
todo = [k for k in todo if k not in done]
stored = {} if a.out.resolve() == (pool.ROOT / "results").resolve() else {**load("latency.json", pool.ROOT / "results"), **load("bits.json", pool.ROOT / "results")}
a.out.mkdir(parents=True, exist_ok=True)


def save(n, new):
    old = {**load(n), **new}
    order = {k: i for i, k in enumerate([*LATENCY, *BITS])}
    rows = [f"{json.dumps(k)}: {json.dumps(old[k])}" for k in sorted(old, key=lambda k: order.get(k, len(order)))]
    (a.out / n).write_text("{\n" + ",\n".join(rows) + "\n}\n")


def runs(name):
    """Placement and draw of the random refresh times of every simulation of a cell."""
    return [(r, f) for f in range({**LATENCY, **BITS}[name].get("draws", 1)) for r in range(pool.PLACEMENTS)]


def one(name, r, f):
    if name in LATENCY:
        c = {k: v for k, v in LATENCY[name].items() if k != "draws"}
        reads, s = pool.simulate(r, draw=f, **c)
        return (np.sort(reads[:, 1]) if name in CURVES else None), s
    c = BITS[name]
    reads, s = pool.simulate(r, bits=pool.BITS[r], **c)
    return pool.features(reads, c.get("bit_us", 100), r), s


print(f"{len(todo)} cells, {sum(len(runs(k)) for k in todo)} simulations", flush=True)
t0 = time.time()
with ThreadPoolExecutor(a.threads) as ex:
    jobs = {k: [ex.submit(one, k, *x) for x in runs(k)] for k in todo}
    for k in todo:
        x = [f.result() for f in jobs.pop(k)]
        s = {q: [round(float(y[1][q]), 6) for y in x] for q in x[0][1]}
        if k in LATENCY:
            save("latency.json", {k: s})
            if k in CURVES:
                v, step = np.sort(np.concatenate([y[0] for y in x])), np.arange(0, 3000, 10)
                save("curves.json", {k: dict(reads=len(v), ns=step.tolist(), slower=(1 - np.searchsorted(v, step, "right")/len(v)).tolist())})
            line = f"mean {np.mean(s['mean_ns']):.1f} ns, slowest {max(s['max_ns']):.0f} ns"
        else:
            e, n, statistic = pool.decode([y[0] for y in x])
            s = dict(errors=e, bits=n, statistic=statistic, **{q: s[q] for q in ("sender_gbps", "receiver_gbps", "busy_gbps", "recoveries", "ms")})
            save("bits.json", {k: s})
            line = f"{100*sum(e)/sum(n):.2f}% of {sum(n)} bits wrong"
        if k in stored:
            other = [q for q in s if q in stored[k] and s[q] != stored[k][q]]
            line += "; differs from results/ in " + ", ".join(other) if other else "; same as results/"
        print(f"{time.time() - t0:6.0f} s  {k}: {line}", flush=True)
