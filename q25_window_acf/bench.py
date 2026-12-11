
"""指标打印：吞吐与峰值内存。"""
import time
import tracemalloc

import cases
from core.core import RollingAcf

WINDOW = 2048
LAG = 3


def run(chunks):
    tracker = RollingAcf(WINDOW, LAG)
    t0 = time.perf_counter()
    for chunk in chunks:
        tracker.push(chunk)
        tracker.acf()
    return time.perf_counter() - t0, tracker.acf()


values = cases.make_values(seed=1)
chunks = cases.chunked(values, 4)
run(chunks)
dt, coef = run(chunks)

tracemalloc.start()
tracker = RollingAcf(WINDOW, LAG)
peak = 0
for chunk in chunks:
    tracemalloc.reset_peak()
    tracker.push(chunk)
    peak = max(peak, tracemalloc.get_traced_memory()[1])
tracker.acf()
tracemalloc.stop()

print("values=%d window=%d lag=%d time=%.4fs rate=%.0f/s peak_bytes=%d r1=%.12g"
      % (len(values), WINDOW, LAG, dt, len(values) / dt, peak, coef[0]))
