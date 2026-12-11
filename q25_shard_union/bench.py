
"""指标打印：吞吐与峰值内存。"""
import time
import tracemalloc

import cases
from core.core import UnionStats

KEYS = 4096
SHARDS = 6


def run(chunks):
    stats = UnionStats(KEYS, SHARDS)
    t0 = time.perf_counter()
    for chunk in chunks:
        stats.push(chunk)
        stats.stats()
    return time.perf_counter() - t0, stats.stats()


events = cases.make_events(seed=1)
chunks = cases.chunked(events, 200)
run(chunks)
dt, snap = run(chunks)

tracemalloc.start()
stats = UnionStats(KEYS, SHARDS)
peak = 0
for chunk in chunks:
    tracemalloc.reset_peak()
    stats.push(chunk)
    stats.stats()
    peak = max(peak, tracemalloc.get_traced_memory()[1])
tracemalloc.stop()

print("events=%d distinct=%d time=%.4fs rate=%.0f/s peak_bytes=%d hist0=%d"
      % (len(events), snap[0], dt, len(events) / dt, peak, snap[2][0]))
