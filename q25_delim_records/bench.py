
"""指标打印：吞吐与峰值内存。"""
import time
import tracemalloc

import cases
from core.core import RecordSplitter


def run(text, size):
    splitter = RecordSplitter()
    t0 = time.perf_counter()
    count = 0
    chars = 0
    for i in range(0, len(text), size):
        for rec in splitter.feed(text[i:i + size]):
            count += 1
            chars += len(rec)
    for rec in splitter.end():
        count += 1
        chars += len(rec)
    return time.perf_counter() - t0, count, chars


text = cases.make_text(seed=1)
run(text, 200)
dt, count, chars = run(text, 200)

chunks = cases.chunked(text, 200)
tracemalloc.start()
splitter = RecordSplitter()
peak = 0
for chunk in chunks:
    tracemalloc.reset_peak()
    splitter.feed(chunk)
    peak = max(peak, tracemalloc.get_traced_memory()[1])
splitter.end()
tracemalloc.stop()

print("chars=%d records=%d payload=%d time=%.4fs rate=%.0f/s peak_bytes=%d"
      % (len(text), count, chars, dt, len(text) / dt, peak))
