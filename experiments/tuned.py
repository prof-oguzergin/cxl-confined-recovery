#!/usr/bin/env python3
"""What the receiver gains if it chooses the statistic and the cutoff for each placement by itself.

The receiver tunes on one half of the bits of a placement and is tested on the other half. The runs are twice as long as those of run.py.
Usage: python3 experiments/tuned.py [output directory] [threads]
"""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pool
from cells import BITS, TUNED

out = Path(sys.argv[1]) if len(sys.argv) > 1 else pool.ROOT / "results"
out.mkdir(parents=True, exist_ok=True)


def one(k, r):
    c = {**BITS[k], "instructions": 2*BITS[k]["instructions"]}
    return pool.features(pool.simulate(r, bits=pool.BITS[r], **c)[0], c.get("bit_us", 100), r)


R = {}
with ThreadPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 2) as ex:
    jobs = {k: [ex.submit(one, k, r) for r in range(pool.PLACEMENTS)] for k in TUNED}
    for k in TUNED:
        samples = [f.result() for f in jobs.pop(k)]
        errors, bits, statistic = pool.decode(samples)
        R[k] = dict(bits=bits, shared=errors, alone=[pool.decode_alone(s) for s in samples], statistic=statistic)
        (out / "tuned.json").write_text("{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in R.items()) + "\n}\n")
        print(f"{k}: one choice for all {100*sum(errors)/sum(bits):.1f}%, one for each placement {100*sum(R[k]['alone'])/sum(bits):.1f}%", flush=True)
