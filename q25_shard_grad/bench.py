
"""指标打印：吞吐与峰值内存。"""
import time
import tracemalloc

import cases
from core.core import ShardReducer


def run(batches, width, shards):
    acc = ShardReducer(width, shards)
    t0 = time.perf_counter()
    for shard, values, weight in batches:
        acc.push(shard, values, weight)
        acc.reduce()
    return time.perf_counter() - t0, acc.reduce()


batches = cases.make_batches(seed=1)
width = len(batches[0][1])
shards = 4
run(batches, width, shards)
dt, values = run(batches, width, shards)

tracemalloc.start()
acc = ShardReducer(width, shards)
peak = 0
for shard, row, weight in batches:
    tracemalloc.reset_peak()
    acc.push(shard, row, weight)
    acc.reduce()
    peak = max(peak, tracemalloc.get_traced_memory()[1])
values = acc.reduce()
tracemalloc.stop()

print("batches=%d width=%d time=%.4fs peak_bytes=%d col0=%.17g"
      % (len(batches), width, dt, peak, values[0]))
