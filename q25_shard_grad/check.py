
"""验收：精确和逐位一致、顺序无关、非法输入、内存上限、吞吐倍数。"""
import math
import random
import time
import tracemalloc
from fractions import Fraction

import _golden
import cases
from core.core import ShardReducer

MEM_BUDGET = 16 * 1024
MIN_SPEEDUP = 20.0
SHARDS = 4


def exact(batches, width):
    """按精确有理数求和后取到双精度，作为唯一正确答案。"""
    out = []
    for j in range(width):
        total = Fraction(0)
        for shard, values, weight in batches:
            total += Fraction(values[j] * weight)
        out.append(float(total))
    return out


def drive(batches, width, shards=SHARDS):
    acc = ShardReducer(width, shards)
    snap = None
    for shard, values, weight in batches:
        acc.push(shard, values, weight)
        snap = acc.reduce()
    return snap


def reread(batches, width):
    """性能基线：每读一次就把已收的全部分片重算一遍。"""
    store = []
    for shard, values, weight in batches:
        store.append((values, weight))
        for j in range(width):
            math.fsum(row[j] * w for row, w in store)
    return None


def main():
    batches = cases.make_batches(seed=5)
    width = len(batches[0][1])
    want = exact(batches, width)
    got = drive(batches, width)
    assert got == want, (got[0], want[0])

    for order_seed in (1, 2, 3):
        shuffled = list(batches)
        random.Random(order_seed).shuffle(shuffled)
        assert drive(shuffled, width) == want, order_seed
    for size in (1, 3, 97):
        pieces = [batches[i:i + size] for i in range(0, len(batches), size)]
        acc = ShardReducer(width, SHARDS)
        for piece in pieces:
            for shard, values, weight in piece:
                acc.push(shard, values, weight)
        assert acc.reduce() == want, size

    small = cases.make_batches(seed=13, count=160, width=6, shards=3)
    small_want = exact(small, 6)
    small_got = drive(small, 6, 3)
    assert small_got == small_want
    gold = _golden.DATA["values"]
    assert len(gold) == 6
    assert small_got == gold

    acc = ShardReducer(width, SHARDS)
    zero = acc.reduce()
    assert zero == [0.0] * width
    assert acc.shards() == SHARDS
    bad_pushes = [
        (SHARDS, [0.0] * width, 1.0),
        (-1, [0.0] * width, 1.0),
        (0, [0.0] * (width - 1), 1.0),
        (0, [0.0] * width + [1.0], 1.0),
        (0, "x", 1.0),
        (0, [0.0] * width, float("nan")),
        (0, [0.0] * width, float("inf")),
        (0, [0.0] * width, True),
        (0, [0.0] * width, "1.0"),
    ]
    for shard, values, weight in bad_pushes:
        try:
            acc.push(shard, values, weight)
        except Exception:
            pass
        else:
            raise AssertionError("非法上报未被拒绝: %r" % ((shard, weight),))
        assert acc.reduce() == zero
    bad_row = [1.0] * width
    bad_row[2] = float("inf")
    try:
        acc.push(0, bad_row, 1.0)
    except Exception:
        pass
    else:
        raise AssertionError("非有限元素未被拒绝")
    assert acc.reduce() == zero
    acc.push(0, [1.0] * width, 0.5)
    assert acc.reduce() == [0.5] * width
    acc.reset()
    assert acc.reduce() == [0.0] * width

    tiny = [[0.1, 1e-30, -0.1, 3.0], [0.2, -1e-30, 0.05, -3.0], [0.3, 0.0, 0.05, 0.0]]
    tiny_batches = [(i % SHARDS, row, 1.0) for i, row in enumerate(tiny)]
    assert drive(tiny_batches, 4) == exact(tiny_batches, 4)

    tracemalloc.start()
    try:
        mem = ShardReducer(width, SHARDS)
        peak = 0
        for shard, values, weight in batches:
            tracemalloc.reset_peak()
            mem.push(shard, values, weight)
            peak = max(peak, tracemalloc.get_traced_memory()[1])
        mem.reduce()
    finally:
        tracemalloc.stop()
    assert peak <= MEM_BUDGET, "峰值额外内存 %d 字节超过上限" % peak

    drive(batches, width)
    t0 = time.perf_counter()
    drive(batches, width)
    t1 = time.perf_counter()
    reread(batches, width)
    t2 = time.perf_counter()
    fast = t1 - t0
    slow = t2 - t1
    assert fast > 0.0
    assert slow >= MIN_SPEEDUP * fast, "加速比 %.1f 不足" % (slow / fast)
    print("OK shard_grad width=%d batches=%d peak=%d fast=%.4fs slow=%.4fs speedup=%.1f"
          % (width, len(batches), peak, fast, slow, slow / fast))


main()
