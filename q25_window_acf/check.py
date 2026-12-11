
"""验收：与精确参照一致、任意切分逐位相同、非法输入、内存上限、吞吐倍数。"""
import math
import random
import time
import tracemalloc
from fractions import Fraction

import _golden
import cases
from core.core import RollingAcf

MEM_BUDGET = 96 * 1024
MIN_SPEEDUP = 20.0
WINDOW = 2048
LAG = 3
REL = 1e-9


def precise(win, lag):
    """精确有理数算出的自相关，作为唯一正确答案。"""
    vals = [Fraction(v) for v in win]
    m = len(vals)
    if m < 2:
        return [0.0] * lag
    mu = sum(vals) / m
    var = sum((v - mu) * (v - mu) for v in vals)
    out = []
    for l in range(1, lag + 1):
        if m <= l or var == 0:
            out.append(0.0)
            continue
        cov = sum((vals[i] - mu) * (vals[i + l] - mu) for i in range(m - l))
        out.append(float(cov / var))
    return out


def brute_acf(win, lag):
    m = len(win)
    if m < 2:
        return tuple(0.0 for _ in range(lag))
    total = 0.0
    for v in win:
        total += v
    mu = total / m
    var = 0.0
    for v in win:
        d = v - mu
        var += d * d
    out = []
    for l in range(1, lag + 1):
        if m <= l or var <= 0.0:
            out.append(0.0)
            continue
        cov = 0.0
        for i in range(m - l):
            cov += (win[i] - mu) * (win[i + l] - mu)
        out.append(cov / var)
    return tuple(out)


def brute_drive(values, window, lag):
    """性能基线与数值旁证：每读一次就重算整个窗口。"""
    win = []
    out = []
    for v in values:
        win.append(v)
        if len(win) > window:
            del win[0]
        out.append(brute_acf(win, lag))
    return out


def drive(chunks, window=WINDOW, lag=LAG):
    tracker = RollingAcf(window, lag)
    out = []
    for chunk in chunks:
        tracker.push(chunk)
        out.append(tracker.acf())
    return out


def close(got, want):
    for a, b in zip(got, want):
        if abs(a - b) > REL * max(1.0, abs(b)):
            return False
    return len(got) == len(want)


def main():
    values = cases.make_values(seed=3)
    step = 4
    chunks = cases.chunked(values, step)
    got = drive(chunks)
    want = brute_drive(values, WINDOW, LAG)
    assert len(got) * step == len(want)
    for i, a in enumerate(got):
        b = want[(i + 1) * step - 1]
        assert close(a, b), (i, a, b)

    win = values[-WINDOW:]
    exact = precise(win, LAG)
    assert close(got[-1], exact), (got[-1], exact)

    final = got[-1]
    for size in (1, 3, 64, len(values)):
        again = drive(cases.chunked(values, size))
        assert again[-1] == final, size
    dense = drive(cases.chunked(values[:2048], 1))
    sparse = drive(cases.chunked(values[:2048], 16))
    for i, case in enumerate(sparse):
        assert dense[(i + 1) * 16 - 1] == case, i

    small = cases.make_values(seed=17, count=1500)
    small_got = drive(cases.chunked(small, 7), 512, 3)[-1]
    gold = _golden.DATA["coef"]
    assert close(small_got, gold), (small_got, gold)

    tracker = RollingAcf(WINDOW, LAG)
    tracker.push(values[:500])
    before = tracker.acf()
    for bad in ("x", None, [1.0, float("nan")], [1.0, None], [True], [float("inf")]):
        try:
            tracker.push(bad if isinstance(bad, list) else [bad])
        except Exception:
            pass
        else:
            raise AssertionError("非法数值未被拒绝: %r" % (bad,))
        assert tracker.acf() == before
    tracker.push(values[500:900])
    assert tracker.acf() == drive(cases.chunked(values[:900], 900))[-1]

    flat = RollingAcf(64, 2)
    flat.push([2.5] * 80)
    assert flat.acf() == (0.0, 0.0)
    empty = RollingAcf(64, 2)
    assert empty.acf() == (0.0, 0.0)
    one = RollingAcf(64, 2)
    one.push([3.0])
    assert one.acf() == (0.0, 0.0)
    one.push([3.5])
    assert len(one.acf()) == 2
    one.reset()
    assert one.acf() == (0.0, 0.0)

    tracemalloc.start()
    try:
        mem = RollingAcf(WINDOW, LAG)
        peak = 0
        for chunk in chunks:
            tracemalloc.reset_peak()
            mem.push(chunk)
            peak = max(peak, tracemalloc.get_traced_memory()[1])
        mem.acf()
    finally:
        tracemalloc.stop()
    assert peak <= MEM_BUDGET, "峰值额外内存 %d 字节超过上限" % peak

    drive(chunks)
    t0 = time.perf_counter()
    drive(chunks)
    t1 = time.perf_counter()
    brute_drive(values, WINDOW, LAG)
    t2 = time.perf_counter()
    fast = t1 - t0
    slow = t2 - t1
    assert fast > 0.0
    assert slow >= MIN_SPEEDUP * fast, "加速比 %.1f 不足" % (slow / fast)
    print("OK window_acf values=%d window=%d peak=%d fast=%.4fs slow=%.4fs speedup=%.1f"
          % (len(values), WINDOW, peak, fast, slow, slow / fast))


main()
